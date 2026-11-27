from url_normalize import url_normalize
from app.utils import get_logger
from fastapi import Request
from app.backend_ferroehr import (
    get_http_timeout,
    parse_json_response,
    shared_http_client,
    fetch_get_data,
)

# FerroEHR admin report surface (tag admin-report): usage counts and a
# contribution report under the extensions admin base. The count endpoints
# answer text/plain, the report itself JSON. Optional filters are the
# openEHR Tool service name (a_service) and an ISO time interval.


def _report_params(a_service: str, time_interval: str) -> dict:
    params = {}
    if a_service:
        params["a_service"] = a_service
    if time_interval:
        params["time_interval"] = time_interval
    return params


async def get_report_composition_version_count_admin_ferroehr(
    request: Request,
    auth: str,
    url_base_management: str,
    a_service: str,
    time_interval: str,
):
    logger = get_logger(request)
    logger.debug("inside get_report_composition_version_count_admin_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(
                url_base_management + "report/composition_version/count"
            ),
            headers={"Authorization": auth, "Accept": "text/plain"},
            params=_report_params(a_service, time_interval),
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["count"] = response.text.strip()
        return myresp


async def get_report_contribution_admin_ferroehr(
    request: Request,
    auth: str,
    url_base_management: str,
    a_service: str,
    time_interval: str,
):
    logger = get_logger(request)
    logger.debug("inside get_report_contribution_admin_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(url_base_management + "report/contribution"),
            headers={"Authorization": auth, "Accept": "application/json"},
            params=_report_params(a_service, time_interval),
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["report"] = parse_json_response(response)
        return myresp


async def get_report_contribution_count_admin_ferroehr(
    request: Request,
    auth: str,
    url_base_management: str,
    a_service: str,
    time_interval: str,
):
    logger = get_logger(request)
    logger.debug("inside get_report_contribution_count_admin_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(url_base_management + "report/contribution/count"),
            headers={"Authorization": auth, "Accept": "text/plain"},
            params=_report_params(a_service, time_interval),
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["count"] = response.text.strip()
        return myresp


async def get_report_versioned_composition_count_admin_ferroehr(
    request: Request,
    auth: str,
    url_base_management: str,
    a_service: str,
    time_interval: str,
):
    logger = get_logger(request)
    logger.debug("inside get_report_versioned_composition_count_admin_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(
                url_base_management + "report/versioned_composition/count"
            ),
            headers={"Authorization": auth, "Accept": "text/plain"},
            params=_report_params(a_service, time_interval),
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["count"] = response.text.strip()
        return myresp
