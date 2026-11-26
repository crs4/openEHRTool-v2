from fastapi import FastAPI, HTTPException, Depends, Request
from url_normalize import url_normalize
import json
import httpx
from app.backend_ehrbase import (
    get_http_timeout,
    parse_json_response,
    shared_http_client,
    fetch_get_data,
)
from lxml import etree
from app.utils import get_logger


async def get_status_admin_ehrbase(request: Request, auth: str, url_base_admin: str):
    logger = get_logger(request)
    logger.debug("inside get_status_admin_ehrbase")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base_admin + "status")
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
        }
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
        response.raise_for_status()
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["message"] = parse_json_response(response)
        return myresp
