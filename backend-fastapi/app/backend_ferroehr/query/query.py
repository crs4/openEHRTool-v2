from fastapi import HTTPException, Request
from url_normalize import url_normalize
import json
from app.utils import get_logger
from app.backend_ferroehr import (
    get_http_timeout,
    parse_json_response,
    header_after,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
    fetch_put_data,
)


def _parse_queryparams(queryparams: str) -> dict:
    """Turn the app's "name=value,other=2" string into a dict.

    Values that look like integers are sent as numbers, mirroring the
    EHRbase routine so AQL comparisons behave the same on both platforms.
    """
    myqp = {}
    for qp in queryparams.split(","):
        parts = qp.split("=", 1)
        key = parts[0].strip()
        if len(parts) < 2:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid query parameter {qp!r}: expected name=value",
            )
        value = parts[1].strip()
        try:
            val = int(value)
        except ValueError:
            val = value
        myqp[key] = val
    return myqp


async def get_queries_ferroehr(request: Request, auth: str, url_base: str):
    logger = get_logger(request)
    logger.debug("inside get_queries_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        # GET /definition/query (no name) lists every stored query: a
        # FerroEHR convenience matching what the EHRbase routine expects
        myurl = url_normalize(url_base + "definition/query")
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
            queriesinfo = parse_json_response(response)
            # accept both the bare JSON array and the {"versions": [...]} wrapper
            if isinstance(queriesinfo, dict):
                queriesinfo = queriesinfo.get("versions", [])
            ntv = {}
            queries = set()
            for q in queriesinfo:
                logger.debug(f"q={q}")
                queries.add(q["name"])
                if q["name"] in ntv:
                    ntv[q["name"]].append(q["version"])
                else:
                    ntv[q["name"]] = [q["version"]]

            queries = list(queries)
            myresp["query"] = {
                "queriesinfo": queriesinfo,
                "queries": queries,
                "nametoversions": ntv,
            }
        return myresp


async def get_query_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    queryname: str,
    version: str,
):
    logger = get_logger(request)
    logger.debug("inside get_query_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        if version:
            myurl = url_normalize(
                url_base + "definition/query/" + queryname + "/" + version
            )
        else:
            myurl = url_normalize(url_base + "definition/query/" + queryname)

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
            myresp["query"] = parse_json_response(response)
        return myresp


async def put_query_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    q: str,
    queryname: str,
    version: str,
    qtype: str,
):
    logger = get_logger(request)
    logger.debug("inside put_query_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        # FerroEHR names the formalism parameter query_type (not type)
        params = {"query_type": qtype}
        if version:
            myurl = url_normalize(
                url_base + "definition/query/" + queryname + "/" + version
            )
        else:
            myurl = url_normalize(url_base + "definition/query/" + queryname)

        headers = {
            "Authorization": auth,
            "Content-Type": "text/plain",
        }
        response = await fetch_put_data(
            client=client,
            url=myurl,
            headers=headers,
            timeout=get_http_timeout(request),
            params=params,
            data=q,
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            if not version:
                # without a version segment FerroEHR stores 1.0.0; the
                # Location header is authoritative when present
                try:
                    version = header_after(response, "Location", "::").split("/")[1]
                except HTTPException:
                    version = "1.0.0"
            saved = response.headers.get("date", "")
            myresp["query"] = {
                "name": queryname,
                "version": version,
                "saved": saved,
                "qtype": qtype,
                "status": "success",
            }
        return myresp


async def runstored_query_get_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    queryname: str,
    version: str,
    fetch: int,
    offset: int,
    queryparams: str,
):
    logger = get_logger(request)
    logger.debug("inside runstored_query_get_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        params = {}
        myurl = url_normalize(url_base + "query/" + queryname + "/" + version)
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if fetch:
            params["fetch"] = fetch
        if offset:
            params["offset"] = offset
        if queryparams:
            # FerroEHR binds each named AQL parameter as its own
            # query-string key (no packed query_parameters value)
            for key, value in _parse_queryparams(queryparams).items():
                params[key] = value
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request), params=params
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["query"] = parse_json_response(response)
        return myresp


async def runstored_query_post_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    queryname: str,
    version: str,
    fetch: int,
    offset: int,
    queryparams: str,
):
    logger = get_logger(request)
    logger.debug("inside runstored_query_post_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        data = {}
        myurl = url_normalize(url_base + "query/" + queryname + "/" + version)
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if fetch is not None:
            data["fetch"] = fetch
        if offset is not None:
            data["offset"] = offset
        if queryparams:
            data["query_parameters"] = _parse_queryparams(queryparams)
        response = await fetch_post_data(
            client=client,
            url=myurl,
            headers=headers,
            timeout=get_http_timeout(request),
            data=json.dumps(data),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["query"] = parse_json_response(response)
        return myresp


async def run_query_get_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    q: str,
    fetch: int,
    offset: int,
    queryparams: str,
):
    logger = get_logger(request)
    logger.debug("inside run_query_get_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        params = {}
        myurl = url_normalize(url_base + "query/aql")
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        params["q"] = q
        if fetch is not None:
            params["fetch"] = fetch
        if offset is not None:
            params["offset"] = offset
        if queryparams:
            # each bound variable travels as its own query-string key
            # (the form FerroEHR documents; the $ prefix is optional)
            for key, value in _parse_queryparams(queryparams).items():
                params[key] = value
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers, timeout=get_http_timeout(request), params=params
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["query"] = parse_json_response(response)
        return myresp


async def run_query_post_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    q: str,
    fetch: int,
    offset: int,
    queryparams: str,
):
    logger = get_logger(request)
    logger.debug("inside run_query_post_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        data = {}
        myurl = url_normalize(url_base + "query/aql")
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        data["q"] = q
        if fetch is not None:
            data["fetch"] = fetch
        if offset is not None:
            data["offset"] = offset
        if queryparams:
            data["query_parameters"] = _parse_queryparams(queryparams)
        response = await fetch_post_data(
            client=client,
            url=myurl,
            headers=headers,
            timeout=get_http_timeout(request),
            data=json.dumps(data),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["query"] = parse_json_response(response)
        return myresp


async def post_cohort_ferroehr(
    request: Request, auth: str, url_base_ext: str, cohort: str
):
    """Cohort AQL (FerroEHR-only), served under the extensions root.

    The body is the cohort request JSON: the ad-hoc AQL fields plus the
    ``cohort`` predicates or the ``subjects`` that scope it. The route lives on
    ``rest/extensions/v1/query/cohort``, not on the openEHR base — under
    ``rest/openehr/v1`` the same path reads as a stored query called "cohort"
    and answers 404 before the real surface is ever reached.
    """
    logger = get_logger(request)
    logger.debug("inside post_cohort_ferroehr")
    async with shared_http_client(request) as client:
        myresp = {}
        response = await fetch_post_data(
            client=client,
            url=url_normalize(url_base_ext + "query/cohort"),
            headers={
                "Authorization": auth,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            data=cohort,
            timeout=get_http_timeout(request),
        )
        myresp["status_code"] = response.status_code
        if 200 <= response.status_code < 210:
            myresp["status"] = "success"
            myresp["query"] = parse_json_response(response)
        return myresp
