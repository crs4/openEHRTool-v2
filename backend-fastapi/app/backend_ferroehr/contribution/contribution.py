from fastapi import HTTPException, Request
from url_normalize import url_normalize
from app.utils import get_logger
from app.backend_ferroehr import (
    get_http_timeout,
    parse_json_response,
    header_after,
    header_value,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
)


async def post_contribution_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    contribution: str,
    format: str,
):
    logger = get_logger(request)
    logger.debug("inside post_contribution_ferroehr")
    # FerroEHR reads the contribution envelope through the NewContribution
    # JSON schema only: openEHR publishes no CONTRIBUTION XML, so an XML
    # payload would be a 415 from the server - reject it with a clear message
    if format != "json":
        logger.error(f"Invalid enum value for FerroEHR: {format}")
        raise HTTPException(
            status_code=400,
            detail=f"Invalid enum value: {format} (FerroEHR accepts JSON contributions only)",
        )
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Prefer": "return=representation",
        }
        myurl = url_normalize(url_base + "ehr/" + ehrid + "/contribution")
        response = await fetch_post_data(
            client=client,
            url=myurl,
            headers=headers,
            data=contribution,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            try:
                myresp["contributionid"] = header_after(
                    response, "Location", "contribution/"
                )
            except HTTPException:
                # the contribution id is always in ETag as well
                myresp["contributionid"] = header_value(response, "ETag").replace(
                    '"', ""
                )
            myresp["contribution"] = {
                "status": myresp["status"],
                "contributionid": myresp["contributionid"],
            }
        return myresp


async def get_contribution_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    contributionid: str,
    ehrid: str,
    format: str,
):
    logger = get_logger(request)
    logger.debug("inside get_contribution_ferroehr")
    if format != "json":
        logger.error(f"Invalid enum value for FerroEHR: {format}")
        raise HTTPException(
            status_code=400,
            detail=f"Invalid enum value: {format} (FerroEHR serves JSON contributions only)",
        )
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Prefer": "return=representation",
        }
        myurl = url_normalize(
            url_base + "ehr/" + ehrid + "/contribution/" + contributionid
        )
        response = await fetch_get_data(
            client=client,
            url=myurl,
            headers=headers,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["contribution"] = parse_json_response(response)
        return myresp


async def get_contributions_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
    ehrid: str,
    offset: int,
    fetch: int,
):
    """List an EHR's CONTRIBUTIONs, newest-first (FerroEHR extension route).

    ``offset``/``fetch`` are FerroEHR paging parameters: they are only sent
    when the user actually provided them, so the server defaults apply.
    """
    logger = get_logger(request)
    logger.debug("inside get_contributions_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        params = {}
        if offset is not None:
            params["offset"] = offset
        if fetch is not None:
            params["fetch"] = fetch
        myurl = url_normalize(url_base_ext + "ehr/" + ehrid + "/contribution")
        response = await fetch_get_data(
            client=client,
            url=myurl,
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
            myresp["contributions"] = parse_json_response(response)
        return myresp
