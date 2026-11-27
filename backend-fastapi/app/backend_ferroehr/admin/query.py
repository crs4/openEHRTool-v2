from fastapi import Request
from url_normalize import url_normalize
from app.utils import get_logger
from app.backend_ferroehr import (
    get_http_timeout,
    shared_http_client,
    fetch_delete_data,
)


async def delete_query_admin_ferroehr(
    request: Request,
    auth: str,
    url_base_management: str,
    queryname: str,
    version: str,
):
    """Delete a stored query via the extensions admin API.

    ``url_base_management`` is the extensions admin base
    (``rest/extensions/v1/admin/``) for FerroEHR sessions, unlike the
    EHRbase routine which uses ``rest/admin/``.
    """
    logger = get_logger(request)
    logger.debug("inside delete_query_admin_ferroehr")
    async with shared_http_client(request) as client:
        myurl = url_normalize(
            url_base_management + "query/" + queryname + "/" + version
        )
        myresp = {}
        headers = {"Authorization": auth, "Content-Type": "application/json"}
        response = await fetch_delete_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["query"] = {
                "query": f"query={queryname} version={version} deleted successfully."
            }
        return myresp
