import json
from fastapi import Request
from url_normalize import url_normalize
from app.backend_ferroehr import (
    parse_json_response,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
)
from app.utils import get_logger
from app.backend_ehrbase.dashboard.dashboard import (
    _DETAIL_AQL,
    _composition_distribution,
    _compositions_per_month,
    _compositions_per_name,
    _compositions_per_template,
    _top_ehrs,
    _try_fetch,
)


async def get_dashboard_data_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    url_base_status: str,
    url_base_management: str,
    url_base_ext: str = "",
) -> dict:
    logger = get_logger(request)
    logger.debug("inside get_dashboard_data_ferroehr")
    async with shared_http_client(request) as client:
        metrics = {}
        # get metrics: ehrsInUse, ehrsCount, compositionsCount, templatesInUse,
        # templatesCount, aqlsCount
        myurl = url_normalize(url_base + "definition/query")
        # aqlsCount
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await _try_fetch(
            fetch_get_data(client=client, url=myurl, headers=headers)
        )
        if response is not None and 199 < response.status_code < 210:
            payload = parse_json_response(response)
            if isinstance(payload, dict) and "versions" in payload:
                aqls = payload["versions"]
            else:
                aqls = payload
            metrics["aqlsCount"] = len(aqls)
        else:
            metrics["aqlsCount"] = "Unavailable"
        # ehrsCount
        myurl = url_normalize(url_base + "query/aql")
        data = {}
        aqltext = "SELECT e/ehr_id/value FROM EHR e"
        data["q"] = aqltext
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await _try_fetch(
            fetch_post_data(
                client=client, url=myurl, headers=headers, data=json.dumps(data)
            )
        )
        if response is not None and 199 < response.status_code < 210:
            ehrs = parse_json_response(response)["rows"]
            metrics["ehrsCount"] = len(ehrs)
        else:
            metrics["ehrsCount"] = "Unavailable"
        # ehrsInUse, compositionsCount, templatesInUse
        myurl = url_normalize(url_base + "query/aql")
        data = {}
        aqltext = "SELECT e/ehr_id/value,c/uid/value,c/archetype_details/template_id/value FROM EHR e CONTAINS COMPOSITION c"
        data["q"] = aqltext
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await _try_fetch(
            fetch_post_data(
                client=client, url=myurl, headers=headers, data=json.dumps(data)
            )
        )
        compositions = []
        if response is not None and 199 < response.status_code < 210:
            compositions = parse_json_response(response)["rows"]
            metrics["compositionsCount"] = len(compositions)
            # compute ehrsInUse,templatesInUse
            ehrs_in_use = set(r[0] for r in compositions)
            metrics["ehrsInUse"] = len(ehrs_in_use)
            templates_in_use = set(r[2] for r in compositions)
            metrics["templatesInUse"] = len(templates_in_use)
        else:
            metrics["compositionsCount"] = "Unavailable"
            metrics["ehrsInUse"] = "Unavailable"
            metrics["templatesInUse"] = "Unavailable"
        # templatesCount
        myurl = url_normalize(url_base + "definition/template/adl1.4")
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await _try_fetch(
            fetch_get_data(client=client, url=myurl, headers=headers)
        )
        if response is not None and 199 < response.status_code < 210:
            templates = parse_json_response(response)
            metrics["templatesCount"] = len(templates)
        else:
            metrics["templatesCount"] = "Unavailable"
        # archetypesCount: archetype storage is a FerroEHR extension surface,
        # the same list the Archetype page and the right sidebar read
        myurl = url_normalize(url_base_ext + "definition/archetype/adl1.4")
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await _try_fetch(
            fetch_get_data(client=client, url=myurl, headers=headers)
        )
        if response is not None and 199 < response.status_code < 210:
            archetypes = parse_json_response(response)
            metrics["archetypesCount"] = len(archetypes)
        else:
            metrics["archetypesCount"] = "Unavailable"
        # an EHR without compositions is a real record, the dashboard shows it
        if isinstance(metrics["ehrsCount"], int) and isinstance(
            metrics["ehrsInUse"], int
        ):
            metrics["emptyEhrs"] = metrics["ehrsCount"] - metrics["ehrsInUse"]
        else:
            metrics["emptyEhrs"] = "Unavailable"
        # get barData==#ehrs (Y) for a given #compositions (X)
        barData = _composition_distribution(compositions)
        # get pieData==compositions per template
        pieData = _compositions_per_template(compositions)
        # topEhrs==the EHR carrying the most compositions
        topEhrs = _top_ehrs(compositions)
        # timeData and nameData need the composition start time and name, so
        # they travel in their own AQL: when the server refuses those paths
        # only these two charts go empty, the rest of the dashboard survives
        myurl = url_normalize(url_base + "query/aql")
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await _try_fetch(
            fetch_post_data(
                client=client,
                url=myurl,
                headers=headers,
                data=json.dumps({"q": _DETAIL_AQL}),
            )
        )
        details = []
        if response is not None and 199 < response.status_code < 210:
            details = parse_json_response(response)["rows"]
        timeData = _compositions_per_month(details)
        nameData = _compositions_per_name(details)
        # get info: FerroEHR serves /rest/status with server_version and
        # deployment details
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await _try_fetch(
            fetch_get_data(client=client, url=url_base_status, headers=headers)
        )
        info = {"status": "Unavailable"}
        if response is not None and 199 < response.status_code < 210:
            try:
                info = parse_json_response(response)
            except Exception:
                info = {"status": "Unavailable"}
        return {
            "metrics": metrics,
            "barData": barData,
            "pieData": pieData,
            "timeData": timeData,
            "nameData": nameData,
            "topEhrs": topEhrs,
            "info": info,
        }
