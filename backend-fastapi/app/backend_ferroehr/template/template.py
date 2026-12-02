from fastapi import HTTPException, Request
from url_normalize import url_normalize
from app.utils import get_logger
from app.backend_ferroehr import (
    get_http_timeout,
    parse_json_response,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
)
from lxml import etree


async def get_templates_ferroehr(request: Request, auth: str, url_base: str):
    logger = get_logger(request)
    logger.debug("inside get_templates_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base + "definition/template/adl1.4")
        # FerroEHR has no ?format= parameter: JSON is selected with Accept
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["template"] = parse_json_response(response)
        return myresp


async def get_template_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    url_base_ecis: str,
    template_id: str,
    format: str,
    ehrbase_version: str,
):
    """Fetch one template: OPT (xml) or WebTemplate (webtemplate format).

    ``url_base_ecis`` and ``ehrbase_version`` are accepted for signature
    parity with the EHRbase routine: FerroEHR serves both representations
    from the openEHR API itself, chosen through the Accept header.
    """
    logger = get_logger(request)
    logger.debug("inside get_template_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(
            url_base + "definition/template/adl1.4/" + template_id
        )
        if format == "opt":
            headers = {
                "Authorization": auth,
                "Content-Type": "application/xml",
                "Accept": "application/xml",
            }
        else:  # format webtemplate
            headers = {
                "Authorization": auth,
                "Content-Type": "application/json",
                "Accept": "application/openehr.wt+json",
            }
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            if format == "opt":
                root = etree.fromstring(response.content)
                responsexml = etree.tostring(
                    root, encoding="unicode", method="xml", pretty_print=True
                )
                responsexml = responsexml.replace("#", "%23")
                myresp["template"] = responsexml
            else:
                myresp["template"] = parse_json_response(response)
        return myresp


async def post_template_ferroehr(
    request: Request, auth: str, url_base: str, template: str
):
    logger = get_logger(request)
    logger.debug("inside post_template_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        # FerroEHR accepts OPT 1.4 XML only (anything else is a 415)
        headers = {
            "Authorization": auth,
            "Content-Type": "application/xml",
            "Accept": "application/json",
        }
        myurl = url_normalize(url_base + "definition/template/adl1.4")
        response = await fetch_post_data(
            client=client,
            url=myurl,
            headers=headers,
            data=template,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
        return myresp


# ---------------------------------------------------------------------------
# ADL 2 templates: FerroEHR serves the adl1.4 and adl2 generations side by
# side. The generation is chosen by the user (a separate method in the UI),
# never inferred from the artefact.
# ---------------------------------------------------------------------------
async def get_templates_adl2_ferroehr(request: Request, auth: str, url_base: str):
    logger = get_logger(request)
    logger.debug("inside get_templates_adl2_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base + "definition/template/adl2")
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["template"] = parse_json_response(response)
        return myresp


async def get_template_adl2_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    url_base_ecis: str,
    template_id: str,
    format: str,
    ehrbase_version: str,
):
    """Fetch one ADL 2 template: stored source or compiled OPT JSON.

    FerroEHR answers ``Accept: text/plain`` with the verbatim ADL 2 source
    (the default) and ``Accept: application/json`` with the operational
    template as JSON; ``application/xml`` is a 406 on this route.
    """
    logger = get_logger(request)
    logger.debug("inside get_template_adl2_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        myurl = url_normalize(url_base + "definition/template/adl2/" + template_id)
        if format == "adl2source":
            headers = {
                "Authorization": auth,
                "Accept": "text/plain",
            }
        elif format == "adl2optjson":
            headers = {
                "Authorization": auth,
                "Accept": "application/json",
            }
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid enum value: {format} (expected adl2source or adl2optjson)",
            )
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request)
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            if format == "adl2source":
                myresp["template"] = response.text
            else:
                myresp["template"] = parse_json_response(response)
        return myresp


async def post_template_adl2_ferroehr(
    request: Request, auth: str, url_base: str, template: str
):
    logger = get_logger(request)
    logger.debug("inside post_template_adl2_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        # ADL 2 artefacts travel as text/plain source, validated by the
        # full ADL 2 engine (400 on parse or AOM2 validation, 409 duplicate).
        # ``Prefer: return=representation`` makes a 400 carry the ``errors``
        # array with the failing path of the source, instead of just
        # "the content fails validation at 1 path(s)".
        headers = {
            "Authorization": auth,
            "Content-Type": "text/plain",
            "Accept": "application/json",
            "Prefer": "return=representation",
        }
        myurl = url_normalize(url_base + "definition/template/adl2")
        response = await fetch_post_data(
            client=client,
            url=myurl,
            headers=headers,
            data=template,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
        return myresp


async def convert_template_adl2_ferroehr(
    request: Request, auth: str, url_base_ext: str, template_id: str
):
    """Convert a stored ADL 1.4 template to its ADL 2 (AOM2) JSON form.

    FerroEHR-only (since 5.6.0): the route lives under the extensions root,
    ``definition/template/adl1.4/{template_id}/adl2``, and answers with the
    converted ADL 2 roots plus the conversion log.
    """
    logger = get_logger(request)
    logger.debug("inside convert_template_adl2_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_get_data(
            client=client,
            url=url_normalize(
                url_base_ext + "definition/template/adl1.4/" + template_id + "/adl2"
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
            myresp["template"] = parse_json_response(response)
        return myresp
