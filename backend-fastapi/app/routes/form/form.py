"""Form routes: generate, store, load and delete the tool's form documents.

A form is not a server resource: it is a file under ``forms/`` holding the
field tree generated from a template's WebTemplate plus the values typed
into it. Both platforms speak the same flat representation, so one file
serves the same template on EHRbase and on FerroEHR: only reading the
WebTemplate to generate the tree depends on the platform, and that is the
one step dispatched between the two backends.

Posting a composition built from a form goes through the existing
``POST /composition/?format=flat`` route, which is already tested against
both platforms, so there is no second insert path here.

A form file outlives the template it was built from, so Run and Update ask
the platform of the session whether that template is still stored and say
so when it is not: without it there is nothing to fill or to regenerate.
"""

from fastapi import APIRouter, HTTPException, Request, Depends, Query
import httpx
import redis
from fastapi.responses import JSONResponse

from app.utils import get_logger
from app.utils import insertlogline
from app.utils import get_exception_status_code
from app.utils import select_backend
from app.utils import template_ids
from app.backend_ehrbase.form.form import generate_form_ehrbase
from app.backend_ehrbase.template.template import get_templates_ehrbase
from app.backend_ferroehr.form.form import generate_form_ferroehr
from app.backend_ferroehr.template.template import get_templates_ferroehr
from app.formdoc import (
    check_template_id,
    keep_surviving_values,
    load_form,
    save_form,
    list_forms,
    delete_form,
)
from app.dependencies.redis_dependency import get_redis_client
from app.dependencies.session_dependency import require_session as get_session_dep
from app.models.form.form import FormValuesPost

router = APIRouter()


async def _generate_form(session: dict, request: Request, templateid: str) -> dict:
    """Generate a form from the WebTemplate the session's platform serves.

    A 404 from that fetch is the platform saying it has no such template, so
    it is reported in the same words as the check made on Run and Update: the
    template dropdown of the page can be stale, and the server's own answer
    (``Template with template_id 'x' does not exist`` wrapped in the fetch
    helper's text) would reach the user as a 404 without saying what to do.
    """
    try:
        return await _generate_form_from_platform(session, request, templateid)
    except (httpx.HTTPStatusError, HTTPException) as exc:
        status = (
            exc.response.status_code
            if isinstance(exc, httpx.HTTPStatusError)
            else exc.status_code
        )
        if status == 404:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Template {templateid} is not stored on this platform: "
                    "there is no WebTemplate to build the form from"
                ),
            ) from exc
        raise


async def _generate_form_from_platform(
    session: dict, request: Request, templateid: str
) -> dict:
    return await select_backend(
        session, generate_form_ehrbase, generate_form_ferroehr
    )(
        request,
        session["auth"],
        session["url_base"],
        session["url_base_ecis"],
        templateid,
        session["ehrbase_version"],
    )


async def _stored_template_ids(session: dict, request: Request) -> set:
    """The templates the platform of the session currently stores."""
    response = await select_backend(
        session, get_templates_ehrbase, get_templates_ferroehr
    )(request, session["auth"], session["url_base"])
    return template_ids(response.get("template"))


async def _require_template_stored(
    session: dict, request: Request, templateid: str, action: str
) -> None:
    """Refuse a form action whose template is no longer on the platform.

    A form is a file of the tool, so it outlives the template it was built
    from: a template deleted or a different server makes Run and Update
    impossible, and saying "no WebTemplate returned" would hide that the
    template itself is gone.
    """
    if templateid in await _stored_template_ids(session, request):
        return
    raise HTTPException(
        status_code=400,
        detail=(
            f"Template {templateid} is not stored on this platform: the form "
            f"cannot be {action} until the template is uploaded again"
        ),
    )


@router.get("/forms")
async def get_forms(
    request: Request,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    """The forms the tool has saved: files of the tool, not of the platform."""
    logger = get_logger(request)
    logger.debug("inside get_forms")
    try:
        forms = list_forms()
        # Run and Update need the template the form was built from: the listing
        # says which of the saved files the platform still has, so the page can
        # warn before the click. When the platform cannot be asked, the flag is
        # left out and the action routes give the real reason.
        try:
            stored = await _stored_template_ids(session, request)
        except Exception as exc:
            logger.warning(f"Templates could not be listed while listing forms: {exc}")
            stored = None
        if stored is not None:
            for entry in forms:
                entry["template_present"] = entry["template_id"] in stored
        insertlogline(redis_client, "Get forms: saved forms listed")
        return JSONResponse(content={"form": {"status": "success", "forms": forms}}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during get_forms: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(redis_client, "Get forms: saved forms could not be listed")
            return JSONResponse(
                content={"form": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during get_forms: {e}")
            raise HTTPException(status_code=500, detail="Server error during get_forms")


@router.get("/")
async def get_form(
    request: Request,
    templateid: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    logger = get_logger(request)
    logger.debug("inside get_form")
    try:
        form = load_form(templateid)
        # the file is the tool's, the template is the platform's: filling the
        # form only makes sense while the platform still has that template
        await _require_template_stored(session, request, templateid, "opened")
        insertlogline(redis_client, f"Get form: form {templateid} read")
        return JSONResponse(content={"form": form}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during get_form: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(redis_client, f"Get form: form {templateid} could not be read")
            return JSONResponse(
                content={"form": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during get_form: {e}")
            raise HTTPException(status_code=500, detail="Server error during get_form")


@router.post("/")
async def post_form(
    request: Request,
    templateid: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    """Generate the field tree of a form from the template and save it."""
    logger = get_logger(request)
    logger.debug("inside post_form")
    try:
        # Checked before the WebTemplate is requested: the id is also the name
        # of the file the form is saved under, and asking the platform for
        # `../evil` would report its own 404 instead of the real reason.
        check_template_id(templateid)
        response = await _generate_form(session, request, templateid)
        save_form(response["form"])
        insertlogline(
            redis_client, f"Create form: form {templateid} generated and saved"
        )
        return JSONResponse(content={"form": response["form"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during post_form: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client, f"Create form: form {templateid} could not be generated"
            )
            return JSONResponse(
                content={"form": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during post_form: {e}")
            raise HTTPException(status_code=500, detail="Server error during post_form")


@router.put("/")
async def put_form(
    request: Request,
    templateid: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    """Regenerate a saved form from the template, keeping surviving values."""
    logger = get_logger(request)
    logger.debug("inside put_form")
    try:
        check_template_id(templateid)
        old = load_form(templateid)
        await _require_template_stored(session, request, templateid, "updated")
        response = await _generate_form(session, request, templateid)
        form = response["form"]
        form["values"] = keep_surviving_values(old.get("values"), form["root"])
        form["generated_at"] = old.get("generated_at") or form["generated_at"]
        save_form(form)
        insertlogline(redis_client, f"Update form: form {templateid} regenerated")
        return JSONResponse(content={"form": form}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during put_form: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client, f"Update form: form {templateid} could not be updated"
            )
            return JSONResponse(
                content={"form": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during put_form: {e}")
            raise HTTPException(status_code=500, detail="Server error during put_form")


@router.put("/values/")
async def put_form_values(
    request: Request,
    data: FormValuesPost,
    templateid: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    """Store the values typed into a form, leaving its field tree alone."""
    logger = get_logger(request)
    logger.debug("inside put_form_values")
    try:
        form = load_form(templateid)
        form["values"] = data.values
        save_form(form)
        insertlogline(
            redis_client,
            f"Save form values: {len(data.values)} values saved for form {templateid}",
        )
        return JSONResponse(
            content={
                "form": {
                    "status": "success",
                    "template_id": templateid,
                    "updated_at": form["updated_at"],
                    "values": len(data.values),
                }
            },
            status_code=200,
        )
    except Exception as e:
        logger.error(f"An exception occurred during put_form_values: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Save form values: values for form {templateid} could not be saved",
            )
            return JSONResponse(
                content={"form": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during put_form_values: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during put_form_values"
            )


@router.delete("/")
async def delete_form_route(
    request: Request,
    templateid: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    logger = get_logger(request)
    logger.debug("inside delete_form")
    try:
        delete_form(templateid)
        insertlogline(redis_client, f"Delete form: form {templateid} deleted")
        return JSONResponse(
            content={
                "form": {"status": "success", "action": f"Deleted form {templateid}"}
            },
            status_code=200,
        )
    except Exception as e:
        logger.error(f"An exception occurred during delete_form: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client, f"Delete form: form {templateid} could not be deleted"
            )
            return JSONResponse(
                content={"form": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during delete_form: {e}")
            raise HTTPException(status_code=500, detail="Server error during delete_form")
