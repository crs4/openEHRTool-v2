import json
import httpx
from fastapi import FastAPI, HTTPException, Depends, Request
from url_normalize import url_normalize
import redis
from app.backend_ehrbase import (
    get_http_timeout,
    parse_json_response,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
)
from app.utils import get_logger


async def _try_fetch(coro):
    """Run one dashboard sub-request; return None (instead of failing the
    whole dashboard) when the upstream call errors out."""
    try:
        return await coro
    except HTTPException:
        return None


async def get_dashboard_data_ehrbase(
    request: Request,
    auth: str,
    url_base: str,
    url_base_status: str,
    url_base_management: str,
):
    logger = get_logger(request)
    logger.debug("inside get_dashboard data ehrbase")
    async with shared_http_client(request) as client:
        metrics = {}
        barData = {}
        pieData = {}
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
        ehrs_in_use = set()
        templates_in_use = set()
        compositions = {}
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
        # get barData==#ehrs (Y) for a given #compositions (X)
        barData = {}
        if ehrs_in_use and compositions:
            c = [0] * len(ehrs_in_use)
            for i, e in enumerate(ehrs_in_use):
                c[i] = 0
                for r in compositions:
                    if r[0] == e:
                        c[i] += 1
            cpe = {i: c.count(i) for i in c}

            barData = cpe
        # get pieData==compositions per template
        pieData = {}
        if templates_in_use and compositions:
            d = {}
            for i, t in enumerate(templates_in_use):
                for r in compositions:
                    if r[2] == t:
                        if t in d:
                            d[t] += 1
                        else:
                            d[t] = 1
            pieData = d
            # percentage in new pieData
            total_compositions = len(compositions)
            for k, v in pieData.items():
                pieData[k] = round((v / total_compositions) * 100, 2)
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
        return metrics, barData, pieData, info
