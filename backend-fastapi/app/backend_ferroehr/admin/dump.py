from url_normalize import url_normalize
from app.utils import get_logger
from fastapi import Request
from app.backend_ferroehr import (
    get_http_timeout,
    parse_json_response,
    shared_http_client,
    fetch_post_data,
)

# FerroEHR bulk dump/load (tag admin-dump-load): POST a JSON selection and
# receive the dumped/loaded document. Both answer 200 with a JSON body.


def _dump_headers(auth: str) -> dict:
    return {
        "Authorization": auth,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


async def post_dump_admin_ferroehr(
    request: Request, auth: str, url_base_management: str, body: str
):
    logger = get_logger(request)
    logger.debug("inside post_dump_admin_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_post_data(
            client=client,
            url=url_normalize(url_base_management + "dump"),
            headers=_dump_headers(auth),
            data=body,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["dump"] = parse_json_response(response)
        return myresp


async def post_load_admin_ferroehr(
    request: Request, auth: str, url_base_management: str, body: str
):
    logger = get_logger(request)
    logger.debug("inside post_load_admin_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_post_data(
            client=client,
            url=url_normalize(url_base_management + "load"),
            headers=_dump_headers(auth),
            data=body,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["load"] = parse_json_response(response)
        return myresp
