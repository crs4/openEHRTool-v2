from fastapi import HTTPException, Request
from url_normalize import url_normalize
from app.utils import get_logger
from app.backend_ferroehr import (
    get_http_timeout,
    parse_json_response,
    header_after,
    header_value,
    etag_id,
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

    FerroEHR answers with a weak validator (``W/"01a23798-…"``), so the id
    comes from ``etag_id``, which drops the ``W/`` along with the quotes:
    reading the header by hand leaves ``W/01a23798-…`` behind as the party
    id, and that id is refused on the next request.

    Some replies (e.g. an update without Prefer) carry neither ETag nor
    Location: in that case the id is simply not reported back. The Location
    of a party ends in ``demographic/{kind}/{id}``, so the id is its last
    segment - the kind is not part of it.
    """
    value = response.headers.get("ETag")
    if value is not None:
        return etag_id(response)
    location = response.headers.get("Location")
    if location is not None and "/demographic/" in location:
        return location.rstrip("/").split("/")[-1]
    return ""


def _demographic_body(response) -> dict | None:
    """Body of a demographic answer, or None when the server sends none.

    A delete answers 204 No Content (some tag updates do too): parsing that
    empty body as JSON fails, and the route then reports a server error for an
    operation the server carried out.
    """
    if response.status_code == 204 or not response.content:
        return None
    return parse_json_response(response)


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
            body = _demographic_body(response)
            if body is not None:
                myresp["party"] = body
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
            body = _demographic_body(response)
            myresp["tags"] = body if body is not None else {}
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
            body = _demographic_body(response)
            myresp["tags"] = body if body is not None else {}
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


# ---------------------------------------------------------------------------
# Demographic contributions and party relationships: FerroEHR keeps the
# whole demographic domain (including CONTRIBUTIONs and relationships)
# under rest/openehr/v1/demographic; EHRbase exposes none of it.
# ---------------------------------------------------------------------------
async def post_demographic_contribution_ferroehr(
    request: Request, auth: str, url_base: str, contribution: str
):
    logger = get_logger(request)
    logger.debug("inside post_demographic_contribution_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_post_data(
            client=client,
            url=url_normalize(url_base + "demographic/contribution"),
            headers=_demographic_headers(auth),
            data=contribution,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["contributionid"] = _party_id_from_response(response)
            myresp["contribution"] = parse_json_response(response)
        return myresp


async def get_demographic_contribution_ferroehr(
    request: Request, auth: str, url_base: str, contributionid: str
):
    logger = get_logger(request)
    logger.debug("inside get_demographic_contribution_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(
                url_base + "demographic/contribution/" + contributionid
            ),
            headers=_demographic_headers(auth),
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["contribution"] = parse_json_response(response)
        return myresp


def _party_relationship_url(url_base: str, relationshipid: str = "") -> str:
    return url_normalize(
        url_base + "demographic/party_relationship" + ("/" + relationshipid if relationshipid else "")
    )


async def post_party_relationship_ferroehr(
    request: Request, auth: str, url_base: str, relationship: str
):
    logger = get_logger(request)
    logger.debug("inside post_party_relationship_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_post_data(
            client=client,
            url=_party_relationship_url(url_base),
            headers=_demographic_headers(auth),
            data=relationship,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["relationshipid"] = _party_id_from_response(response)
            myresp["relationship"] = parse_json_response(response)
        return myresp


async def get_party_relationship_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    relationshipid: str,
    version_at_time: str,
):
    logger = get_logger(request)
    logger.debug("inside get_party_relationship_ferroehr")
    params = {"version_at_time": version_at_time} if version_at_time else None
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=_party_relationship_url(url_base, relationshipid),
            headers=_demographic_headers(auth),
            params=params,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["relationship"] = parse_json_response(response)
        return myresp


async def put_party_relationship_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    relationshipid: str,
    relationship: str,
    version: str,
):
    logger = get_logger(request)
    logger.debug("inside put_party_relationship_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = _demographic_headers(auth)
        if version:
            headers["If-Match"] = version
        response = await fetch_put_data(
            client=client,
            url=_party_relationship_url(url_base, relationshipid),
            headers=headers,
            data=relationship,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["relationshipid"] = _party_id_from_response(response)
            myresp["relationship"] = parse_json_response(response)
        return myresp


async def delete_party_relationship_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    relationshipid: str,
    version: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_party_relationship_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = _demographic_headers(auth)
        if version:
            headers["If-Match"] = version
        response = await fetch_delete_data(
            client=client,
            url=_party_relationship_url(url_base, relationshipid),
            headers=headers,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["relationship"] = {
                "status": myresp["status"],
                "action": f"Deleted party relationship {relationshipid}",
            }
        return myresp


async def get_reverse_relationships_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    partyid: str,
    version_at_time: str,
):
    logger = get_logger(request)
    logger.debug("inside get_reverse_relationships_ferroehr")
    params = {"version_at_time": version_at_time} if version_at_time else None
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(
                url_base + "demographic/party/" + partyid + "/reverse_relationships"
            ),
            headers=_demographic_headers(auth),
            params=params,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["relationship"] = parse_json_response(response)
        return myresp


async def get_versioned_party_relationship_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    relationshipid: str,
    option: int,
    data: str,
):
    """VERSIONED_PARTY_RELATIONSHIP container, same option codes as party:

    1 container info, 2 revision history, 3 version at time,
    4 version by version uid, 5 latest version.
    """
    logger = get_logger(request)
    logger.debug("inside get_versioned_party_relationship_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = _demographic_headers(auth)
        params = None
        base = "demographic/versioned_party_relationship/" + relationshipid
        myurl = url_normalize(url_base + base)
        if option == 1:  # info
            pass
        elif option == 2:  # revision history
            myurl = url_normalize(url_base + base + "/revision_history")
        elif option == 3:  # version at time
            params = {"version_at_time": data}
            myurl = url_normalize(url_base + base + "/version")
        elif option == 4:  # version by version uid
            myurl = url_normalize(url_base + base + "/version/" + data)
        elif option == 5:  # latest version
            myurl = url_normalize(url_base + base + "/version")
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
            myresp["relationship"] = parse_json_response(response)
        return myresp
