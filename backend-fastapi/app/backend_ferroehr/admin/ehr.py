from fastapi import HTTPException, Request
from url_normalize import url_normalize
from app.utils import get_logger
from app.backend_ferroehr import (
    get_http_timeout,
    shared_http_client,
    fetch_delete_data,
    fetch_put_data,
    parse_json_response,
)


async def update_ehr_admin_ferroehr(
    request: Request,
    auth: str,
    url_base_admin: str,
    ehrid: str,
):
    logger = get_logger(request)
    logger.debug("inside update_ehr_admin_ferroehr")
    async with shared_http_client(request) as client:
        # Same admin sub-path as EHRbase: {base}/admin/ehr/{id}; whatever the
        # server answers (updated count or its own error) is surfaced as-is
        myurl = url_normalize(url_base_admin + "ehr/" + ehrid)
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await fetch_put_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehr"] = parse_json_response(response)
        return myresp


async def delete_ehr_admin_ferroehr(
    request: Request,
    auth: str,
    url_base_admin: str,
    ehrid: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_ehr_admin_ferroehr")
    async with shared_http_client(request) as client:
        # FerroEHR keeps EHR deletion inside the openEHR API: {base}/admin/ehr/{id}
        myurl = url_normalize(url_base_admin + "ehr/" + ehrid)
        myresp = {}
        headers = {"Authorization": auth, "Content-Type": "application/json"}
        response = await fetch_delete_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehr"] = {"ehr": f"EHR {ehrid} deleted successfully."}
        return myresp


async def delete_directory_admin_ferroehr(
    request: Request,
    auth: str,
    url_base_admin: str,
    ehrid: str,
    dirid: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_directory_admin_ferroehr")
    # FerroEHR has no admin directory delete: the directory is removed with
    # a logical DELETE carrying If-Match (the regular directory route)
    raise HTTPException(
        status_code=400,
        detail=(
            "Admin directory delete is not supported on FerroEHR: "
            "use the directory delete with the current version id"
        ),
    )


async def delete_party_admin_ferroehr(
    request: Request,
    auth: str,
    url_base_management: str,
    partyid: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_party_admin_ferroehr")
    async with shared_http_client(request) as client:
        # The ADMIN tag of the FerroEHR extensions API: hard-delete a party
        myurl = url_normalize(url_base_management + "party/" + partyid)
        myresp = {}
        headers = {"Authorization": auth, "Content-Type": "application/json"}
        response = await fetch_delete_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["party"] = {"party": f"Party {partyid} deleted successfully."}
        return myresp
