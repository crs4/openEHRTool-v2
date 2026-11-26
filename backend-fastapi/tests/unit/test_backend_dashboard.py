"""Unit test per l'aggregazione dati della dashboard."""

from __future__ import annotations

import pytest

from app.backend_ehrbase.dashboard import dashboard
from tests.fakes import json_response

URL_BASE = "http://ehrbase.test/rest/openehr/v1/"
URL_STATUS = "http://ehrbase.test/rest/status"
URL_MANAGEMENT = "http://ehrbase.test/management/"


def install_fakes(monkeypatch, get_responses, post_responses):
    calls = []

    async def fake_get(client, url, headers, params=None, timeout=None):
        calls.append(("GET", url, params))
        return get_responses.pop(0)

    async def fake_post(client, url, headers, data=None, params=None, timeout=None):
        calls.append(("POST", url, data))
        return post_responses.pop(0)

    monkeypatch.setattr(dashboard, "fetch_get_data", fake_get)
    monkeypatch.setattr(dashboard, "fetch_post_data", fake_post)
    return calls


async def test_dashboard_calcola_metriche_e_grafici(monkeypatch, fake_request):
    calls = install_fakes(
        monkeypatch,
        get_responses=[
            json_response(200, {"versions": [{"name": "q1"}, {"name": "q2"}]}),
            json_response(200, [{"id": "t1"}, {"id": "t2"}]),
            json_response(200, {"ehrbase_version": "2.15.0"}),
        ],
        post_responses=[
            json_response(200, {"rows": [["e1"], ["e2"], ["e3"]]}),
            json_response(
                200,
                {
                    "rows": [
                        ["e1", "c1", "t1"],
                        ["e1", "c2", "t1"],
                        ["e2", "c3", "t2"],
                    ]
                },
            ),
        ],
    )

    metrics, bar_data, pie_data, info = await dashboard.get_dashboard_data_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_STATUS, URL_MANAGEMENT
    )

    assert metrics == {
        "aqlsCount": 2,
        "ehrsCount": 3,
        "compositionsCount": 3,
        "ehrsInUse": 2,
        "templatesInUse": 2,
        "templatesCount": 2,
    }
    assert bar_data == {2: 1, 1: 1}
    assert pie_data == {"t1": 66.67, "t2": 33.33}
    assert info == {"ehrbase_version": "2.15.0"}
    assert [call[0] for call in calls] == ["GET", "POST", "POST", "GET", "GET"]
    assert "definition/query" in calls[0][1]
    assert calls[3][2] == {"format": "JSON"}


async def test_dashboard_accetta_lista_aql_senza_versions(monkeypatch, fake_request):
    install_fakes(
        monkeypatch,
        get_responses=[
            json_response(200, [{"name": "q1"}]),
            json_response(200, []),
            json_response(200, {}),
        ],
        post_responses=[
            json_response(200, {"rows": []}),
            json_response(200, {"rows": []}),
        ],
    )

    metrics, _, _, _ = await dashboard.get_dashboard_data_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_STATUS, URL_MANAGEMENT
    )

    assert metrics["aqlsCount"] == 1
    assert metrics["ehrsCount"] == 0
    assert metrics["compositionsCount"] == 0
    assert metrics["templatesCount"] == 0


async def test_dashboard_servizi_non_disponibili(monkeypatch, fake_request):
    install_fakes(
        monkeypatch,
        get_responses=[
            json_response(500),
            json_response(500),
            json_response(500),
        ],
        post_responses=[json_response(500), json_response(500)],
    )

    metrics, bar_data, pie_data, info = await dashboard.get_dashboard_data_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_STATUS, URL_MANAGEMENT
    )

    assert metrics == {
        "aqlsCount": "Unavailable",
        "ehrsCount": "Unavailable",
        "compositionsCount": "Unavailable",
        "ehrsInUse": "Unavailable",
        "templatesInUse": "Unavailable",
        "templatesCount": "Unavailable",
    }
    assert bar_data == {}
    assert pie_data == {}
    assert info == {"status": "Unavailable"}
