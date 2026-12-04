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
    header_value,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
    fetch_put_data,
    fetch_delete_data,
)
from lxml import etree


async def get_ehr_by_ehrid_ehrbase(
    request: Request, auth: str, url_base: str, ehrid: str
):
    logger = get_logger(request)
    logger.debug("inside get_ehr_by_ehrid_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base + "ehr/" + ehrid)
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Prefer": "return={representation|minimal}",
        }
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehr"] = parse_json_response(response)
        return myresp


async def get_ehr_by_sid_sns_ehrbase(
    request: Request, auth: str, url_base: str, subjectid: str, subjectnamespace: str
):
    logger = get_logger(request)
    logger.debug("inside get_ehr_by_sid_sns_ehrbase")
    async with shared_http_client(request) as client:
        myurl = url_normalize(url_base + "ehr")
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Prefer": "return={representation|minimal}",
        }
        params = {"subject_id": subjectid, "subject_namespace": subjectnamespace}
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, params=params, timeout=get_http_timeout(request)
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehr"] = parse_json_response(response)
            myresp["ehrid"] = myresp["ehr"]["ehr_id"]["value"]
        return myresp


async def post_ehr_by_ehrid_ehrbase(
    request: Request, auth: str, url_base: str, ehrid: str
):
    logger = get_logger(request)
    logger.debug("inside post_ehr_by_ehrid_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/JSON",
            "Accept": "application/json",
            "Prefer": "return={representation|minimal}",
        }
        if ehrid:
            myurl = url_normalize(url_base + "ehr/" + ehrid)
            response = await fetch_put_data(
                client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
            )
        else:
            myurl = url_normalize(url_base + "ehr")
            response = await fetch_post_data(
                client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
            )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehrid"] = header_value(response, "ETag").replace('"', "")
            myresp["ehr"] = {"status": myresp["status"], "ehrid": myresp["ehrid"]}
        return myresp


async def post_ehr_by_sid_sns_ehrbase(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    subjectid: str,
    subjectnamespace: str,
):
    logger = get_logger(request)
    logger.debug("inside post_ehr_by_sid_sns_ehrbase")
    body1 = """
    {
    "_type" : "EHR_STATUS",
    "name" : {
        "_type" : "DV_TEXT",
        "value" : "EHR Status"
    },
    "subject" : {
        "_type" : "PARTY_SELF",
        "external_ref" : {
            "_type" : "PARTY_REF",
    """
    body2 = f'   "namespace" : "{subjectnamespace}",'
    body3 = """
            "type" : "PERSON",
            "id" : {
            "_type" : "GENERIC_ID",
    """
    body4 = f'	"value" : "{subjectid}",\n'
    body5 = """
          "scheme" : "id_scheme"
            }
        }
    },
    "archetype_node_id" : "openEHR-EHR-EHR_STATUS.generic.v1",
    "is_modifiable" : true,
    "is_queryable" : true
    }
    """
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/JSON",
            "Accept": "application/json",
            "Prefer": "return={representation|minimal}",
        }
        body = body1 + body2 + body3 + body4 + body5
        if ehrid:
            myurl = url_normalize(url_base + "ehr/" + ehrid)
            response = await fetch_put_data(
                client=client, url=myurl, headers=headers, timeout=get_http_timeout(request), data=body
            )
        else:
            myurl = url_normalize(url_base + "ehr")
            response = await fetch_post_data(
                client=client, url=myurl, headers=headers, timeout=get_http_timeout(request), data=body
            )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehrid"] = header_value(response, "ETag").replace('"', "")
            myresp["ehr"] = {"status": myresp["status"], "ehrid": myresp["ehrid"]}
        return myresp


async def post_ehr_by_ehrstatus_ehrbase(
    request: Request, auth: str, url_base: str, ehrstatus: str
):
    logger = get_logger(request)
    logger.debug("inside post_ehr_by_ehrstatus_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/JSON",
            "Accept": "application/json",
            "Prefer": "return={representation|minimal}",
        }
        myurl = url_normalize(url_base + "ehr")
        response = await fetch_post_data(
            client=client, url=myurl, headers=headers, data=ehrstatus, timeout=get_http_timeout(request)
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehrid"] = header_value(response, "ETag").replace('"', "")
            myresp["ehr"] = {"status": myresp["status"], "ehrid": myresp["ehrid"]}
        return myresp


async def put_ehrstatus_ehrbase(
    request: Request,
    auth: str,
    url_base: str,
    ehrstatus: str,
    ehrid: str,
    ehrstatusversion: str,
):
    logger = get_logger(request)
    logger.debug("inside put_ehrstatus_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        params = {"format": "RAW"}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/JSON",
            "Accept": "application/json",
            "Prefer": "return={representation|minimal}",
            "If-Match": ehrstatusversion,
        }
        myurl = url_normalize(url_base + "ehr/" + ehrid + "/ehr_status")
        response = await fetch_put_data(
            client=client,
            url=myurl,
            headers=headers,
            data=ehrstatus,
            params=params,
            timeout=get_http_timeout(request),
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehr"] = {
                "status": myresp["status"],
                "ehrid": ehrid,
                "ehrstatusVersionedId": ehrstatusversion,
            }
        return myresp


async def get_ehrstatus_ehrbase(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    data: str,
    option: int,
):
    logger = get_logger(request)
    logger.debug("inside get_ehrstatus_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base + "ehr/" + ehrid + "/ehr_status")
        params = {}
        headers = {"Authorization": auth, "Content-Type": "application/json"}
        if option == 3:  # data=versionedid
            myurl = url_normalize(url_base + "ehr/" + ehrid + "/ehr_status/" + data)
        elif option == 2:  # data=version_at_time
            params = {"version_at_time": data}
        logger.debug("myurl: %s", myurl)
        logger.debug("params: %s", params)
        logger.debug("headers: %s", headers)
        logger.debug("option: %s", option)
        logger.debug("data: %s", data)
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, params=params, timeout=get_http_timeout(request)
        )
        # logger.debug(f"response.text={response.text}")
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehrstatus"] = parse_json_response(response)
        return myresp


async def get_ehrstatus_versioned_ehrbase(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    data: str,
    option: int,
):
    logger = get_logger(request)
    logger.debug("inside get_ehrstatus_versioned_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base + "ehr/" + ehrid + "/versioned_ehr_status")
        params = {}
        headers = {"Authorization": auth, "Content-Type": "application/json"}
        if option == 2:
            myurl = url_normalize(
                url_base + "ehr/" + ehrid + "/versioned_ehr_status/revision_history"
            )
        if option == 4:  # data=versionedid
            myurl = url_normalize(
                url_base + "ehr/" + ehrid + "/versioned_ehr_status/version/" + data
            )
        elif option == 3:  # data=version_at_time
            myurl = url_normalize(
                url_base + "ehr/" + ehrid + "/versioned_ehr_status/version"
            )
            params = {"version_at_time": data}
        elif option == 5:
            myurl = url_normalize(
                url_base + "ehr/" + ehrid + "/versioned_ehr_status/version"
            )
        logger.debug("myurl: %s", myurl)
        logger.debug("params: %s", params)
        logger.debug("headers: %s", headers)
        logger.debug("option: %s", option)
        logger.debug("data: %s", data)
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, params=params, timeout=get_http_timeout(request)
        )
        # logger.debug(f"response.text={response.text}")
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehrstatus"] = parse_json_response(response)
        return myresp


async def post_directory_ehrbase(
    request: Request, auth: str, url_base: str, ehrid: str, folder: str
):
    logger = get_logger(request)
    logger.debug("inside post_directory_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/JSON",
            "Accept": "application/json",
            "Prefer": "return=representation",
        }
        myurl = url_normalize(url_base + "ehr/" + ehrid + "/directory")
        response = await fetch_post_data(
            client=client, url=myurl, headers=headers, data=folder, timeout=get_http_timeout(request)
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["json"] = parse_json_response(response)
        return myresp


async def put_directory_ehrbase(
    request: Request, auth: str, url_base: str, ehrid: str, folder: str, versionid: str
):
    logger = get_logger(request)
    logger.debug("inside put_directory_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/JSON",
            "Accept": "application/json",
            "Prefer": "return=representation",
            "If-Match": versionid,
        }
        params = {}
        logger.debug(f"versionid: {versionid}")
        logger.debug(f"folder: {folder}")
        logger.debug(f"ehrid: {ehrid}")

        myurl = url_normalize(url_base + "ehr/" + ehrid + "/directory")
        response = await fetch_put_data(
            client=client,
            url=myurl,
            headers=headers,
            data=folder,
            params=params,
            timeout=get_http_timeout(request),
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["json"] = parse_json_response(response)
        return myresp


async def get_directory_ehrbase(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    data: str,
    path: str,
    option: int,
    format: str,
):
    logger = get_logger(request)
    logger.debug("inside get_directory_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base + "ehr/" + ehrid + "/directory")
        params = {}
        if path:
            params["path"] = path
        headers = {
            "Authorization": auth,
            "Prefer": "return=representation",
        }
        if format == "xml":
            headers["accept"] = "application/xml"
            headers["Content-Type"] = "application/xml"
        elif format == "json":
            headers["accept"] = "application/json"
            headers["Content-Type"] = "application/json"
        else:
            raise HTTPException(status_code=400, detail=f"Invalid enum value: {format}")

        if option == 3:  # data=versionedid
            myurl = url_normalize(url_base + "ehr/" + ehrid + "/directory/" + data)
        elif option == 2:  # data=version_at_time
            params["version_at_time"] = data
        logger.debug("myurl: %s", myurl)
        logger.debug("params: %s", params)
        logger.debug("headers: %s", headers)
        logger.debug("option: %s", option)
        logger.debug("data: %s", data)
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, params=params, timeout=get_http_timeout(request)
        )
        # logger.debug(f"response.text={response.text}")
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            if format == "xml":
                # bytes input: lxml rejects str bodies that carry an
                # encoding declaration ("Unicode strings with encoding
                # declaration are not supported")
                root = etree.fromstring(response.content)
                myresp["xml"] = etree.tostring(
                    root, encoding="unicode", method="xml", pretty_print=True
                )
            elif format == "json":
                myresp["json"] = parse_json_response(response)
        return myresp


async def delete_directory_ehrbase(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    versionid: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_directory_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base + "ehr/" + ehrid + "/directory")
        params = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/JSON",
            "Accept": "application/json",
            "Prefer": "return=representation",
            "If-Match": versionid,
        }
        response = await fetch_delete_data(
            client=client, url=myurl, headers=headers, params=params, timeout=get_http_timeout(request)
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["json"] = {
                "status": myresp["status"],
                "ehrid": ehrid,
                "directoryVersionedId": versionid,
            }
        return myresp


# ---------------------------------------------------------------------------
# ehr_status item tags: same experimental Item Tag API as the compositions,
# under ``ehr/{ehr_id}/ehr_status/{vuid}/item_tag``. EHRbase has no EHR-level
# tag endpoint: its tags target a COMPOSITION or an EHR_STATUS.
# ---------------------------------------------------------------------------
def _ehrstatus_item_tag_url(url_base_tags: str, ehrid: str, statusid: str) -> str:
    return url_normalize(
        url_base_tags + "ehr/" + ehrid + "/ehr_status/" + statusid + "/item_tag"
    )


async def get_ehrstatus_tags_ehrbase(
    request: Request, auth: str, url_base_tags: str, ehrid: str, statusid: str
):
    logger = get_logger(request)
    logger.debug("inside get_ehrstatus_tags_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=_ehrstatus_item_tag_url(url_base_tags, ehrid, statusid),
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


async def put_ehrstatus_tags_ehrbase(
    request: Request,
    auth: str,
    url_base_tags: str,
    ehrid: str,
    statusid: str,
    tags: str,
):
    logger = get_logger(request)
    logger.debug("inside put_ehrstatus_tags_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_put_data(
            client=client,
            url=_ehrstatus_item_tag_url(url_base_tags, ehrid, statusid),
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


async def delete_ehrstatus_tag_ehrbase(
    request: Request,
    auth: str,
    url_base_tags: str,
    ehrid: str,
    statusid: str,
    tagkey: str,
):
    """Delete every item tag carrying ``tagkey`` from the ehr_status.

    Same two-step as the composition tags: the EHRbase DELETE takes tag ids
    in the body, so the ids are looked up with a GET first.
    """
    logger = get_logger(request)
    logger.debug("inside delete_ehrstatus_tag_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = _ehrstatus_item_tag_url(url_base_tags, ehrid, statusid)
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
                detail=f"No tag with key '{tagkey}' on ehr_status {statusid}",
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
                "action": f"Deleted tag {tagkey} from ehr_status {statusid}",
            }
        return myresp
