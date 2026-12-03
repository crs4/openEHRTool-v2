"""Form routes: generate, store, load and delete the tool's form documents.

A form is not a server resource: it is a file under ``forms/`` holding the
field tree generated from a template's WebTemplate plus the values typed
into it. Posting a composition built from a form goes through the existing
``POST /composition/?format=flat`` route, which is already tested against
both platforms, so there is no second insert path here.
"""

from fastapi import APIRouter, HTTPException, Request, Depends, Query
import redis
from fastapi.responses import JSONResponse

from app.utils import get_logger
from app.utils import insertlogline
from app.utils import get_exception_status_code
from app.utils import is_ferroehr
from app.backend_ferroehr.form.form import (
    check_template_id,
    generate_form_ferroehr,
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


def _require_ferroehr(session: dict, what: str) -> None:
    """Refuse a FerroEHR-only form operation on an EHRbase session.

    A form is generated from the WebTemplate and posted in the flat
    representation; the EHRbase backend of the tool does not serve that
    combination yet, so the request is refused with the reason instead of
    building a form that cannot be posted.
    """
    if not is_ferroehr(session):
        raise HTTPException(
            status_code=400,
            detail=f"{what} is only supported on FerroEHR",
        )


@router.get("/forms")
async def get_forms(
    request: Request,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    logger = get_logger(request)
    logger.debug("inside get_forms")
    try:
        _require_ferroehr(session, "Listing saved forms")
        forms = list_forms()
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
        _require_ferroehr(session, "Reading a saved form")
        form = load_form(templateid)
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
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_form")
    try:
        _require_ferroehr(session, "Creating a form")
        # Checked before the WebTemplate is requested: the id is also the name
        # of the file the form is saved under, and asking the platform for
        # `../evil` would report its own 404 instead of the real reason.
        check_template_id(templateid)
        response = await generate_form_ferroehr(
            request,
            auth,
            session["url_base"],
            session["url_base_ecis"],
            templateid,
            session["ehrbase_version"],
        )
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
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside put_form")
    try:
        _require_ferroehr(session, "Updating a form")
        old = load_form(templateid)
        response = await generate_form_ferroehr(
            request,
            auth,
            session["url_base"],
            session["url_base_ecis"],
            templateid,
            session["ehrbase_version"],
        )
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
        _require_ferroehr(session, "Saving form values")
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
        _require_ferroehr(session, "Deleting a form")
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
