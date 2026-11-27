from url_normalize import url_normalize
from app.utils import get_logger
from fastapi import Request
from app.backend_ferroehr import (
    get_http_timeout,
    parse_json_response,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
    fetch_put_data,
)

# FerroEHR admin marks (tag admin-marks): access delay, opt-out and
# restrictions on EHRs, plus the retention policy. All live under the
# extensions admin base. The GETs take an ehr_id query parameter and
# answer JSON; the POST/PUT mutations take a JSON body and answer 204.


def _json_headers(auth: str) -> dict:
    return {
        "Authorization": auth,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


async def _get_mark(client, url: str, auth: str, request: Request, ehr_id: str):
    myresp = {}
    params = {"ehr_id": ehr_id} if ehr_id else None
    response = await fetch_get_data(
        client=client,
        url=url_normalize(url),
        headers={"Authorization": auth, "Accept": "application/json"},
        params=params,
        timeout=get_http_timeout(request),
    )
    myresp["status_code"] = response.status_code
    if 200 <= response.status_code < 210:
        myresp["status"] = "success"
        myresp["mark"] = parse_json_response(response)
    return myresp


async def _post_mark(
    client, url: str, auth: str, request: Request, body: str, action: str
):
    myresp = {}
    response = await fetch_post_data(
        client=client,
        url=url_normalize(url),
        headers=_json_headers(auth),
        data=body,
        timeout=get_http_timeout(request),
    )
    myresp["status_code"] = response.status_code
    if 200 <= response.status_code < 210:
        myresp["status"] = "success"
        myresp["mark"] = {"status": "success", "action": action}
    return myresp


async def get_access_delay_admin_ferroehr(
    request: Request, auth: str, url_base_management: str, ehr_id: str
):
    logger = get_logger(request)
    logger.debug("inside get_access_delay_admin_ferroehr")
    async with shared_http_client(request) as client:
        return await _get_mark(
            client, url_base_management + "access-delay", auth, request, ehr_id
        )


async def post_access_delay_admin_ferroehr(
    request: Request, auth: str, url_base_management: str, body: str
):
    logger = get_logger(request)
    logger.debug("inside post_access_delay_admin_ferroehr")
    async with shared_http_client(request) as client:
        return await _post_mark(
            client,
            url_base_management + "access-delay",
            auth,
            request,
            body,
            "Access delay set",
        )


async def post_access_delay_release_admin_ferroehr(
    request: Request, auth: str, url_base_management: str, body: str
):
    logger = get_logger(request)
    logger.debug("inside post_access_delay_release_admin_ferroehr")
    async with shared_http_client(request) as client:
        return await _post_mark(
            client,
            url_base_management + "access-delay/release",
            auth,
            request,
            body,
            "Access delay released",
        )


async def get_access_opt_out_admin_ferroehr(
    request: Request, auth: str, url_base_management: str, ehr_id: str
):
    logger = get_logger(request)
    logger.debug("inside get_access_opt_out_admin_ferroehr")
    async with shared_http_client(request) as client:
        return await _get_mark(
            client, url_base_management + "access-opt-out", auth, request, ehr_id
        )


async def post_access_opt_out_admin_ferroehr(
    request: Request, auth: str, url_base_management: str, body: str
):
    logger = get_logger(request)
    logger.debug("inside post_access_opt_out_admin_ferroehr")
    async with shared_http_client(request) as client:
        return await _post_mark(
            client,
            url_base_management + "access-opt-out",
            auth,
            request,
            body,
            "Access opt-out recorded",
        )


async def post_access_opt_out_reverse_admin_ferroehr(
    request: Request, auth: str, url_base_management: str, body: str
):
    logger = get_logger(request)
    logger.debug("inside post_access_opt_out_reverse_admin_ferroehr")
    async with shared_http_client(request) as client:
        return await _post_mark(
            client,
            url_base_management + "access-opt-out/reverse",
            auth,
            request,
            body,
            "Access opt-out reversed",
        )


async def get_access_restriction_admin_ferroehr(
    request: Request, auth: str, url_base_management: str, ehr_id: str
):
    logger = get_logger(request)
    logger.debug("inside get_access_restriction_admin_ferroehr")
    async with shared_http_client(request) as client:
        return await _get_mark(
            client, url_base_management + "access-restriction", auth, request, ehr_id
        )


async def post_access_restriction_admin_ferroehr(
    request: Request, auth: str, url_base_management: str, body: str
):
    logger = get_logger(request)
    logger.debug("inside post_access_restriction_admin_ferroehr")
    async with shared_http_client(request) as client:
        return await _post_mark(
            client,
            url_base_management + "access-restriction",
            auth,
            request,
            body,
            "Access restriction set",
        )


async def post_access_restriction_lift_admin_ferroehr(
    request: Request, auth: str, url_base_management: str, body: str
):
    logger = get_logger(request)
    logger.debug("inside post_access_restriction_lift_admin_ferroehr")
    async with shared_http_client(request) as client:
        return await _post_mark(
            client,
            url_base_management + "access-restriction/lift",
            auth,
            request,
            body,
            "Access restriction lifted",
        )


async def get_restriction_admin_ferroehr(
    request: Request, auth: str, url_base_management: str, ehr_id: str
):
    logger = get_logger(request)
    logger.debug("inside get_restriction_admin_ferroehr")
    async with shared_http_client(request) as client:
        return await _get_mark(
            client, url_base_management + "restriction", auth, request, ehr_id
        )


async def post_restriction_admin_ferroehr(
    request: Request, auth: str, url_base_management: str, body: str
):
    logger = get_logger(request)
    logger.debug("inside post_restriction_admin_ferroehr")
    async with shared_http_client(request) as client:
        return await _post_mark(
            client,
            url_base_management + "restriction",
            auth,
            request,
            body,
            "Restriction set",
        )


async def post_restriction_lift_admin_ferroehr(
    request: Request, auth: str, url_base_management: str, body: str
):
    logger = get_logger(request)
    logger.debug("inside post_restriction_lift_admin_ferroehr")
    async with shared_http_client(request) as client:
        return await _post_mark(
            client,
            url_base_management + "restriction/lift",
            auth,
            request,
            body,
            "Restriction lifted",
        )


async def get_retention_policy_admin_ferroehr(
    request: Request, auth: str, url_base_management: str
):
    logger = get_logger(request)
    logger.debug("inside get_retention_policy_admin_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(url_base_management + "retention/policy"),
            headers={"Authorization": auth, "Accept": "application/json"},
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["mark"] = parse_json_response(response)
        return myresp


async def put_retention_policy_admin_ferroehr(
    request: Request, auth: str, url_base_management: str, body: str
):
    logger = get_logger(request)
    logger.debug("inside put_retention_policy_admin_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_put_data(
            client=client,
            url=url_normalize(url_base_management + "retention/policy"),
            headers=_json_headers(auth),
            data=body,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["mark"] = {"status": "success", "action": "Retention policy set"}
        return myresp
