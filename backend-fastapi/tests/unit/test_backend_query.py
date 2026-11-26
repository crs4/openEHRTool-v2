"""Unit test per il layer EHRBase delle query AQL.

Questi test fissano i formati reali restituiti da EHRbase: la lista delle
stored query e' un array JSON (i docs mostrano il wrapper {"versions": [...]}),
e i parametri di una query ad-hoc in GET viaggiano in un unico
query_parameters separato da "&".
"""

from __future__ import annotations

import pytest

from app.backend_ehrbase.query import query as query_module
from tests.fakes import json_response

URL_BASE = "http://ehrbase.test/rest/openehr/v1/"
QUERY_NAME = "org.ehrbase.local::myquery"


def patch_get(monkeypatch, response_factory):
    """Sostituisce fetch_get_data e ne registra i kwargs della chiamata."""
    calls = []

    async def fake_get(**kwargs):
        calls.append(kwargs)
        return response_factory()

    monkeypatch.setattr(query_module, "fetch_get_data", fake_get)
    return calls


# ---------------------------------------------------------------------------
# Lista delle stored query (GET /query/query)
# ---------------------------------------------------------------------------
async def test_get_queries_con_array_restituito_da_ehrbase(monkeypatch, fake_request):
    # EHRbase 2.x risponde con un array JSON diretto, non con il wrapper
    # {"versions": [...]} mostrato nella documentazione openEHR.
    payload = [
        {"name": QUERY_NAME, "version": "1.0.0", "q": "SELECT e FROM EHR e"},
        {"name": "org.ehrbase.local::altra", "version": "1.0.0", "q": "SELECT c FROM EHR e"},
    ]
    patch_get(monkeypatch, lambda: json_response(200, payload))

    result = await query_module.get_queries_ehrbase(fake_request, "Basic x", URL_BASE)

    assert result["status"] == "success"
    assert sorted(result["query"]["queries"]) == sorted(
        [QUERY_NAME, "org.ehrbase.local::altra"]
    )
    assert result["query"]["nametoversions"] == {
        QUERY_NAME: ["1.0.0"],
        "org.ehrbase.local::altra": ["1.0.0"],
    }
    assert result["query"]["queriesinfo"] == payload


async def test_get_queries_con_wrapper_versions(monkeypatch, fake_request):
    # Il wrapper documentato dallo spec dev'essere accettato comunque.
    versions = [{"name": QUERY_NAME, "version": "1.0.0"}]
    patch_get(monkeypatch, lambda: json_response(200, {"versions": versions}))

    result = await query_module.get_queries_ehrbase(fake_request, "Basic x", URL_BASE)

    assert result["query"]["queries"] == [QUERY_NAME]
    assert result["query"]["nametoversions"] == {QUERY_NAME: ["1.0.0"]}


async def test_get_queries_piu_versioni_per_lo_stesso_nome(monkeypatch, fake_request):
    payload = [
        {"name": QUERY_NAME, "version": "1.0.0"},
        {"name": QUERY_NAME, "version": "1.1.0"},
    ]
    patch_get(monkeypatch, lambda: json_response(200, payload))

    result = await query_module.get_queries_ehrbase(fake_request, "Basic x", URL_BASE)

    assert result["query"]["queries"] == [QUERY_NAME]
    assert sorted(result["query"]["nametoversions"][QUERY_NAME]) == ["1.0.0", "1.1.0"]


# ---------------------------------------------------------------------------
# Esecuzione ad-hoc in GET (GET /query/run)
# ---------------------------------------------------------------------------
async def test_run_query_get_un_solo_query_parameters(monkeypatch, fake_request):
    # EHRbase accetta UN SOLO query_parameters con coppie name=value unite da
    # "&"; il formato ripetuto "p:name=value" dello spec platform le restituisce
    # un 500.
    calls = patch_get(monkeypatch, lambda: json_response(200, {"result": [[1]]}))

    await query_module.run_query_get_ehrbase(
        fake_request, "Basic x", URL_BASE, "SELECT e FROM EHR e WHERE e = $myid",
        None, None, "myid=00000000-0000-0000-0000-000000000001",
    )

    params = calls[0]["params"]
    assert params["query_parameters"] == "myid=00000000-0000-0000-0000-000000000001"
    assert not any(str(value).startswith("p:") for value in params.values())


async def test_run_query_get_piu_parametri_in_un_valore_solo(monkeypatch, fake_request):
    calls = patch_get(monkeypatch, lambda: json_response(200, {"result": []}))

    await query_module.run_query_get_ehrbase(
        fake_request, "Basic x", URL_BASE, "SELECT e FROM EHR e",
        10, 5, "a=1, b=xyz",
    )

    params = calls[0]["params"]
    assert params["query_parameters"] == "a=1&b=xyz"
    assert params["fetch"] == 10
    assert params["offset"] == 5


async def test_run_query_get_senza_parametri_omette_query_parameters(
    monkeypatch, fake_request
):
    calls = patch_get(monkeypatch, lambda: json_response(200, {"result": []}))

    await query_module.run_query_get_ehrbase(
        fake_request, "Basic x", URL_BASE, "SELECT e FROM EHR e", None, None, ""
    )

    assert "query_parameters" not in calls[0]["params"]


async def test_run_query_get_parametro_malformato_restituisce_400(
    monkeypatch, fake_request
):
    patch_get(monkeypatch, lambda: json_response(200, {"result": []}))

    with pytest.raises(Exception) as excinfo:
        await query_module.run_query_get_ehrbase(
            fake_request, "Basic x", URL_BASE, "SELECT e FROM EHR e",
            None, None, "senzauguale",
        )

    assert excinfo.value.status_code == 400
