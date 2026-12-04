from fastapi import Request
from url_normalize import url_normalize
from app.utils import get_logger
from app.backend_ferroehr import (
    get_http_timeout,
    parse_json_response,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
)

# EHR export/import as openEHR MESSAGEs is a FerroEHR surface of its own: the
# released openEHR REST API publishes no extract/message endpoint, so FerroEHR
# serves the four routes under rest/extensions/v1/message (url_base_ext), not
# under the openEHR base. EHRbase has no equivalent.


def _message_headers(auth: str) -> dict:
    return {
        "Authorization": auth,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


async def post_export_message_ferroehr(
    request: Request, auth: str, url_base_ext: str, message: str
):
    """Export: the request body is an openEHR MESSAGE asking for data."""
    logger = get_logger(request)
    logger.debug("inside post_export_message_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_post_data(
            client=client,
            url=url_normalize(url_base_ext + "message/export"),
            headers=_message_headers(auth),
            data=message,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["message"] = parse_json_response(response)
        return myresp


async def get_ehr_export_ferroehr(
    request: Request, auth: str, url_base_ext: str, ehrid: str
):
    """Whole-EHR export, served as an openEHR MESSAGE."""
    logger = get_logger(request)
    logger.debug("inside get_ehr_export_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(url_base_ext + "message/export/" + ehrid),
            headers={"Authorization": auth, "Accept": "application/json"},
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["message"] = parse_json_response(response)
        return myresp


async def post_import_message_ferroehr(
    request: Request, auth: str, url_base_ext: str, message: str, ehr_id: str
):
    """Import into a new EHR (no ehr_id) or into the given one (query param)."""
    logger = get_logger(request)
    logger.debug("inside post_import_message_ferroehr")
    params = {"ehr_id": ehr_id} if ehr_id else None
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_post_data(
            client=client,
            url=url_normalize(url_base_ext + "message/import"),
            headers=_message_headers(auth),
            data=message,
            params=params,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["message"] = parse_json_response(response)
        return myresp


async def post_import_message_ehr_ferroehr(
    request: Request, auth: str, url_base_ext: str, ehrid: str, message: str
):
    """Import into a known EHR: the id travels in the path, 204 on success."""
    logger = get_logger(request)
    logger.debug("inside post_import_message_ehr_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_post_data(
            client=client,
            url=url_normalize(url_base_ext + "message/import/" + ehrid),
            headers=_message_headers(auth),
            data=message,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["message"] = {
                "status": myresp["status"],
                "action": f"Imported message into EHR {ehrid}",
            }
        return myresp
