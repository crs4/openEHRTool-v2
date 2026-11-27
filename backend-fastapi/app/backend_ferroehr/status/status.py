from fastapi import Request
from url_normalize import url_normalize
from app.backend_ferroehr import (
    get_http_timeout,
    shared_http_client,
    fetch_get_data,
)
from app.utils import get_logger


async def get_status(request: Request, auth: str, url_status: str):
    """Unauthenticated-style status probe.

    FerroEHR serves ``/rest/status`` without credentials, but sending the
    Basic auth header is harmless and keeps the probe identical to the
    EHRbase one.
    """
    logger = get_logger(request)
    logger.debug("inside get_status ferroehr")
    async with shared_http_client(request) as client:
        myurl = url_normalize(url_status)
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await fetch_get_data(
            client, myurl, headers, timeout=get_http_timeout(request)
        )
        return response


async def get_capabilities(request: Request, auth: str, url_base: str):
    """Authenticated capability manifest via ``OPTIONS {base}``.

    FerroEHR answers with ``{"solution": "FerroEHR", "solution_version":
    "…", "endpoints": […]}``; an unauthenticated or wrong-credential
    request is rejected with 401, which makes this the credential check
    of the FerroEHR login flow.
    """
    logger = get_logger(request)
    logger.debug("inside get_capabilities ferroehr")
    async with shared_http_client(request) as client:
        myurl = url_normalize(url_base)
        headers = {
            "Authorization": auth,
            "Accept": "application/json",
        }
        response = await client.options(
            myurl, headers=headers, timeout=get_http_timeout(request)
        )
        return response
