from fastapi import Request
from url_normalize import url_normalize
from app.utils import get_logger
from app.backend_ferroehr import (
    get_http_timeout,
    parse_json_response,
    shared_http_client,
    fetch_get_data,
)


async def get_status_admin_ferroehr(request: Request, auth: str, url_base_management: str):
    """Admin availability probe: the extensions admin config endpoint.

    FerroEHR has no ``/admin/status``; ``GET {ext}/admin/config`` answers
    200 only when the admin API group is enabled (otherwise 405), which is
    exactly what the route uses this call for.
    """
    logger = get_logger(request)
    logger.debug("inside get_status_admin_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base_management + "config")
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["message"] = parse_json_response(response)
        return myresp
