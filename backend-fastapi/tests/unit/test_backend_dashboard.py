"""Unit test per l'aggregazione dati della dashboard."""

from __future__ import annotations

import pytest

from app.backend_ehrbase.dashboard import dashboard
from app.backend_ferroehr.dashboard import dashboard as ferro_dashboard
from tests.fakes import json_response

URL_BASE = "http://ehrbase.test/rest/openehr/v1/"
URL_STATUS = "http://ehrbase.test/rest/status"
URL_MANAGEMENT = "http://ehrbase.test/management/"
FERRO_URL_BASE = "http://ferro.test/ferroehr/rest/openehr/v1/"
FERRO_URL_EXT = "http://ferro.test/ferroehr/rest/extensions/v1/"
FERRO_URL_STATUS = "http://ferro.test/ferroehr/rest/status"

COMPOSITION_ROWS = [
    ["e1", "c1", "t1", "2026-01-01T10:00:00Z", "Prescription"],
    ["e1", "c2", "t1", "2026-01-15", "Prescription"],
    ["e2", "c3", "t2", "2025-12-20", "vcf_report"],
]
DETAIL_ROWS = [
    ["e1", "2026-01-01T10:00:00Z", "Prescription"],
    ["e1", "2026-01-15", "Prescription"],
    ["e2", "2025-12-20", "vcf_report"],
]


def install_fakes(monkeypatch, module, get_responses, post_responses):
    calls = []

    async def fake_get(client, url, headers, params=None, timeout=None):
        calls.append(("GET", url, params))
        return get_responses.pop(0)

    async def fake_post(client, url, headers, data=None, params=None, timeout=None):
        calls.append(("POST", url, data))
        return post_responses.pop(0)

    monkeypatch.setattr(module, "fetch_get_data", fake_get)
    monkeypatch.setattr(module, "fetch_post_data", fake_post)
    return calls


async def test_dashboard_calcola_metriche_e_grafici(monkeypatch, fake_request):
    calls = install_fakes(
        monkeypatch,
        dashboard,
        get_responses=[
            json_response(200, {"versions": [{"name": "q1"}, {"name": "q2"}]}),
            json_response(200, [{"id": "t1"}, {"id": "t2"}]),
            json_response(200, ["a1", "a2", "a3"]),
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
            json_response(200, {"rows": DETAIL_ROWS}),
        ],
    )

    data = await dashboard.get_dashboard_data_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_STATUS, URL_MANAGEMENT
    )

    assert data["metrics"] == {
        "aqlsCount": 2,
        "ehrsCount": 3,
        "compositionsCount": 3,
        "ehrsInUse": 2,
        "templatesInUse": 2,
        "templatesCount": 2,
        "archetypesCount": 3,
        "emptyEhrs": 1,
    }
    assert data["barData"] == {2: 1, 1: 1}
    assert data["pieData"] == {"t1": 66.67, "t2": 33.33}
    assert data["timeData"] == {"2025-12": 1, "2026-01": 2}
    assert data["nameData"] == {"Prescription": 66.67, "vcf_report": 33.33}
    assert data["topEhrs"] == {"e1": 2, "e2": 1}
    assert data["info"] == {"ehrbase_version": "2.15.0"}
    assert [call[0] for call in calls] == [
        "GET",
        "POST",
        "POST",
        "GET",
        "GET",
        "POST",
        "GET",
    ]
    assert "definition/query" in calls[0][1]
    assert calls[3][2] == {"format": "JSON"}
    # gli archetipi EHRbase vivono nell'API definition
    assert calls[4][1].endswith("/definition/archetype")


async def test_dashboard_accetta_lista_aql_senza_versions(monkeypatch, fake_request):
    install_fakes(
        monkeypatch,
        dashboard,
        get_responses=[
            json_response(200, [{"name": "q1"}]),
            json_response(200, []),
            json_response(200, []),
            json_response(200, {}),
        ],
        post_responses=[
            json_response(200, {"rows": []}),
            json_response(200, {"rows": []}),
            json_response(200, {"rows": []}),
        ],
    )

    data = await dashboard.get_dashboard_data_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_STATUS, URL_MANAGEMENT
    )

    assert data["metrics"]["aqlsCount"] == 1
    assert data["metrics"]["ehrsCount"] == 0
    assert data["metrics"]["compositionsCount"] == 0
    assert data["metrics"]["templatesCount"] == 0
    assert data["metrics"]["emptyEhrs"] == 0
    assert data["barData"] == {}
    assert data["timeData"] == {}
    assert data["topEhrs"] == {}


async def test_dashboard_servizi_non_disponibili(monkeypatch, fake_request):
    install_fakes(
        monkeypatch,
        dashboard,
        get_responses=[
            json_response(500),
            json_response(500),
            json_response(500),
            json_response(500),
        ],
        post_responses=[json_response(500), json_response(500), json_response(500)],
    )

    data = await dashboard.get_dashboard_data_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_STATUS, URL_MANAGEMENT
    )

    assert data["metrics"] == {
        "aqlsCount": "Unavailable",
        "ehrsCount": "Unavailable",
        "compositionsCount": "Unavailable",
        "ehrsInUse": "Unavailable",
        "templatesInUse": "Unavailable",
        "templatesCount": "Unavailable",
        "archetypesCount": "Unavailable",
        "emptyEhrs": "Unavailable",
    }
    assert data["barData"] == {}
    assert data["pieData"] == {}
    assert data["timeData"] == {}
    assert data["nameData"] == {}
    assert data["topEhrs"] == {}
    assert data["info"] == {"status": "Unavailable"}


async def test_dashboard_aql_dettaglio_ko_lascia_vivere_il_resto(
    monkeypatch, fake_request
):
    """Un server che rifiuta start_time/name azzera solo i due grafici nuovi."""
    install_fakes(
        monkeypatch,
        dashboard,
        get_responses=[
            json_response(200, {"versions": []}),
            json_response(200, [{"id": "t1"}]),
            json_response(200, ["a1"]),
            json_response(200, {"ehrbase_version": "2.15.0"}),
        ],
        post_responses=[
            json_response(200, {"rows": [["e1"]]}),
            json_response(200, {"rows": [["e1", "c1", "t1"]]}),
            json_response(400),
        ],
    )

    data = await dashboard.get_dashboard_data_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_STATUS, URL_MANAGEMENT
    )

    assert data["metrics"]["compositionsCount"] == 1
    assert data["pieData"] == {"t1": 100.0}
    assert data["timeData"] == {}
    assert data["nameData"] == {}


async def test_dashboard_ferroehr_usa_lestensioni_per_gli_archetipi(
    monkeypatch, fake_request
):
    calls = install_fakes(
        monkeypatch,
        ferro_dashboard,
        get_responses=[
            json_response(200, {"versions": [{"name": "q1"}]}),
            json_response(200, [{"template_id": "t1"}]),
            json_response(200, ["a1", "a2"]),
            json_response(200, {"status": "UP", "server_version": "5.7.1-rc1"}),
        ],
        post_responses=[
            json_response(200, {"rows": [["e1"], ["e2"]]}),
            json_response(200, {"rows": COMPOSITION_ROWS}),
            json_response(200, {"rows": DETAIL_ROWS}),
        ],
    )

    data = await ferro_dashboard.get_dashboard_data_ferroehr(
        fake_request,
        "Basic x",
        FERRO_URL_BASE,
        FERRO_URL_STATUS,
        "",
        FERRO_URL_EXT,
    )

    assert data["metrics"] == {
        "aqlsCount": 1,
        "ehrsCount": 2,
        "compositionsCount": 3,
        "ehrsInUse": 2,
        "templatesInUse": 2,
        "templatesCount": 1,
        "archetypesCount": 2,
        "emptyEhrs": 0,
    }
    assert data["timeData"] == {"2025-12": 1, "2026-01": 2}
    assert data["topEhrs"] == {"e1": 2, "e2": 1}
    assert calls[4][1].endswith("extensions/v1/definition/archetype/adl1.4")


def test_mese_e_percentuali():
    assert dashboard._month_of("2026-01-01T10:00:00Z") == "2026-01"
    assert dashboard._month_of("2020-10-10") == "2020-10"
    assert dashboard._month_of(None) == ""
    assert dashboard._month_of("not-a-date") == ""
    assert dashboard._percent_map({"a": 1, "b": 3}, 4) == {"a": 25.0, "b": 75.0}
    assert dashboard._percent_map({"a": 1}, 0) == {}


def test_top_ehrs_ordina_e_limita():
    rows = [["e1", "c"], ["e1", "c"], ["e2", "c"], ["e3", "c"], ["e4", "c"]]
    assert list(dashboard._top_ehrs(rows, limit=2).items()) == [("e1", 2), ("e2", 1)]
    assert dashboard._top_ehrs([]) == {}
