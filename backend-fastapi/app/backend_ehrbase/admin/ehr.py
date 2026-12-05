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
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
    fetch_put_data,
    fetch_delete_data,
    parse_json_response,
)
from lxml import etree


async def update_ehr_admin_ehrbase(
    request: Request,
    auth: str,
    url_base_admin: str,
    ehrid: str,
):
    logger = get_logger(request)
    logger.debug("inside update_ehr_admin_ehrbase")
    async with shared_http_client(request) as client:
        myurl = url_normalize(url_base_admin + "ehr/" + ehrid)
        myresp = {}
        # EHRbase requires a JSON or XML content type but ignores the body:
        # the endpoint checks the EHR exists and answers {"updated": n}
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


async def delete_ehr_admin_ehrbase(
    request: Request,
    auth: str,
    url_base_admin: str,
    ehrid: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_ehr_admin_ehrbase")
    async with shared_http_client(request) as client:
        myurl = url_normalize(url_base_admin + "ehr/" + ehrid)
        myresp = {}
        headers = {"Authorization": auth, "Content-Type": "application/json"}
        response = await fetch_delete_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehr"] = {"ehr": f"EHR {ehrid} deleted successfully."}
        return myresp


async def delete_directory_admin_ehrbase(
    request: Request,
    auth: str,
    url_base_admin: str,
    ehrid: str,
    dirid: str,
):
    logger = get_logger(request)
    logger.debug("inside delete_directory_admin_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base_admin + "ehr/" + ehrid + "/directory/" + dirid)
        params = {}
        headers = {
            "Authorization": auth,
            "Content-Type": "application/JSON",
        }
        response = await fetch_delete_data(
            client=client, url=myurl, headers=headers, params=params, timeout=get_http_timeout(request)
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["ehr"] = {
                "ehr": f"Directory folder {dirid} for EHR {ehrid} deleted successfully."
            }
        return myresp
