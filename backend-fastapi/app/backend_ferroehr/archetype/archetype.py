from fastapi import Request
from url_normalize import url_normalize
from app.utils import get_logger
from app.backend_ferroehr import (
    get_http_timeout,
    parse_json_response,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
    fetch_delete_data,
)

# Archetype storage is a FerroEHR extension surface: the routes live under
# ``rest/extensions/v1/definition/archetype`` and EHRbase has no equivalent.


def _archetype_list_params(offset: int, fetch: int) -> dict:
    """Paging parameters are only forwarded when the user provided them."""
    params = {}
    if offset is not None:
        params["offset"] = offset
    if fetch is not None:
        params["fetch"] = fetch
    return params


async def get_archetypes_adl14_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
    offset: int,
    fetch: int,
):
    logger = get_logger(request)
    logger.debug("inside get_archetypes_adl14_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(url_base_ext + "definition/archetype/adl1.4"),
            headers={
                "Authorization": auth,
                "Accept": "application/json",
            },
            params=_archetype_list_params(offset, fetch),
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["archetypes"] = parse_json_response(response)
        return myresp


async def post_archetype_adl14_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
    archetype: str,
):
    logger = get_logger(request)
    logger.debug("inside post_archetype_adl14_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        # the server accepts ADL 1.4 source text only. It answers with the id
        # as application/json and nothing else: asking for text/plain is
        # refused with 406 "this response is available as application json
        # only" *after* the archetype was stored, so the tool would report a
        # failure for a save that worked.
        response = await fetch_post_data(
            client=client,
            url=url_normalize(url_base_ext + "definition/archetype/adl1.4"),
            headers={
                "Authorization": auth,
                "Content-Type": "text/plain",
                "Accept": "application/json",
            },
            data=archetype,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            # the body is the id the server stored the archetype under, as a
            # JSON string: "openEHR-EHR-CLUSTER.x.v1.0.0"
            stored = parse_json_response(response)
            myresp["archetypeid"] = (
                stored.strip() if isinstance(stored, str) else response.text.strip()
            )
            myresp["archetype"] = {
                "status": myresp["status"],
                "archetypeid": myresp["archetypeid"],
            }
        return myresp


async def get_archetype_adl14_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
    archetypeid: str,
):
    logger = get_logger(request)
    logger.debug("inside get_archetype_adl14_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(
                url_base_ext + "definition/archetype/adl1.4/" + archetypeid
            ),
            headers={
                "Authorization": auth,
                "Accept": "text/plain",
            },
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["archetype"] = response.text
        return myresp


async def delete_archetype_adl14_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
    archetypeid: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_archetype_adl14_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_delete_data(
            client=client,
            url=url_normalize(
                url_base_ext + "definition/archetype/adl1.4/" + archetypeid
            ),
            headers={"Authorization": auth},
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["archetype"] = {
                "status": myresp["status"],
                "action": f"Deleted archetype {archetypeid}",
            }
        return myresp


async def convert_archetype_adl2_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
    archetypeid: str,
):
    """Convert a stored ADL 1.4 archetype to its ADL 2 (AOM2) JSON form."""
    logger = get_logger(request)
    logger.debug("inside convert_archetype_adl2_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(
                url_base_ext + "definition/archetype/adl1.4/" + archetypeid + "/adl2"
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
            myresp["archetype"] = parse_json_response(response)
        return myresp


async def get_archetypes_adl2_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
    offset: int,
    fetch: int,
):
    logger = get_logger(request)
    logger.debug("inside get_archetypes_adl2_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(url_base_ext + "definition/archetype/adl2"),
            headers={
                "Authorization": auth,
                "Accept": "application/json",
            },
            params=_archetype_list_params(offset, fetch),
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["archetypes"] = parse_json_response(response)
        return myresp


async def count_archetypes_adl2_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
):
    logger = get_logger(request)
    logger.debug("inside count_archetypes_adl2_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(url_base_ext + "definition/archetype/adl2/count"),
            headers={
                "Authorization": auth,
                # the count is served as application/json only: asking for
                # text/plain is refused with 406 "this response is available
                # as application/json only"
                "Accept": "application/json",
            },
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            # the body is the bare number: 8
            myresp["count"] = str(parse_json_response(response)).strip()
        return myresp


# ---------------------------------------------------------------------------
# ADL2 *artefacts*: the generic AOM2 artefact store (archetypes, templates,
# ... stored as ADL2). FerroEHR extension surface, no EHRbase equivalent.
# ---------------------------------------------------------------------------
async def get_artefacts_adl2_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
    offset: int,
    fetch: int,
):
    logger = get_logger(request)
    logger.debug("inside get_artefacts_adl2_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(url_base_ext + "definition/artefact/adl2"),
            headers={
                "Authorization": auth,
                "Accept": "application/json",
            },
            params=_archetype_list_params(offset, fetch),
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["artefacts"] = parse_json_response(response)
        return myresp


async def count_artefacts_adl2_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
):
    logger = get_logger(request)
    logger.debug("inside count_artefacts_adl2_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(url_base_ext + "definition/artefact/adl2/count"),
            headers={
                "Authorization": auth,
                # the count is served as application/json only: asking for
                # text/plain is refused with 406 "this response is available
                # as application/json only"
                "Accept": "application/json",
            },
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            # the body is the bare number: 10
            myresp["count"] = str(parse_json_response(response)).strip()
        return myresp


async def delete_artefact_adl2_ferroehr(
    request: Request,
    auth: str,
    url_base_ext: str,
    artefactid: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_artefact_adl2_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_delete_data(
            client=client,
            url=url_normalize(
                url_base_ext + "definition/artefact/adl2/" + artefactid
            ),
            headers={"Authorization": auth},
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["artefact"] = {
                "status": myresp["status"],
                "action": f"Deleted artefact {artefactid}",
            }
        return myresp
