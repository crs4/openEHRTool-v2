from fastapi import FastAPI, HTTPException, Depends, Request
from url_normalize import url_normalize
import json
import httpx
from app.dependencies.redis_dependency import get_redis_client
from app.backend_redis.myredis import get_redis_status
import redis
from app.utils import get_logger, compareEhrbaseVersions
from app.backend_ehrbase import (
    get_http_timeout,
    parse_json_response,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
    fetch_put_data,
    fetch_delete_data,
    http_error_detail,
    unreachable_server_detail,
)
from lxml import etree


async def get_templates_ehrbase(request: Request, auth: str, url_base: str):
    logger = get_logger(request)
    logger.debug("inside get_templates_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        params = {"format": "json"}
        myurl = url_normalize(url_base + "definition/template/adl1.4")
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
        }
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request), params=params
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["template"] = parse_json_response(response)
        return myresp


async def get_template_ehrbase(
    request: Request,
    auth: str,
    url_base: str,
    url_base_ecis: str,
    template_id: str,
    format: str,
    ehrbase_version: str,
):
    logger = get_logger(request)
    logger.debug("inside get_template_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        params = {"format": "JSON"}
        if format == "opt":
            myurl = url_normalize(
                url_base + "definition/template/adl1.4/" + template_id
            )
            headers = {"Authorization": auth, "Content-Type": "application/xml"}
            response = await fetch_get_data(
                client=client, url=myurl, headers=headers, timeout=get_http_timeout(request), params=params
            )
            response.raise_for_status()
            myresp["status_code"] = response.status_code
            if 200 <= response.status_code < 210:
                myresp["status"] = "success"
                root = etree.fromstring(response.content)
                responsexml = etree.tostring(
                    root, encoding="unicode", method="xml", pretty_print=True
                )
                responsexml = responsexml.replace("#", "%23")
                myresp["template"] = responsexml
            return myresp
        else:  # format webtemplate
            if compareEhrbaseVersions(ehrbase_version, "2.5.0") > 0:
                myurl = url_normalize(
                    url_base + "definition/template/adl1.4/" + template_id
                )
                headers = {
                    "Authorization": auth,
                    "Content-Type": "application/JSON",
                    "Accept": "application/openehr.wt+json",
                }
                response = await fetch_get_data(
                    client=client,
                    url=myurl,
                    headers=headers,
                    timeout=get_http_timeout(request),
                    params=params,
                )
                response.raise_for_status()
            else:  # EHRBase version<2.5.0
                myurl = url_normalize(url_base_ecis + "template/" + template_id)
                headers = {
                    "Authorization": auth,
                    "Content-Type": "application/openehr.wt+json",
                }
                response = await fetch_get_data(
                    client=client,
                    url=myurl,
                    headers=headers,
                    timeout=get_http_timeout(request),
                    params=params,
                )
                response.raise_for_status()
            myresp["status_code"] = response.status_code
            if 200 <= response.status_code < 210:
                myresp["status"] = "success"
                myresp["template"] = parse_json_response(response)
            return myresp


async def post_template_ehrbase(
    request: Request, auth: str, url_base: str, template: str
):
    logger = get_logger(request)
    logger.debug("inside post_template_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/XML",
        }
        params = {"format": "xml"}
        myurl = url_normalize(url_base + "definition/template/adl1.4/")
        response = await fetch_post_data(
            client=client,
            url=myurl,
            headers=headers,
            params=params,
            data=template,
            timeout=get_http_timeout(request),
        )

        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"

        return myresp


# ---------------------------------------------------------------------------
# ADL 2 templates: EHRbase declares the adl2 endpoints but its controller is
# a stub answering 501 Not Implemented (verified on 2.38.0 and on develop,
# where the code says "WIP state only implements endpoints from outer server
# side"). The methods exist so the same UI works on both servers; the 501 is
# turned into a 400 the route ladder propagates, so the popup shows the
# server's real answer instead of a generic "Server error".
# ---------------------------------------------------------------------------
ADL2_NOT_IMPLEMENTED_DETAIL = (
    "EHRbase does not implement the ADL2.0 template API: the server answers "
    "501 Not Implemented"
)


async def _adl2_request(
    request: Request, client, method: str, url: str, headers: dict, data: str
):
    """One ADL 2 template call, keeping the server's 501 visible.

    The shared fetch helpers flatten every 5xx into a generic 500, which
    would hide the one answer that actually explains this surface.
    """
    try:
        response = await client.request(
            method, url, headers=headers, data=data, timeout=get_http_timeout(request)
        )
        response.raise_for_status()
        return response
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 501:
            raise HTTPException(
                status_code=400, detail=ADL2_NOT_IMPLEMENTED_DETAIL
            ) from e
        if 400 <= e.response.status_code < 500:
            raise HTTPException(
                status_code=e.response.status_code,
                detail=f"HTTP Error: {http_error_detail(e.response)}",
            ) from e
        raise HTTPException(
            status_code=500, detail=f"Error in ADL2 template call: {e}"
        ) from e
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=400, detail=unreachable_server_detail(url, e)
        ) from e


async def get_templates_adl2_ehrbase(request: Request, auth: str, url_base: str):
    logger = get_logger(request)
    logger.debug("inside get_templates_adl2_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base + "definition/template/adl2")
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await _adl2_request(request, client, "GET", myurl, headers, None)
        myresp["status_code"] = response.status_code
        myresp["status"] = "success"
        myresp["template"] = parse_json_response(response)
        return myresp


async def get_template_adl2_ehrbase(
    request: Request,
    auth: str,
    url_base: str,
    url_base_ecis: str,
    template_id: str,
    format: str,
    ehrbase_version: str,
):
    """Fetch one ADL 2 template: stored source or compiled OPT JSON.

    EHRbase's route carries a version pattern; "latest" is the openEHR
    default. ``Accept: text/plain`` asks for the verbatim ADL 2 source,
    ``application/json`` for the operational template as JSON.
    """
    logger = get_logger(request)
    logger.debug("inside get_template_adl2_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(
            url_base + "definition/template/adl2/" + template_id + "/latest"
        )
        if format == "adl2source":
            headers = {"Authorization": auth, "Accept": "text/plain"}
        elif format == "adl2optjson":
            headers = {"Authorization": auth, "Accept": "application/json"}
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid enum value: {format} (expected adl2source or adl2optjson)",
            )
        response = await _adl2_request(request, client, "GET", myurl, headers, None)
        myresp["status_code"] = response.status_code
        myresp["status"] = "success"
        if format == "adl2source":
            myresp["template"] = response.text
        else:
            myresp["template"] = parse_json_response(response)
        return myresp


async def post_template_adl2_ehrbase(
    request: Request, auth: str, url_base: str, template: str
):
    logger = get_logger(request)
    logger.debug("inside post_template_adl2_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "text/plain",
            "Accept": "application/json",
            "Prefer": "return=representation",
        }
        myurl = url_normalize(url_base + "definition/template/adl2")
        response = await _adl2_request(request, client, "POST", myurl, headers, template)
        myresp["status_code"] = response.status_code
        myresp["status"] = "success"
        return myresp
