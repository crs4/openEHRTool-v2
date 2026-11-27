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
    fetch_put_data,
    fetch_delete_data,
)


def _demographic_headers(auth: str) -> dict:
    return {
        "Authorization": auth,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Prefer": "return=representation",
    }


def _party_id_from_response(response) -> str:
    """Uid-based id of a freshly created party (ETag authoritative).

    Some replies (e.g. an update without Prefer) carry neither ETag nor
    Location: in that case the id is simply not reported back.
    """
    value = response.headers.get("ETag")
    if value is not None:
        return value.replace('"', "")
    location = response.headers.get("Location")
    if location is not None and "/demographic/" in location:
        return location.split("/demographic/")[-1]
    return ""


async def create_party_ferroehr(
    request: Request, auth: str, url_base: str, partytype: str, party: str
):
    logger = get_logger(request)
    logger.debug("inside create_party_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base + "demographic/" + partytype)
        response = await fetch_post_data(
            client=client,
            url=myurl,
            headers=_demographic_headers(auth),
            data=party,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["partyid"] = _party_id_from_response(response)
            myresp["party"] = parse_json_response(response)
        return myresp


async def get_party_ferroehr(
    request: Request, auth: str, url_base: str, partytype: str, partyid: str
):
    logger = get_logger(request)
    logger.debug("inside get_party_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(
            url_base + "demographic/" + partytype + "/" + partyid
        )
        response = await fetch_get_data(
            client=client,
            url=myurl,
            headers=_demographic_headers(auth),
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["party"] = parse_json_response(response)
        return myresp


async def put_party_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    partytype: str,
    partyid: str,
    party: str,
    version: str,
):
    logger = get_logger(request)
    logger.debug("inside put_party_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = _demographic_headers(auth)
        # FerroEHR concurrency: If-Match carries the current version id
        if version:
            headers["If-Match"] = version
        myurl = url_normalize(
            url_base + "demographic/" + partytype + "/" + partyid
        )
        response = await fetch_put_data(
            client=client,
            url=myurl,
            headers=headers,
            data=party,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["partyid"] = _party_id_from_response(response)
            myresp["party"] = parse_json_response(response)
        return myresp


async def delete_party_ferroehr(
    request: Request, auth: str, url_base: str, partytype: str, partyid: str
):
    logger = get_logger(request)
    logger.debug("inside delete_party_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(
            url_base + "demographic/" + partytype + "/" + partyid
        )
        response = await fetch_delete_data(
            client=client,
            url=myurl,
            headers=_demographic_headers(auth),
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["party"] = parse_json_response(response)
        return myresp


async def get_party_tags_ferroehr(
    request: Request, auth: str, url_base: str, partytype: str, partyid: str
):
    logger = get_logger(request)
    logger.debug("inside get_party_tags_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(
            url_base + "demographic/" + partytype + "/" + partyid + "/tags"
        )
        response = await fetch_get_data(
            client=client,
            url=myurl,
            headers=_demographic_headers(auth),
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["tags"] = parse_json_response(response)
        return myresp


async def put_party_tags_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    partytype: str,
    partyid: str,
    tags: str,
):
    logger = get_logger(request)
    logger.debug("inside put_party_tags_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(
            url_base + "demographic/" + partytype + "/" + partyid + "/tags"
        )
        response = await fetch_put_data(
            client=client,
            url=myurl,
            headers=_demographic_headers(auth),
            data=tags,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["tags"] = parse_json_response(response)
        return myresp


async def delete_party_tag_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    partytype: str,
    partyid: str,
    tagkey: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_party_tag_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(
            url_base + "demographic/" + partytype + "/" + partyid + "/tags/" + tagkey
        )
        response = await fetch_delete_data(
            client=client,
            url=myurl,
            headers=_demographic_headers(auth),
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["tags"] = parse_json_response(response)
        return myresp


async def get_versioned_party_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    partyid: str,
    option: int,
    data: str,
):
    """VERSIONED_PARTY container, mirroring the composition option codes:

    1 container info, 2 revision history, 3 version at time,
    4 version by version uid, 5 latest version.
    """
    logger = get_logger(request)
    logger.debug("inside get_versioned_party_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = _demographic_headers(auth)
        params = None
        myurl = url_normalize(
            url_base + "demographic/versioned_party/" + partyid
        )
        if option == 1:  # info
            pass
        elif option == 2:  # revision history
            myurl = url_normalize(
                url_base
                + "demographic/versioned_party/"
                + partyid
                + "/revision_history"
            )
        elif option == 3:  # version at time
            params = {"version_at_time": data}
            myurl = url_normalize(
                url_base + "demographic/versioned_party/" + partyid + "/version"
            )
        elif option == 4:  # version by version uid
            myurl = url_normalize(
                url_base
                + "demographic/versioned_party/"
                + partyid
                + "/version/"
                + data
            )
        elif option == 5:  # latest version
            myurl = url_normalize(
                url_base + "demographic/versioned_party/" + partyid + "/version"
            )
        else:
            logger.error(f"Invalid option value: {option}")
            raise HTTPException(
                status_code=400, detail=f"Invalid option value: {option}"
            )
        response = await fetch_get_data(
            client=client,
            url=myurl,
            headers=headers,
            params=params,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["party"] = parse_json_response(response)
        return myresp
