from fastapi import HTTPException, Request
from url_normalize import url_normalize
from app.utils import get_logger
from app.backend_ferroehr import (
    get_http_timeout,
    shared_http_client,
    fetch_delete_data,
)


async def delete_composition_admin_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    compositionid: str,
):
    """Logical delete through the regular composition endpoint.

    FerroEHR has no admin composition delete; the openEHR DELETE takes the
    full version uid and keeps the history. ``url_base`` (not the admin
    base) is expected here, unlike the EHRbase routine.
    """
    logger = get_logger(request)
    logger.debug("inside delete_composition_admin_ferroehr")
    async with shared_http_client(request) as client:
        myurl = url_normalize(
            url_base + "ehr/" + ehrid + "/composition/" + compositionid
        )
        myresp = {}
        headers = {"Authorization": auth, "Content-Type": "application/json"}
        response = await fetch_delete_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["composition"] = {
                "composition": f"Composition {compositionid} for EHR {ehrid} deleted successfully."
            }
        return myresp
