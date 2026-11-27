from fastapi import Request
from url_normalize import url_normalize
from app.utils import get_logger
from app.backend_ferroehr import (
    get_http_timeout,
    parse_json_response,
    shared_http_client,
    fetch_get_data,
)

# Terminology lookup is a FerroEHR extension surface under
# ``rest/extensions/v1/terminology``: EHRbase ships no terminology API.


async def get_terminologies_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
):
    logger = get_logger(request)
    logger.debug("inside get_terminologies_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(url_base_ext + "terminology"),
            headers={
                "Authorization": auth,
                "Accept": "application/json",
            },
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["terminologies"] = parse_json_response(response)
        return myresp


async def get_terminology_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
    terminologyid: str,
):
    logger = get_logger(request)
    logger.debug("inside get_terminology_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(url_base_ext + "terminology/" + terminologyid),
            headers={
                "Authorization": auth,
                "Accept": "application/json",
            },
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["terminology"] = parse_json_response(response)
        return myresp


async def get_term_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
    terminologyid: str,
    code: str,
    at_date: str,
):
    logger = get_logger(request)
    logger.debug("inside get_term_ferroehr")
    params = {}
    if at_date:
        params["at_date"] = at_date
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(
                url_base_ext + "terminology/" + terminologyid + "/term/" + code
            ),
            headers={
                "Authorization": auth,
                "Accept": "application/json",
            },
            params=params,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["term"] = parse_json_response(response)
        return myresp


async def get_subsumes_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
    terminologyid: str,
    ref_code: str,
    candidate: str,
):
    logger = get_logger(request)
    logger.debug("inside get_subsumes_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(
                url_base_ext + "terminology/" + terminologyid + "/subsumes"
            ),
            headers={
                "Authorization": auth,
                "Accept": "application/json",
            },
            params={"ref_code": ref_code, "candidate": candidate},
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["subsumes"] = parse_json_response(response)
        return myresp


async def get_value_set_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
    terminologyid: str,
    valuesetid: str,
):
    logger = get_logger(request)
    logger.debug("inside get_value_set_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(
                url_base_ext
                + "terminology/"
                + terminologyid
                + "/value_set/"
                + valuesetid
            ),
            headers={
                "Authorization": auth,
                "Accept": "application/json",
            },
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["value_set"] = parse_json_response(response)
        return myresp


async def validate_value_set_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
    terminologyid: str,
    valuesetid: str,
    candidate_code: str,
    at_date: str,
):
    logger = get_logger(request)
    logger.debug("inside validate_value_set_ferroehr")
    params = {"candidate_code": candidate_code}
    if at_date:
        params["at_date"] = at_date
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(
                url_base_ext
                + "terminology/"
                + terminologyid
                + "/value_set/"
                + valuesetid
                + "/validate"
            ),
            headers={
                "Authorization": auth,
                "Accept": "application/json",
            },
            params=params,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["validate"] = parse_json_response(response)
        return myresp
