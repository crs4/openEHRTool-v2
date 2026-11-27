from fastapi import HTTPException, Request
from url_normalize import url_normalize
from app.utils import get_logger
from app.backend_ferroehr import (
    get_http_timeout,
    shared_http_client,
    fetch_delete_data,
)


async def put_template_admin_ferroehr(
    request: Request,
    auth: str,
    url_base_management: str,
    templateid: str,
    template: str,
):
    logger = get_logger(request)
    logger.debug("inside put_template_admin_ferroehr")
    # FerroEHR templates are immutable once loaded: there is no admin update
    raise HTTPException(
        status_code=400,
        detail="Template update is not supported on FerroEHR (templates are immutable)",
    )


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
