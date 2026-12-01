from fastapi import HTTPException, Request
from url_normalize import url_normalize
from app.utils import get_logger
from app.backend_ferroehr import (
    get_http_timeout,
    parse_json_response,
    etag_id,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
    fetch_put_data,
    fetch_delete_data,
)
from lxml import etree


async def get_ehr_by_ehrid_ferroehr(
    request: Request, auth: str, url_base: str, ehrid: str
):
    logger = get_logger(request)
    logger.debug("inside get_ehr_by_ehrid_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base + "ehr/" + ehrid)
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Prefer": "return=representation",
        }
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehr"] = parse_json_response(response)
        return myresp


async def get_ehr_by_sid_sns_ferroehr(
    request: Request, auth: str, url_base: str, subjectid: str, subjectnamespace: str
):
    logger = get_logger(request)
    logger.debug("inside get_ehr_by_sid_sns_ferroehr")
    async with shared_http_client(request) as client:
        myurl = url_normalize(url_base + "ehr")
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        # FerroEHR requires both parameters, like the app already sends
        params = {"subject_id": subjectid, "subject_namespace": subjectnamespace}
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
            myresp["ehr"] = parse_json_response(response)
            myresp["ehrid"] = myresp["ehr"]["ehr_id"]["value"]
        return myresp


async def post_ehr_by_ehrid_ferroehr(
    request: Request, auth: str, url_base: str, ehrid: str
):
    logger = get_logger(request)
    logger.debug("inside post_ehr_by_ehrid_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Prefer": "return=representation",
        }
        if ehrid:
            # create with a chosen id: PUT /ehr/{ehr_id}
            myurl = url_normalize(url_base + "ehr/" + ehrid)
            response = await fetch_put_data(
                client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
            )
        else:
            myurl = url_normalize(url_base + "ehr")
            response = await fetch_post_data(
                client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
            )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            # FerroEHR returns the new EHR id in ETag (Location on create)
            myresp["ehrid"] = etag_id(response)
            myresp["ehr"] = {"status": myresp["status"], "ehrid": myresp["ehrid"]}
        return myresp


async def post_ehr_by_sid_sns_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    subjectid: str,
    subjectnamespace: str,
):
    logger = get_logger(request)
    logger.debug("inside post_ehr_by_sid_sns_ferroehr")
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
    "archetype_details" : {
        "_type" : "ARCHETYPED",
        "archetype_id" : {
            "value" : "openEHR-EHR-EHR_STATUS.generic.v1"
        },
        "rm_version" : "1.1.0"
    },
    "is_modifiable" : true,
    "is_queryable" : true
    }
    """
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Prefer": "return=representation",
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
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehrid"] = etag_id(response)
            myresp["ehr"] = {"status": myresp["status"], "ehrid": myresp["ehrid"]}
        return myresp


async def post_ehr_by_ehrstatus_ferroehr(
    request: Request, auth: str, url_base: str, ehrstatus: str
):
    logger = get_logger(request)
    logger.debug("inside post_ehr_by_ehrstatus_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Prefer": "return=representation",
        }
        myurl = url_normalize(url_base + "ehr")
        response = await fetch_post_data(
            client=client, url=myurl, headers=headers, data=ehrstatus, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehrid"] = etag_id(response)
            myresp["ehr"] = {"status": myresp["status"], "ehrid": myresp["ehrid"]}
        return myresp


async def put_ehrstatus_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    ehrstatus: str,
    ehrid: str,
    ehrstatusversion: str,
):
    logger = get_logger(request)
    logger.debug("inside put_ehrstatus_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Prefer": "return=representation",
            # FerroEHR requires the current version id for optimistic locking
            "If-Match": ehrstatusversion,
        }
        myurl = url_normalize(url_base + "ehr/" + ehrid + "/ehr_status")
        response = await fetch_put_data(
            client=client,
            url=myurl,
            headers=headers,
            data=ehrstatus,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehr"] = {
                "status": myresp["status"],
                "ehrid": ehrid,
                "ehrstatusVersionedId": ehrstatusversion,
            }
        return myresp


async def get_ehrstatus_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    data: str,
    option: int,
):
    logger = get_logger(request)
    logger.debug("inside get_ehrstatus_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base + "ehr/" + ehrid + "/ehr_status")
        params = {}
        headers = {"Authorization": auth, "Content-Type": "application/json"}
        if option == 3:  # data=versionedid
            myurl = url_normalize(url_base + "ehr/" + ehrid + "/ehr_status/" + data)
        elif option == 2:  # data=version_at_time
            params = {"version_at_time": data}
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, params=params, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehrstatus"] = parse_json_response(response)
        return myresp


async def get_ehrstatus_versioned_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    data: str,
    option: int,
):
    logger = get_logger(request)
    logger.debug("inside get_ehrstatus_versioned_ferroehr")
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
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, params=params, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehrstatus"] = parse_json_response(response)
        return myresp


async def post_directory_ferroehr(
    request: Request, auth: str, url_base: str, ehrid: str, folder: str
):
    logger = get_logger(request)
    logger.debug("inside post_directory_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Prefer": "return=representation",
        }
        myurl = url_normalize(url_base + "ehr/" + ehrid + "/directory")
        response = await fetch_post_data(
            client=client, url=myurl, headers=headers, data=folder, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["json"] = parse_json_response(response)
        return myresp


async def put_directory_ferroehr(
    request: Request, auth: str, url_base: str, ehrid: str, folder: str, versionid: str
):
    logger = get_logger(request)
    logger.debug("inside put_directory_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Prefer": "return=representation",
            # required by FerroEHR on directory updates
            "If-Match": versionid,
        }
        myurl = url_normalize(url_base + "ehr/" + ehrid + "/directory")
        response = await fetch_put_data(
            client=client,
            url=myurl,
            headers=headers,
            data=folder,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["json"] = parse_json_response(response)
        return myresp


async def get_directory_ferroehr(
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
    logger.debug("inside get_directory_ferroehr")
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
        # FerroEHR has no ?format= parameter: the format travels in Accept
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
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, params=params, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            if response.status_code == 204 or not response.content:
                # a logically deleted directory answers 204 No Content:
                # there is no body to parse
                myresp["json"] = None
                myresp["xml"] = None
            elif format == "xml":
                root = etree.fromstring(response.content)
                myresp["xml"] = etree.tostring(
                    root, encoding="unicode", method="xml", pretty_print=True
                )
            elif format == "json":
                myresp["json"] = parse_json_response(response)
        return myresp


async def delete_directory_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    versionid: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_directory_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base + "ehr/" + ehrid + "/directory")
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Prefer": "return=representation",
            # logical delete: FerroEHR requires the current version id
            "If-Match": versionid,
        }
        response = await fetch_delete_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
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
# EHR-level tags and ehr_status item tags: FerroEHR exposes both directly
# under rest/openehr/v1/ehr; EHRbase has no equivalent surface.
# ---------------------------------------------------------------------------
async def get_ehr_tags_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    tag_key: str,
    tag_value: str,
    tag_target_path: str,
):
    """Query the item tags attached across an EHR, with optional filters."""
    logger = get_logger(request)
    logger.debug("inside get_ehr_tags_ferroehr")
    params = {}
    if tag_key:
        params["tag_key"] = tag_key
    if tag_value:
        params["tag_value"] = tag_value
    if tag_target_path:
        params["tag_target_path"] = tag_target_path
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(url_base + "ehr/" + ehrid + "/tags"),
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
            myresp["tags"] = parse_json_response(response)
        return myresp


def _ehrstatus_tags_url(url_base: str, ehrid: str, statusid: str) -> str:
    return url_normalize(url_base + "ehr/" + ehrid + "/ehr_status/" + statusid + "/tags")


async def get_ehrstatus_tags_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    statusid: str,
):
    logger = get_logger(request)
    logger.debug("inside get_ehrstatus_tags_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=_ehrstatus_tags_url(url_base, ehrid, statusid),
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


async def put_ehrstatus_tags_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    statusid: str,
    tags: str,
):
    logger = get_logger(request)
    logger.debug("inside put_ehrstatus_tags_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_put_data(
            client=client,
            url=_ehrstatus_tags_url(url_base, ehrid, statusid),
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


async def delete_ehrstatus_tag_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    ehrid: str,
    statusid: str,
    tagkey: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_ehrstatus_tag_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_delete_data(
            client=client,
            url=url_normalize(
                url_base + "ehr/" + ehrid + "/ehr_status/" + statusid + "/tags/" + tagkey
            ),
            headers={"Authorization": auth},
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["tags"] = {
                "status": myresp["status"],
                "action": f"Deleted tag {tagkey} from ehr_status {statusid}",
            }
        return myresp
