from fastapi import FastAPI, HTTPException, Depends, Request
from url_normalize import url_normalize
import json
import httpx
from app.dependencies.redis_dependency import get_redis_client
from app.backend_redis.myredis import get_redis_status
import redis
from app.utils import get_logger
from app.backend_ehrbase import (
    get_http_timeout,
    parse_json_response,
    header_after,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
    fetch_put_data,
    fetch_delete_data,
)
from lxml import etree
from app.utils import get_logger, compareEhrbaseVersions, composition_check
from fastapi import HTTPException, Request
from app.backend_ehrbase.ehr.ehr import (
    get_ehr_by_ehrid_ehrbase,
    post_ehr_by_ehrid_ehrbase,
)
from app.backend_ehrbase.sidebar.rsidebar.rsidebar import get_sidebar_ehrs_ehrbase


def composition_post_url(
    url_base: str, url_base_ecis: str, ehrid: str, format: str, ehrbase_version: str
) -> str:
    """Endpoint to insert a composition, for both single and batch posts.

    EHRbase up to 2.5.0 converts flat/structured payloads through the ECIS
    endpoint: the openEHR one only supports those formats from 2.5.0 on, so
    the target depends on the server version (the ehr id travels in the
    ``ehrId`` query parameter on ECIS).
    """
    if (
        compareEhrbaseVersions(ehrbase_version, "2.5.0") <= 0
        and format in ("flat", "structured")
    ):
        return url_normalize(url_base_ecis + "composition")
    return url_normalize(url_base + "ehr/" + ehrid + "/composition")


async def post_composition_ehrbase(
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
    logger.debug("inside post_composition_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Prefer": "return=representation",
        }
        myurl = url_normalize(url_base + "ehr/" + ehrid + "/composition")
        if format == "xml":
            headers["Content-Type"] = "application/xml"
            headers["Accept"] = "application/xml"

            params = {"format": "XML"}
        elif format == "json":
            headers["Content-Type"] = "application/json"
            headers["Accept"] = "application/json"
            if compareEhrbaseVersions(ehrbase_version, "2.5.0") > 0:
                params = {"format": "JSON"}
            else:
                params = {"format": "RAW"}
        elif format == "structured":
            headers["Content-Type"] = "application/json"
            headers["Accept"] = "application/json"
            params = {"format": "STRUCTURED", "templateId": templateid, "ehrId": ehrid}
            if compareEhrbaseVersions(ehrbase_version, "2.5.0") <= 0:
                myurl = url_normalize(url_base_ecis + "composition")
        elif format == "flat":
            headers["Content-Type"] = "application/json"
            headers["Accept"] = "application/json"
            headers["Prefer"] = "return=representation"
            params = {"format": "FLAT", "templateId": templateid, "ehrId": ehrid}
            if compareEhrbaseVersions(ehrbase_version, "2.5.0") <= 0:
                myurl = url_normalize(url_base_ecis + "composition")
        else:
            logger.error(f"Invalid enum value: {format}")
            raise HTTPException(status_code=400, detail=f"Invalid enum value: {format}")
        response = await fetch_post_data(
            client=client,
            url=myurl,
            headers=headers,
            data=composition,
            params=params,
            timeout=get_http_timeout(request),
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["compositionid"] = header_after(response, "Location", "composition/")
            myresp["composition"] = {
                "status": myresp["status"],
                "compositionid": myresp["compositionid"],
            }
            if check:
                respget = await get_composition_ehrbase(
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
                pass
        return myresp


async def put_composition_ehrbase(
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
    logger.debug("inside put_composition_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Prefer": "return=representation",
            "If-Match": compositionvid,
        }
        compositionid = compositionvid.split("::")[0]
        myurl = url_normalize(
            url_base + "ehr/" + ehrid + "/composition/" + compositionid
        )
        if format == "xml":
            headers["Content-Type"] = "application/xml"
            headers["Accept"] = "application/xml"
            params = {"format": "XML"}
        elif format == "json":
            headers["Content-Type"] = "application/json"
            headers["Accept"] = "application/json"
            if compareEhrbaseVersions(ehrbase_version, "2.5.0") > 0:
                params = {"format": "JSON"}
            else:
                params = {"format": "RAW"}
        elif format == "structured":
            headers["Content-Type"] = "application/json"
            headers["Accept"] = "application/json"
            params = {"format": "STRUCTURED", "templateId": templateid, "ehrId": ehrid}
            if compareEhrbaseVersions(ehrbase_version, "2.5.0") <= 0:
                myurl = url_normalize(url_base_ecis + "composition/" + compositionid)
        elif format == "flat":
            headers["Content-Type"] = "application/json"
            headers["Accept"] = "application/json"
            headers["Prefer"] = "return=representation"
            params = {"format": "FLAT", "templateId": templateid, "ehrId": ehrid}
            if compareEhrbaseVersions(ehrbase_version, "2.5.0") <= 0:
                myurl = url_normalize(url_base_ecis + "composition/" + compositionid)
        else:
            logger.error(f"Invalid enum value: {format}")
            raise HTTPException(status_code=400, detail=f"Invalid enum value: {format}")
        response = await fetch_put_data(
            client=client,
            url=myurl,
            headers=headers,
            data=composition,
            params=params,
            timeout=get_http_timeout(request),
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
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
                respget = await get_composition_ehrbase(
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
                pass
        return myresp


async def get_composition_ehrbase(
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

    ``templateid`` is part of the shared signature: EHRbase names the
    generation in the ``?format=`` parameter and needs no template to render
    FLAT/STRUCTURED, so the value is ignored here (FerroEHR requires it in the
    ``openehr-template-id`` header instead).
    """
    logger = get_logger(request)
    logger.debug("inside get_composition_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Prefer": "return=representation",
        }
        myurl = url_normalize(
            url_base + "ehr/" + ehrid + "/composition/" + compositionid
        )
        if format == "xml":
            headers["Accept"] = "application/xml"
            headers["Content-Type"] = "application/xml"
            params = {"format": "XML"}
        elif format == "json":
            headers["Accept"] = "application/json"
            headers["Content-Type"] = "application/json"
            params = {"format": "JSON"}
        elif format == "structured":
            headers["Accept"] = "application/json"
            headers["Content-Type"] = "application/json"
            params = {"format": "STRUCTURED", "ehrId": ehrid}
            if compareEhrbaseVersions(ehrbase_version, "2.5.0") <= 0:
                myurl = url_normalize(url_base_ecis + "composition/" + compositionid)
        elif format == "flat":
            headers["Accept"] = "application/json"
            headers["Content-Type"] = "application/json"
            params = {"format": "FLAT", "ehrId": ehrid}
            if compareEhrbaseVersions(ehrbase_version, "2.5.0") <= 0:
                myurl = url_normalize(url_base_ecis + "composition/" + compositionid)
        else:
            logger.error(f"Invalid enum value: {format}")
            raise HTTPException(status_code=400, detail=f"Invalid enum value: {format}")
        response = await fetch_get_data(
            client=client,
            url=myurl,
            headers=headers,
            params=params,
            timeout=get_http_timeout(request),
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            composition = ""
            if format == "xml":
                root = etree.fromstring(response.content)
                composition = etree.tostring(
                    root, encoding="unicode", method="xml", pretty_print=True
                )
            elif format == "json":
                composition = parse_json_response(response)
            elif format == "structured":
                if compareEhrbaseVersions(ehrbase_version, "2.5.0") > 0:
                    composition = parse_json_response(response)
                else:
                    composition = parse_json_response(response)["composition"]
            elif format == "flat":
                if compareEhrbaseVersions(ehrbase_version, "2.5.0") > 0:
                    composition = parse_json_response(response)
                else:
                    composition = parse_json_response(response)["composition"]
            else:
                logger.error(f"Invalid enum value: {format}")
                raise HTTPException(
                    status_code=400, detail=f"Invalid enum value: {format}"
                )

            myresp["composition"] = composition
        return myresp


async def get_compositionv_ehrbase(
    request: Request,
    auth: str,
    url_base: str,
    compositionid: str,
    ehrid: str,
    option: int,
    data: str,
):
    logger = get_logger(request)
    logger.debug("inside get_compositionv_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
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
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["composition"] = parse_json_response(response)
        return myresp


async def delete_composition_ehrbase(
    request: Request,
    auth: str,
    url_base: str,
    compositionvid: str,
    ehrid: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_composition_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
        }
        myurl = url_normalize(
            url_base + "ehr/" + ehrid + "/composition/" + compositionvid
        )
        params = {}
        response = await fetch_delete_data(
            client=client,
            url=myurl,
            headers=headers,
            params=params,
            timeout=get_http_timeout(request),
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["composition"] = {
                "status": myresp["status"],
                "action": f"Deleted composition {compositionvid} ehrid {ehrid}",
            }
        return myresp


async def get_example_composition_ehrbase(
    request: Request,
    auth: str,
    url_base: str,
    url_base_ecis: str,
    templateid: str,
    format: str,
    ehrbase_version: str,
):
    logger = get_logger(request)
    logger.debug("inside get_example_composition_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Prefer": "return=representation",
        }
        myurl = url_normalize(
            url_base + "definition/template/adl1.4/" + templateid + "/example"
        )
        params = {}
        if format == "xml":
            headers["Accept"] = "application/xml"
            headers["Content-Type"] = "application/xml"
            params = {"format": "XML"}
        elif format == "json":
            headers["Accept"] = "application/json"
            headers["Content-Type"] = "application/json"
            params = {"format": "JSON"}
        elif format == "structured":
            headers["Accept"] = "application/json"
            headers["Content-Type"] = "application/json"
            params = {"format": "STRUCTURED"}
            if compareEhrbaseVersions(ehrbase_version, "2.5.0") <= 0:
                myurl = url_normalize(
                    url_base_ecis + "template/" + templateid + "/example"
                )
        elif format == "flat":
            headers["Accept"] = "application/json"
            headers["Content-Type"] = "application/json"
            params = {"format": "FLAT"}
            if compareEhrbaseVersions(ehrbase_version, "2.5.0") <= 0:
                myurl = url_normalize(
                    url_base_ecis + "template/" + templateid + "/example"
                )
        else:
            logger.error(f"Invalid enum value: {format}")
            raise HTTPException(status_code=400, detail=f"Invalid enum value: {format}")
        response = await fetch_get_data(
            client=client,
            url=myurl,
            headers=headers,
            params=params,
            timeout=get_http_timeout(request),
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            composition = ""
            if format == "xml":
                root = etree.fromstring(response.content)
                composition = etree.tostring(
                    root, encoding="unicode", method="xml", pretty_print=True
                )
            elif format == "json":
                composition = parse_json_response(response)
            elif format == "structured":
                if compareEhrbaseVersions(ehrbase_version, "2.5.0") > 0:
                    composition = parse_json_response(response)
                else:
                    composition = parse_json_response(response)["composition"]
            elif format == "flat":
                if compareEhrbaseVersions(ehrbase_version, "2.5.0") > 0:
                    composition = parse_json_response(response)
                else:
                    composition = parse_json_response(response)["composition"]
            else:
                logger.error(f"Invalid enum value: {format}")
                raise HTTPException(
                    status_code=400, detail=f"Invalid enum value: {format}"
                )

            myresp["composition"] = composition
        return myresp


async def post_batch_composition_ehrbase(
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
    logger.debug("inside post_batch_composition_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Prefer": "return=representation",
        }
        if format == "xml":
            headers["Content-Type"] = "application/xml"
            headers["Accept"] = "application/xml"

            params = {"format": "XML"}
        elif format == "json":
            headers["Content-Type"] = "application/json"
            headers["Accept"] = "application/json"
            if compareEhrbaseVersions(ehrbase_version, "2.5.0") > 0:
                params = {"format": "JSON"}
            else:
                params = {"format": "RAW"}
        elif format == "structured":
            headers["Content-Type"] = "application/json"
            headers["Accept"] = "application/json"
            params = {"format": "STRUCTURED", "templateId": templateid, "ehrId": ehrid}
        elif format == "flat":
            headers["Content-Type"] = "application/json"
            headers["Accept"] = "application/json"
            headers["Prefer"] = "return=representation"
            params = {"format": "FLAT", "templateId": templateid, "ehrId": ehrid}
        else:
            logger.error(f"Invalid enum value: {format}")
            raise HTTPException(status_code=400, detail=f"Invalid enum value: {format}")

        if method == "sameehrid":
            if not ehrid:
                ehrresp = await post_ehr_by_ehrid_ehrbase(request, auth, url_base, "")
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
                    ehrresp = await get_ehr_by_ehrid_ehrbase(
                        request,
                        auth,
                        url_base,
                        ehrid,
                    )
                except Exception as e:
                    ehrresp2 = await post_ehr_by_ehrid_ehrbase(
                        request, auth, url_base, ehrid
                    )
                    if ehrresp2["status_code"] >= 300:
                        raise HTTPException(
                            status_code=ehrresp2["status_code"],
                            detail=f"Error creating EHR: {ehrresp2['status']}",
                        )
                    redis_client.rpush("key_ehrs", ehrid)

            myresp["ehrid"] = ehrid
            if "ehrId" in params:
                # the id may have been created just above, and the ECIS
                # endpoint of EHRbase <= 2.5.0 takes it as a query parameter
                params["ehrId"] = ehrid
            myurl = composition_post_url(
                url_base, url_base_ecis, ehrid, format, ehrbase_version
            )
            compositionids = []
            for composition in compositions:
                response = await fetch_post_data(
                    client=client,
                    url=myurl,
                    headers=headers,
                    data=composition,
                    params=params,
                    timeout=get_http_timeout(request),
                )
                response.raise_for_status()
                if 200 <= response.status_code < 210:
                    compositionids.append(
                        header_after(response, "Location", "composition/")
                    )
            myresp["compositionids"] = compositionids
            myresp["composition"] = {
                "status": "success",
                "compositionids": compositionids,
                "ehrid": ehrid,
            }
            if check:
                checknosuccessful = []
                for i, compositionid in enumerate(compositionids):
                    respget = await get_composition_ehrbase(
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
                allehrs = await get_sidebar_ehrs_ehrbase(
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
                    ehrresp = await post_ehr_by_ehrid_ehrbase(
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
                myurl = composition_post_url(
                    url_base, url_base_ecis, ehrids[i], format, ehrbase_version
                )
                post_params = dict(params)
                if "ehrId" in post_params:
                    # one target EHR per composition: the ECIS endpoint of
                    # EHRbase <= 2.5.0 reads the id from the query parameters
                    post_params["ehrId"] = ehrids[i]
                response = await fetch_post_data(
                    client=client,
                    url=myurl,
                    headers=headers,
                    data=composition,
                    params=post_params,
                    timeout=get_http_timeout(request),
                )
                response.raise_for_status()
                if 200 <= response.status_code < 210:
                    compositionids.append(
                        header_after(response, "Location", "composition/")
                    )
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
                    respget = await get_composition_ehrbase(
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


# ---------------------------------------------------------------------------
# Item tags: EHRbase serves them under the experimental Item Tag API,
# ``rest/experimental/tags/ehr/{ehr_id}/composition/{vuid}/item_tag`` (the
# server must run with ehrbase.rest.experimental.tags.enabled=true). The API
# is bulk: GET answers the whole list, PUT upserts an array of ItemTagDto,
# and DELETE takes tag ids in the body, so deleting one key means looking
# its id up with a GET first.
# ---------------------------------------------------------------------------
def _item_tag_url(url_base_tags: str, ehrid: str, kind: str, targetid: str) -> str:
    return url_normalize(
        url_base_tags + "ehr/" + ehrid + "/" + kind + "/" + targetid + "/item_tag"
    )


async def get_composition_tags_ehrbase(
    request: Request, auth: str, url_base_tags: str, ehrid: str, compositionid: str
):
    logger = get_logger(request)
    logger.debug("inside get_composition_tags_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=_item_tag_url(url_base_tags, ehrid, "composition", compositionid),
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


async def put_composition_tags_ehrbase(
    request: Request,
    auth: str,
    url_base_tags: str,
    ehrid: str,
    compositionid: str,
    tags: str,
):
    logger = get_logger(request)
    logger.debug("inside put_composition_tags_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_put_data(
            client=client,
            url=_item_tag_url(url_base_tags, ehrid, "composition", compositionid),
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


async def delete_composition_tag_ehrbase(
    request: Request,
    auth: str,
    url_base_tags: str,
    ehrid: str,
    compositionid: str,
    tagkey: str,
):
    """Delete every item tag carrying ``tagkey`` from the composition.

    The EHRbase DELETE takes tag ids in the body, so the ids of the
    requested key are looked up with a GET first; a key nobody holds is a
    404 the route can surface instead of a silent success.
    """
    logger = get_logger(request)
    logger.debug("inside delete_composition_tag_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = _item_tag_url(url_base_tags, ehrid, "composition", compositionid)
        response = await fetch_get_data(
            client=client,
            url=myurl,
            headers={"Authorization": auth, "Accept": "application/json"},
            timeout=get_http_timeout(request),
        )
        tag_ids = [
            tag.get("id")
            for tag in parse_json_response(response)
            if isinstance(tag, dict) and tag.get("key") == tagkey and tag.get("id")
        ]
        if not tag_ids:
            raise HTTPException(
                status_code=404,
                detail=f"No tag with key '{tagkey}' on composition {compositionid}",
            )
        response = await fetch_delete_data(
            client=client,
            url=myurl,
            headers={"Authorization": auth, "Content-Type": "application/json"},
            data=json.dumps(tag_ids),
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
