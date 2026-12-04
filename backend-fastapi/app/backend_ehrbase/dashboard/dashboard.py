import json
import re
from fastapi import HTTPException, Request
from url_normalize import url_normalize
from app.backend_ehrbase import (
    parse_json_response,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
)
from app.utils import get_logger

# one composition per row, in this order, for the second AQL of the dashboard
_DETAIL_AQL = (
    "SELECT e/ehr_id/value, c/context/start_time/value, c/name/value "
    "FROM EHR e CONTAINS COMPOSITION c"
)
# the dashboard keeps the five most loaded EHR in the "top EHR" chart
TOP_EHRS = 5
_MONTH = re.compile(r"^\d{4}-\d{2}")


async def _try_fetch(coro):
    """Run one dashboard sub-request; return None (instead of failing the
    whole dashboard) when the upstream call errors out."""
    try:
        return await coro
    except HTTPException:
        return None


def _percent_map(counts: dict, total: int) -> dict:
    """Turn a {label: count} map into a {label: percentage} map."""
    if not total:
        return {}
    return {label: round(count / total * 100, 2) for label, count in counts.items()}


def _composition_distribution(rows: list) -> dict:
    """#EHR (Y) holding a given #compositions (X), from the AQL rows."""
    per_ehr = {}
    for row in rows:
        per_ehr[row[0]] = per_ehr.get(row[0], 0) + 1
    if not per_ehr:
        return {}
    counts = list(per_ehr.values())
    return {size: counts.count(size) for size in set(counts)}


def _compositions_per_template(rows: list) -> dict:
    """Share of the compositions every template owns, as a percentage."""
    counts = {}
    for row in rows:
        counts[row[2]] = counts.get(row[2], 0) + 1
    return _percent_map(counts, len(rows))


def _top_ehrs(rows: list, limit: int = TOP_EHRS) -> dict:
    """The EHR carrying the most compositions, most loaded first."""
    counts = {}
    for row in rows:
        counts[row[0]] = counts.get(row[0], 0) + 1
    ordered = sorted(counts.items(), key=lambda item: (-item[1], str(item[0])))
    return dict(ordered[:limit])


def _month_of(value) -> str:
    """Month bucket of an openEHR date/time string; '' when unusable."""
    text = str(value or "")
    return text[:7] if _MONTH.match(text) else ""


def _compositions_per_month(rows: list) -> dict:
    """Compositions per month, oldest month first, from the detail AQL rows."""
    counts = {}
    for row in rows:
        month = _month_of(row[1] if len(row) > 1 else "")
        if month:
            counts[month] = counts.get(month, 0) + 1
    return {month: counts[month] for month in sorted(counts)}


def _compositions_per_name(rows: list) -> dict:
    """Share of the compositions every composition name owns, as a
    percentage, from the detail AQL rows."""
    counts = {}
    for row in rows:
        name = str(row[2] if len(row) > 2 else "") or "unknown"
        counts[name] = counts.get(name, 0) + 1
    return _percent_map(counts, len(rows))


async def get_dashboard_data_ehrbase(
    request: Request,
    auth: str,
    url_base: str,
    url_base_status: str,
    url_base_management: str,
    url_base_ext: str = "",
) -> dict:
    logger = get_logger(request)
    logger.debug("inside get_dashboard data ehrbase")
    async with shared_http_client(request) as client:
        metrics = {}
        # get metrics: ehrsInUse, ehrsCount, compositionsCount, templatesInUse,templatesCount, aqlsCount
        myurl = url_normalize(url_base + "/definition/query/")
        # aqlsCount
        headers = {"Authorization": auth, "Content-Type": "application/json"}
        response = await _try_fetch(
            fetch_get_data(client=client, url=myurl, headers=headers)
        )
        if response is not None and 199 < response.status_code < 210:
            payload = parse_json_response(response)
            if "versions" in payload:
                aqls = payload["versions"]
            else:
                aqls = payload
            metrics["aqlsCount"] = len(aqls)
        else:
            metrics["aqlsCount"] = "Unavailable"
        # ehrsCount
        myurl = url_normalize(url_base + "/query/aql")
        data = {}
        aqltext = "SELECT e/ehr_id/value FROM EHR e"
        data["q"] = aqltext
        headers = {"Authorization": auth, "Content-Type": "application/json"}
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
        # templatesInUse
        # ehrsInUse,compositionsCount,templatesInUse
        myurl = url_normalize(url_base + "/query/aql")
        data = {}
        aqltext = "SELECT e/ehr_id/value,c/uid/value,c/archetype_details/template_id/value FROM EHR e CONTAINS COMPOSITION c"
        data["q"] = aqltext
        headers = {"Authorization": auth, "Content-Type": "application/json"}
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
        # get metrics: templatesCount
        # templatesCount
        myurl = url_normalize(url_base + "/definition/template/adl1.4")
        params = {"format": "JSON"}
        headers = {"Authorization": auth, "Content-Type": "application/XML"}
        response = await _try_fetch(
            fetch_get_data(
                client=client, url=myurl, headers=headers, params=params
            )
        )
        if response is not None and 199 < response.status_code < 210:
            templates = parse_json_response(response)
            metrics["templatesCount"] = len(templates)
        else:
            metrics["templatesCount"] = "Unavailable"
        # archetypesCount: EHRbase keeps its archetypes in the definition API,
        # the Archetype page of the tool has no EHRbase counterpart
        myurl = url_normalize(url_base + "/definition/archetype")
        headers = {"Authorization": auth, "Accept": "application/json"}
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
        myurl = url_normalize(url_base + "/query/aql")
        headers = {"Authorization": auth, "Content-Type": "application/json"}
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
        # get info
        # info from status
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
            except HTTPException:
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
