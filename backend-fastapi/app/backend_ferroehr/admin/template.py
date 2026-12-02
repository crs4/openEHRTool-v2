from fastapi import HTTPException, Request
from url_normalize import url_normalize
from app.utils import get_logger
from app.backend_ferroehr import (
    get_http_timeout,
    shared_http_client,
    fetch_delete_data,
    fetch_get_data,
    fetch_post_data,
)


async def put_template_admin_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    url_base_management: str,
    templateid: str,
    template: str,
):
    """Replace a stored OPT 1.4 template.

    FerroEHR has no update route for templates: neither ``PUT``/``PATCH`` on
    ``definition/template/adl1.4/{id}`` nor on the admin route are served
    (they answer 405), and re-uploading the same ``template_id`` answers 409
    ``an operational template with template_id '…' already exists``. The only
    way to replace one is the physical delete behind the admin gate followed
    by a fresh upload, which is what this routine does.

    The delete is irreversible, so the source currently on the server is read
    first and uploaded back if the new one is rejected: a bad file cannot
    leave the template missing. FerroEHR refuses the delete with 409 while
    any committed composition still references the template, and nothing is
    removed in that case.
    """
    logger = get_logger(request)
    logger.debug("inside put_template_admin_ferroehr")
    timeout = get_http_timeout(request)
    source_url = url_normalize(url_base + "definition/template/adl1.4/" + templateid)
    upload_url = url_normalize(url_base + "definition/template/adl1.4")
    delete_url = url_normalize(url_base_management + "template/" + templateid)

    async with shared_http_client(request) as client:
        # 1. keep the source the server holds, to be able to put it back
        try:
            current = await fetch_get_data(
                client=client,
                url=source_url,
                headers={"Authorization": auth, "Accept": "application/xml"},
                timeout=timeout,
            )
        except HTTPException as exc:
            if exc.status_code == 404:
                raise HTTPException(
                    status_code=404,
                    detail=(
                        f"No template '{templateid}' is stored on FerroEHR: "
                        "upload it instead of updating it"
                    ),
                ) from exc
            raise

        previous_source = current.text

        # 2. remove the version in force (nothing is written until this works)
        try:
            await fetch_delete_data(
                client=client,
                url=delete_url,
                headers={"Authorization": auth},
                timeout=timeout,
            )
        except HTTPException as exc:
            if exc.status_code == 409:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"{exc.detail} - compositions committed against "
                        f"'{templateid}' still reference it: delete them "
                        "before replacing the template"
                    ),
                ) from exc
            if exc.status_code == 405:
                raise HTTPException(
                    status_code=405,
                    detail=(
                        "FerroEHR does not serve the template delete this "
                        "update needs: the admin API is switched off "
                        "(FERROEHR__API__ADMIN=false)"
                    ),
                ) from exc
            raise

        # 3. upload the new source, and undo the delete when the server refuses it
        try:
            response = await fetch_post_data(
                client=client,
                url=upload_url,
                headers={"Authorization": auth, "Content-Type": "application/xml"},
                data=template,
                timeout=timeout,
            )
        except HTTPException as exc:
            logger.error(
                f"new template {templateid} rejected while replacing it: {exc.detail}"
            )
            try:
                await fetch_post_data(
                    client=client,
                    url=upload_url,
                    headers={"Authorization": auth, "Content-Type": "application/xml"},
                    data=previous_source,
                    timeout=timeout,
                )
                outcome = f"'{templateid}' was left on its previous version"
            except HTTPException as restore_error:
                outcome = (
                    f"'{templateid}' could not be restored ({restore_error.detail}): "
                    "upload its previous version again"
                )
            raise HTTPException(
                status_code=exc.status_code,
                detail=f"The new template was rejected: {exc.detail}; {outcome}",
            ) from exc

        myresp = {}
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 300:
            myresp["status"] = "success"
            myresp["note"] = (
                "FerroEHR templates are immutable: the previous version was "
                "deleted and the new source uploaded"
            )
        return myresp


async def delete_templates_admin_ferroehr(
    request: Request,
    auth: str,
    url_base_management: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_templates_admin_ferroehr")
    # FerroEHR deletes one template at a time via the extensions admin API
    raise HTTPException(
        status_code=400,
        detail=(
            "Bulk template delete is not supported on FerroEHR: "
            "delete templates one by one"
        ),
    )


async def delete_template_admin_ferroehr(
    request: Request,
    auth: str,
    url_base_management: str,
    templateid: str,
):
    """Delete a template via the extensions admin API.

    ``url_base_management`` is the extensions admin base
    (``rest/extensions/v1/admin/``) for FerroEHR sessions. FerroEHR
    refuses with 409 when the template is referenced by compositions.
    """
    logger = get_logger(request)
    logger.debug("inside delete_template_admin_ferroehr")
    async with shared_http_client(request) as client:
        myurl = url_normalize(url_base_management + "template/" + templateid)
        myresp = {}
        headers = {"Authorization": auth, "Content-Type": "application/json"}
        response = await fetch_delete_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["template"] = {
                "template": f"Template {templateid} deleted successfully."
            }
        return myresp
