from fastapi import HTTPException, Request
from url_normalize import url_normalize
import json
import redis
from app.utils import get_logger, composition_check
from app.backend_ferroehr import (
    get_http_timeout,
    parse_json_response,
    header_after,
    etag_id,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
    fetch_put_data,
    fetch_delete_data,
)
from app.backend_ferroehr.ehr.ehr import (
    get_ehr_by_ehrid_ferroehr,
    post_ehr_by_ehrid_ferroehr,
)
from app.backend_ferroehr.sidebar.rsidebar.rsidebar import get_sidebar_ehrs_ferroehr
from lxml import etree

# FerroEHR selects the composition representation through content
# negotiation only: there is no ?format= query parameter anywhere.
COMPOSITION_CONTENT_TYPES = {
    "json": "application/json",
    "xml": "application/xml",
    "flat": "application/openehr.wt.flat+json",
    "structured": "application/openehr.wt.structured+json",
}


def _composition_headers(auth: str, format: str, templateid: str = "") -> dict:
    """Auth + content-negotiation headers for a composition payload.

    FLAT/STRUCTURED payloads cannot carry their own template id, so
    FerroEHR requires it in the ``openehr-template-id`` header.
    """
    if format not in COMPOSITION_CONTENT_TYPES:
        raise HTTPException(status_code=400, detail=f"Invalid enum value: {format}")
    headers = {
        "Authorization": auth,
        "Content-Type": COMPOSITION_CONTENT_TYPES[format],
        "Accept": COMPOSITION_CONTENT_TYPES[format],
        "Prefer": "return=representation",
    }
    if format in ("flat", "structured"):
        if not templateid:
            raise HTTPException(
                status_code=400,
                detail=f"templateid is required for {format} compositions on FerroEHR",
            )
        headers["openehr-template-id"] = templateid
    return headers


def _composition_id_from_response(response) -> str:
    """Version id of a freshly created composition.

    FerroEHR emits Location on creation (identifier in ETag as well); the
    Location extraction mirrors the EHRbase routine.
    """
    try:
        return header_after(response, "Location", "composition/")
    except HTTPException:
        return etag_id(response)


async def post_composition_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    url_base_ecis: str,
    ehrid: str,
    templateid: str,
    composition: str,
    format: str,
    ehrbase_version: str,
    check: bool,
):
    logger = get_logger(request)
    logger.debug("inside post_composition_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = _composition_headers(auth, format, templateid)
        myurl = url_normalize(url_base + "ehr/" + ehrid + "/composition")
        response = await fetch_post_data(
            client=client,
            url=myurl,
            headers=headers,
            data=composition,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["compositionid"] = _composition_id_from_response(response)
            myresp["composition"] = {
                "status": myresp["status"],
                "compositionid": myresp["compositionid"],
            }
            if check:
                respget = await get_composition_ferroehr(
                    request,
                    auth,
                    url_base,
                    url_base_ecis,
                    myresp["compositionid"],
                    ehrid,
                    format,
                    ehrbase_version,
                )
                if format != "xml":
                    composition_get = json.dumps(respget["composition"])
                else:
                    composition_get = respget["composition"]
                check_outcome = composition_check(composition, composition_get, format)
                if check_outcome == None:
                    myresp["composition"][
                        "check"
                    ] = "Successful. Retrieved and posted composition are the same"
                else:
                    myresp["composition"][
                        "check"
                    ] = "WARNING: Retrieved composition different from posted one"
                    myresp["composition"]["checkinfo"] = check_outcome
        return myresp


async def put_composition_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    url_base_ecis: str,
    ehrid: str,
    templateid: str,
    composition: str,
    format: str,
    ehrbase_version: str,
    check: bool,
    compositionvid: str,
):
    logger = get_logger(request)
    logger.debug("inside put_composition_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = _composition_headers(auth, format, templateid)
        # FerroEHR: the URL carries the bare object uuid, If-Match the
        # current version id
        headers["If-Match"] = compositionvid
        compositionid = compositionvid.split("::")[0]
        myurl = url_normalize(
            url_base + "ehr/" + ehrid + "/composition/" + compositionid
        )
        response = await fetch_put_data(
            client=client,
            url=myurl,
            headers=headers,
            data=composition,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            # the new version id is authoritative in the ETag; fall back
            # to bumping the version number when it is absent
            try:
                compositionvidnew = etag_id(response)
            except HTTPException:
                compositionvnum = int(compositionvid.split("::")[2]) + 1
                compositionvidnew = (
                    compositionvid.split("::")[0]
                    + "::"
                    + compositionvid.split("::")[1]
                    + "::"
                    + str(compositionvnum)
                )
            myresp["compositionvid"] = compositionvidnew
            myresp["composition"] = {
                "status": myresp["status"],
                "compositionvid": myresp["compositionvid"],
            }
            if check:
                respget = await get_composition_ferroehr(
                    request,
                    auth,
                    url_base,
                    url_base_ecis,
                    compositionvidnew,
                    ehrid,
                    format,
                    ehrbase_version,
                )
                if format != "xml":
                    composition_get = json.dumps(respget["composition"])
                else:
                    composition_get = respget["composition"]
                check_outcome = composition_check(composition, composition_get, format)
                if check_outcome == None:
                    myresp["composition"][
                        "check"
                    ] = "Successful. Retrieved and posted composition are the same"
                else:
                    myresp["composition"][
                        "check"
                    ] = "WARNING: Retrieved composition different from posted one"
                    myresp["composition"]["checkinfo"] = check_outcome
        return myresp


async def get_composition_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    url_base_ecis: str,
    compositionid: str,
    ehrid: str,
    format: str,
    ehrbase_version: str,
    templateid: str = "",
):
    """Retrieve one composition.

    A FLAT or STRUCTURED answer is a web-template rendering, and FerroEHR
    cannot tell which template to render it with, so the template id has to
    travel in the ``openehr-template-id`` header: without it the server (and
    ``_composition_headers``) refuses the request.
    """
    logger = get_logger(request)
    logger.debug("inside get_composition_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = _composition_headers(auth, format, templateid)
        # GET accepts a full version uid or a bare object uuid
        myurl = url_normalize(
            url_base + "ehr/" + ehrid + "/composition/" + compositionid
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
            if format == "xml":
                root = etree.fromstring(response.content)
                composition = etree.tostring(
                    root, encoding="unicode", method="xml", pretty_print=True
                )
            else:
                # FLAT/STRUCTURED come back as the web-template
                # representation itself (no {"composition": ...} wrapper)
                composition = parse_json_response(response)
            myresp["composition"] = composition
        return myresp


async def get_compositionv_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    compositionid: str,
    ehrid: str,
    option: int,
    data: str,
):
    logger = get_logger(request)
    logger.debug("inside get_compositionv_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        params = {}
        myurl = url_normalize(
            url_base + "ehr/" + ehrid + "/versioned_composition/" + compositionid
        )
        if option == 1:  # info
            pass
        elif option == 2:  # revision history
            myurl = url_normalize(
                url_base
                + "ehr/"
                + ehrid
                + "/versioned_composition/"
                + compositionid
                + "/revision_history"
            )
        elif option == 3:  # version at time
            params["version_at_time"] = data
            myurl = url_normalize(
                url_base
                + "ehr/"
                + ehrid
                + "/versioned_composition/"
                + compositionid
                + "/version"
            )
        elif option == 4:  # version by version
            myurl = url_normalize(
                url_base
                + "ehr/"
                + ehrid
                + "/versioned_composition/"
                + compositionid
                + "/version/"
                + data
            )
        elif option == 5:  # empty
            myurl = url_normalize(
                url_base
                + "ehr/"
                + ehrid
                + "/versioned_composition/"
                + compositionid
                + "/version"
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
            myresp["composition"] = parse_json_response(response)
        return myresp


async def delete_composition_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    compositionvid: str,
    ehrid: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_composition_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
        }
        # FerroEHR deletes are logical and take the FULL version uid
        myurl = url_normalize(
            url_base + "ehr/" + ehrid + "/composition/" + compositionvid
        )
        response = await fetch_delete_data(
            client=client,
            url=myurl,
            headers=headers,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["composition"] = {
                "status": myresp["status"],
                "action": f"Deleted composition {compositionvid} ehrid {ehrid}",
            }
        return myresp


async def get_example_composition_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    url_base_ecis: str,
    templateid: str,
    format: str,
    ehrbase_version: str,
):
    return await _example_composition_ferroehr(
        request, auth, url_base, templateid, format, "adl1.4"
    )


async def get_example_composition_adl2_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    templateid: str,
    format: str,
):
    """Example COMPOSITION generated from an ADL 2 template (FerroEHR only)."""
    return await _example_composition_ferroehr(
        request, auth, url_base, templateid, format, "adl2"
    )


async def _example_composition_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    templateid: str,
    format: str,
    adl: str,
):
    logger = get_logger(request)
    logger.debug("inside _example_composition_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        # the template id is in the URL, but flat/structured representations
        # also want it in the openehr-template-id header
        headers = _composition_headers(auth, format, templateid)
        myurl = url_normalize(
            url_base + "definition/template/" + adl + "/" + templateid + "/example"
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
            if format == "xml":
                root = etree.fromstring(response.content)
                composition = etree.tostring(
                    root, encoding="unicode", method="xml", pretty_print=True
                )
            else:
                composition = parse_json_response(response)
            myresp["composition"] = composition
        return myresp


# ---------------------------------------------------------------------------
# COMPOSITION item tags: FerroEHR only, EHRbase exposes no such endpoint
# ---------------------------------------------------------------------------
def _composition_tags_url(url_base: str, ehrid: str, compositionid: str) -> str:
    return url_normalize(
        url_base
        + "ehr/"
        + ehrid
        + "/composition/"
        + compositionid
        + "/tags"
    )


async def get_composition_tags_ferroehr(
    request: Request, auth: str, url_base: str, ehrid: str, compositionid: str
):
    logger = get_logger(request)
    logger.debug("inside get_composition_tags_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=_composition_tags_url(url_base, ehrid, compositionid),
            headers={
                "Authorization": auth,
                "Accept": "application/json",
            },
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["tags"] = parse_json_response(response)
        return myresp


async def put_composition_tags_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    compositionid: str,
    tags: str,
):
    logger = get_logger(request)
    logger.debug("inside put_composition_tags_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_put_data(
            client=client,
            url=_composition_tags_url(url_base, ehrid, compositionid),
            headers={
                "Authorization": auth,
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Prefer": "return=representation",
            },
            data=tags,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["tags"] = parse_json_response(response)
        return myresp


async def delete_composition_tag_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    compositionid: str,
    tagkey: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_composition_tag_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_delete_data(
            client=client,
            url=_composition_tags_url(url_base, ehrid, compositionid) + "/" + tagkey,
            headers={"Authorization": auth},
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["tags"] = {
                "status": "success",
                "action": f"Deleted tag key {tagkey} of composition {compositionid}",
            }
        return myresp


async def post_batch_composition_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    url_base_ecis: str,
    ehrid: str,
    templateid: str,
    compositions: list[str],
    format: str,
    ehrbase_version: str,
    check: bool,
    method: str,
    onthefly: bool,
    redis_client: redis.StrictRedis,
):
    logger = get_logger(request)
    logger.debug("inside post_batch_composition_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = _composition_headers(auth, format, templateid)

        if method == "sameehrid":
            if not ehrid:
                ehrresp = await post_ehr_by_ehrid_ferroehr(request, auth, url_base, "")
                if ehrresp["status_code"] >= 300:
                    raise HTTPException(
                        status_code=ehrresp["status_code"],
                        detail=f"Error creating EHR: {ehrresp['status']}",
                    )
                ehrid = ehrresp["ehrid"]
                redis_client.rpush("key_ehrs", ehrid)
            else:
                # see if ehrid exists
                try:
                    ehrresp = await get_ehr_by_ehrid_ferroehr(
                        request,
                        auth,
                        url_base,
                        ehrid,
                    )
                except Exception as e:
                    ehrresp2 = await post_ehr_by_ehrid_ferroehr(
                        request, auth, url_base, ehrid
                    )
                    if ehrresp2["status_code"] >= 300:
                        raise HTTPException(
                            status_code=ehrresp2["status_code"],
                            detail=f"Error creating EHR: {ehrresp2['status']}",
                        )
                    redis_client.rpush("key_ehrs", ehrid)

            myresp["ehrid"] = ehrid
            myurl = url_normalize(url_base + "ehr/" + ehrid + "/composition")
            compositionids = []
            for composition in compositions:
                response = await fetch_post_data(
                    client=client,
                    url=myurl,
                    headers=headers,
                    data=composition,
                    timeout=get_http_timeout(request),
                )
                if 200 <= response.status_code < 210:
                    compositionids.append(_composition_id_from_response(response))
            myresp["compositionids"] = compositionids
            myresp["composition"] = {
                "status": "success",
                "compositionids": compositionids,
                "ehrid": ehrid,
            }
            if check:
                checknosuccessful = []
                for i, compositionid in enumerate(compositionids):
                    respget = await get_composition_ferroehr(
                        request,
                        auth,
                        url_base,
                        url_base_ecis,
                        compositionid,
                        ehrid,
                        format,
                        ehrbase_version,
                    )
                    if format != "xml":
                        composition_get = json.dumps(respget["composition"])
                    else:
                        composition_get = respget["composition"]
                    check_outcome = composition_check(
                        compositions[i], composition_get, format
                    )
                    if check_outcome == None:
                        pass
                    else:
                        checknosuccessful.append(compositionid)
                        logger.error(
                            f"Composition {compositionid} check failed: {check_outcome}"
                        )
                if len(checknosuccessful) == 0:
                    myresp["composition"][
                        "check"
                    ] = "Successful. Retrieved and posted compositions are the same"
                else:
                    myresp["composition"][
                        "check"
                    ] = f"{len(checknosuccessful)} retrieved compositions belonging to checkinfo list are different from posted ones"
                    myresp["composition"]["checkinfo"] = checknosuccessful

        else:  # different ehrid
            ehrids = []
            numofehrs = len(compositions)
            if not onthefly:
                allehrs = await get_sidebar_ehrs_ferroehr(
                    request,
                    auth,
                    url_base,
                    redis_client,
                )
                if allehrs == [] and numofehrs > 0:
                    # without at least one EHR the reuse ratio below would
                    # divide by zero: ask for a different request instead
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            "No EHR available on the server: create an EHR first "
                            "or use onthefly=true"
                        ),
                    )
                ehrids.extend(allehrs)
                if len(ehrids) < numofehrs:
                    ratio = numofehrs // len(ehrids) + 1
                    for i in range(ratio):
                        ehrids.extend(allehrs)
                ehrids = ehrids[:numofehrs]
            else:
                for i in range(numofehrs):
                    ehrresp = await post_ehr_by_ehrid_ferroehr(
                        request, auth, url_base, ""
                    )
                    if ehrresp["status_code"] >= 300:
                        raise HTTPException(
                            status_code=ehrresp["status_code"],
                            detail=f"Error creating EHR: {ehrresp['status']}",
                        )
                    ehrids.append(ehrresp["ehrid"])
                    redis_client.rpush("key_ehrs", ehrresp["ehrid"])
            myresp["ehrids"] = ehrids
            compositionids = []
            for i, composition in enumerate(compositions):
                myurl = url_normalize(
                    url_base + "ehr/" + ehrids[i] + "/composition"
                )
                response = await fetch_post_data(
                    client=client,
                    url=myurl,
                    headers=headers,
                    data=composition,
                    timeout=get_http_timeout(request),
                )
                if 200 <= response.status_code < 210:
                    compositionids.append(_composition_id_from_response(response))
            myresp["compositionids"] = compositionids
            myresp["composition"] = {
                "status": "success",
                "compositionids": compositionids,
                "ehrids": ehrids,
            }
            if check:
                checknosuccessful = []
                i = 0
                for ehrid, compositionid in zip(ehrids, compositionids):
                    respget = await get_composition_ferroehr(
                        request,
                        auth,
                        url_base,
                        url_base_ecis,
                        compositionid,
                        ehrid,
                        format,
                        ehrbase_version,
                    )
                    if format != "xml":
                        composition_get = json.dumps(respget["composition"])
                    else:
                        composition_get = respget["composition"]
                    check_outcome = composition_check(
                        compositions[i], composition_get, format
                    )
                    if check_outcome != None:
                        checknosuccessful.append(compositionid)
                    i += 1
                if len(checknosuccessful) == 0:
                    myresp["composition"][
                        "check"
                    ] = "Successful. Retrieved and posted compositions are the same"
                else:
                    myresp["composition"][
                        "check"
                    ] = "The retrieved compositions belonging to checkinfo list are different from posted ones"
                    myresp["composition"]["checkinfo"] = checknosuccessful
        return myresp
