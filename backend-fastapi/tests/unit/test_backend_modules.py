"""Unit test per i moduli backend_ehrbase (template, query, ehr, composition).

Gli helper HTTP vengono sostituiti: nessuna richiesta di rete reale.
"""

from __future__ import annotations

import json

import pytest
from fastapi import HTTPException

from app.backend_ehrbase.composition import composition as comp
from app.backend_ehrbase.ehr import ehr as ehr_mod
from app.backend_ehrbase.query import query as query_mod
from app.backend_ehrbase.template import template as tpl
from tests.fakes import install_http as install, json_response, text_response

URL_BASE = "http://ehrbase.test/rest/openehr/v1/"
URL_ECIS = "http://ehrbase.test/rest/ecis/v1/"


# ---------------------------------------------------------------------------
# TEMPLATE
# ---------------------------------------------------------------------------
async def test_get_templates_ehrbase(monkeypatch, fake_request):
    http = install(monkeypatch, tpl)
    http.add("get", json_response(200, [{"templateId": "t1"}]))

    result = await tpl.get_templates_ehrbase(fake_request, "Basic x", URL_BASE)

    assert result["status_code"] == 200
    assert result["status"] == "success"
    assert result["template"] == [{"templateId": "t1"}]
    assert http.calls[0]["url"].endswith("definition/template/adl1.4")


async def test_get_templates_ehrbase_parametro_format_corretto(monkeypatch, fake_request):
    http = install(monkeypatch, tpl)
    http.add("get", json_response(200, []))

    await tpl.get_templates_ehrbase(fake_request, "Basic x", URL_BASE)

    assert http.calls[0]["params"] == {"format": "json"}


async def test_get_template_ehrbase_opt_rende_xml_e_codifica_hash(monkeypatch, fake_request):
    http = install(monkeypatch, tpl)
    http.add("get", text_response(200, "<template><id>a#b</id></template>"))

    result = await tpl.get_template_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, "t1", "opt", "2.6.0"
    )

    assert result["status"] == "success"
    assert "<template>" in result["template"]
    assert "a%23b" in result["template"]
    assert http.calls[0]["headers"]["Content-Type"] == "application/xml"


async def test_get_template_ehrbase_webtemplate_versione_nuova(monkeypatch, fake_request):
    http = install(monkeypatch, tpl)
    http.add("get", json_response(200, {"tree": {"id": "t1"}}))

    result = await tpl.get_template_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, "t1", "webtemplate", "2.6.0"
    )

    assert result["template"] == {"tree": {"id": "t1"}}
    assert "definition/template/adl1.4/t1" in http.calls[0]["url"]
    assert http.calls[0]["headers"]["Accept"] == "application/openehr.wt+json"


async def test_get_template_ehrbase_webtemplate_versione_legacy(monkeypatch, fake_request):
    http = install(monkeypatch, tpl)
    http.add("get", json_response(200, {"tree": {"id": "t1"}}))

    await tpl.get_template_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, "t1", "webtemplate", "2.4.0"
    )

    assert "rest/ecis/v1/template/t1" in http.calls[0]["url"]


async def test_post_template_ehrbase(monkeypatch, fake_request):
    http = install(monkeypatch, tpl)
    http.add("post", text_response(200))

    result = await tpl.post_template_ehrbase(
        fake_request, "Basic x", URL_BASE, "<template/>"
    )

    assert result["status"] == "success"
    assert http.calls[0]["data"] == "<template/>"


# ---------------------------------------------------------------------------
# QUERY
# ---------------------------------------------------------------------------
async def test_get_queries_ehrbase_raggruppa_per_nome(monkeypatch, fake_request):
    http = install(monkeypatch, query_mod)
    http.add(
        "get",
        json_response(
            200,
            {
                "versions": [
                    {"name": "q1", "version": "1.0.0"},
                    {"name": "q1", "version": "1.0.1"},
                    {"name": "q2", "version": "1.0.0"},
                ]
            },
        ),
    )

    result = await query_mod.get_queries_ehrbase(fake_request, "Basic x", URL_BASE)

    assert set(result["query"]["queries"]) == {"q1", "q2"}
    assert result["query"]["nametoversions"]["q1"] == ["1.0.0", "1.0.1"]


async def test_get_query_ehrbase_con_e_senza_versione(monkeypatch, fake_request):
    http = install(monkeypatch, query_mod)
    http.add("get", json_response(200, {"name": "q1"}))
    http.add("get", json_response(200, {"name": "q1"}))

    await query_mod.get_query_ehrbase(
        fake_request, "Basic x", URL_BASE, "q1", "1.0.0"
    )
    await query_mod.get_query_ehrbase(fake_request, "Basic x", URL_BASE, "q1", None)

    assert http.calls[0]["url"].endswith("definition/query/q1/1.0.0")
    assert http.calls[1]["url"].endswith("definition/query/q1")


async def test_put_query_ehrbase_con_versione(monkeypatch, fake_request):
    http = install(monkeypatch, query_mod)
    http.add("put", text_response(200, headers={"date": "Mon, 01 Jan 2024"}))

    result = await query_mod.put_query_ehrbase(
        fake_request, "Basic x", URL_BASE, "SELECT 1", "q1", "1.0.0", "AQL"
    )

    assert result["query"]["name"] == "q1"
    assert result["query"]["version"] == "1.0.0"
    assert result["query"]["saved"] == "Mon, 01 Jan 2024"
    assert http.calls[0]["params"] == {"type": "AQL", "format": "RAW"}


async def test_put_query_ehrbase_senza_versione_legge_location(monkeypatch, fake_request):
    http = install(monkeypatch, query_mod)
    http.add(
        "put",
        text_response(
            200,
            headers={
                "Location": "prefix::namespace/1.0.5",
                "date": "Mon, 01 Jan 2024",
            },
        ),
    )

    result = await query_mod.put_query_ehrbase(
        fake_request, "Basic x", URL_BASE, "SELECT 1", "q1", "", "AQL"
    )

    assert result["query"]["version"] == "1.0.5"


async def test_runstored_query_get_ehrbase_costruisce_i_parametri(monkeypatch, fake_request):
    http = install(monkeypatch, query_mod)
    http.add("get", json_response(200, {"rows": []}))

    result = await query_mod.runstored_query_get_ehrbase(
        fake_request, "Basic x", URL_BASE, "q1", "1.0.0", 10, 5, "a=1,b=2"
    )

    assert result["query"] == {"rows": []}
    assert http.calls[0]["params"] == {
        "fetch": 10,
        "offset": 5,
        "query_parameters": "a=1&b=2",
    }


async def test_run_query_post_ehrbase_converte_i_query_parameters(monkeypatch, fake_request):
    http = install(monkeypatch, query_mod)
    http.add("post", json_response(200, {"rows": []}))

    await query_mod.run_query_post_ehrbase(
        fake_request, "Basic x", URL_BASE, "SELECT 1", 0, 0, "a=1,b=testo"
    )

    body = json.loads(http.calls[0]["data"])
    assert body["q"] == "SELECT 1"
    assert body["query_parameters"] == {"a": 1, "b": "testo"}


# ---------------------------------------------------------------------------
# EHR
# ---------------------------------------------------------------------------
async def test_get_ehr_by_ehrid_ehrbase(monkeypatch, fake_request):
    http = install(monkeypatch, ehr_mod)
    http.add("get", json_response(200, {"ehr_id": {"value": "e1"}}))

    result = await ehr_mod.get_ehr_by_ehrid_ehrbase(
        fake_request, "Basic x", URL_BASE, "e1"
    )

    assert result["ehr"] == {"ehr_id": {"value": "e1"}}
    assert http.calls[0]["url"].endswith("ehr/e1")
    assert http.calls[0]["headers"]["Prefer"] == "return={representation|minimal}"


async def test_get_ehr_by_sid_sns_ehrbase_parametri(monkeypatch, fake_request):
    http = install(monkeypatch, ehr_mod)
    http.add(
        "get",
        json_response(200, {"ehr_id": {"value": "e1"}}),
    )

    result = await ehr_mod.get_ehr_by_sid_sns_ehrbase(
        fake_request, "Basic x", URL_BASE, "patient-1", "acme"
    )

    assert result["ehrid"] == "e1"
    assert http.calls[0]["params"] == {
        "subject_id": "patient-1",
        "subject_namespace": "acme",
    }


async def test_post_ehr_by_ehrid_senza_ehrid_usa_post(monkeypatch, fake_request):
    http = install(monkeypatch, ehr_mod)
    http.add("post", text_response(201, headers={"ETag": '"e9"'}))

    result = await ehr_mod.post_ehr_by_ehrid_ehrbase(
        fake_request, "Basic x", URL_BASE, ""
    )

    assert http.calls[0]["method"] == "post"
    assert http.calls[0]["url"].endswith("/ehr")
    assert result["ehrid"] == "e9"


async def test_post_ehr_by_ehrid_con_ehrid_usa_put(monkeypatch, fake_request):
    http = install(monkeypatch, ehr_mod)
    http.add("put", text_response(200, headers={"ETag": '"e1"'}))

    result = await ehr_mod.post_ehr_by_ehrid_ehrbase(
        fake_request, "Basic x", URL_BASE, "e1"
    )

    assert http.calls[0]["method"] == "put"
    assert http.calls[0]["url"].endswith("ehr/e1")
    assert result["ehrid"] == "e1"


async def test_put_ehrstatus_ehrbase(monkeypatch, fake_request):
    http = install(monkeypatch, ehr_mod)
    http.add("put", text_response(200))

    result = await ehr_mod.put_ehrstatus_ehrbase(
        fake_request, "Basic x", URL_BASE, "{}", "e1", "e1::ns::2"
    )

    assert result["ehr"]["ehrstatusVersionedId"] == "e1::ns::2"
    assert http.calls[0]["headers"]["If-Match"] == "e1::ns::2"
    assert http.calls[0]["params"] == {"format": "RAW"}
    assert http.calls[0]["url"].endswith("ehr/e1/ehr_status")


async def test_get_ehrstatus_ehrbase_tre_opzioni(monkeypatch, fake_request):
    http = install(monkeypatch, ehr_mod)
    for _ in range(3):
        http.add("get", json_response(200, {"status": "ok"}))

    await ehr_mod.get_ehrstatus_ehrbase(fake_request, "Basic x", URL_BASE, "e1", "", 1)
    await ehr_mod.get_ehrstatus_ehrbase(
        fake_request, "Basic x", URL_BASE, "e1", "2024-01-01T00:00:00Z", 2
    )
    await ehr_mod.get_ehrstatus_ehrbase(
        fake_request, "Basic x", URL_BASE, "e1", "e1::ns::2", 3
    )

    assert http.calls[0]["params"] == {}
    assert http.calls[1]["params"] == {"version_at_time": "2024-01-01T00:00:00Z"}
    assert http.calls[2]["url"].endswith("ehr_status/e1::ns::2")


# ---------------------------------------------------------------------------
# COMPOSITION
# ---------------------------------------------------------------------------
async def test_post_composition_json_versione_nuova(monkeypatch, fake_request):
    http = install(monkeypatch, comp)
    http.add(
        "post",
        text_response(
            200, headers={"Location": "http://x/ehr/e1/composition/c1::ns::1"}
        ),
    )

    result = await comp.post_composition_ehrbase(
        fake_request,
        "Basic x",
        URL_BASE,
        URL_ECIS,
        "e1",
        "tpl1",
        "{}",
        "json",
        "2.6.0",
        False,
    )

    assert result["compositionid"] == "c1::ns::1"
    assert http.calls[0]["params"] == {"format": "JSON"}
    assert http.calls[0]["headers"]["Content-Type"] == "application/json"


async def test_post_composition_json_versione_legacy(monkeypatch, fake_request):
    http = install(monkeypatch, comp)
    http.add(
        "post",
        text_response(200, headers={"Location": "http://x/composition/c1"}),
    )

    await comp.post_composition_ehrbase(
        fake_request,
        "Basic x",
        URL_BASE,
        URL_ECIS,
        "e1",
        "tpl1",
        "{}",
        "json",
        "2.4.0",
        False,
    )

    assert http.calls[0]["params"] == {"format": "RAW"}


async def test_post_composition_structured_legacy_usa_ecis(monkeypatch, fake_request):
    http = install(monkeypatch, comp)
    http.add(
        "post",
        text_response(200, headers={"Location": "http://x/composition/c1"}),
    )

    await comp.post_composition_ehrbase(
        fake_request,
        "Basic x",
        URL_BASE,
        URL_ECIS,
        "e1",
        "tpl1",
        "{}",
        "structured",
        "2.4.0",
        False,
    )

    assert http.calls[0]["url"].startswith(URL_ECIS)
    assert http.calls[0]["params"]["format"] == "STRUCTURED"


async def test_post_composition_formato_invalido(monkeypatch, fake_request):
    http = install(monkeypatch, comp)

    with pytest.raises(HTTPException) as exc:
        await comp.post_composition_ehrbase(
            fake_request,
            "Basic x",
            URL_BASE,
            URL_ECIS,
            "e1",
            "tpl1",
            "{}",
            "inesistente",
            "2.6.0",
            False,
        )

    assert exc.value.status_code == 400
    assert http.calls == []


async def test_post_composition_con_check_confronta_col_risultato(monkeypatch, fake_request):
    http = install(monkeypatch, comp)
    http.add(
        "post",
        text_response(
            200, headers={"Location": "http://x/ehr/e1/composition/c1::ns::1"}
        ),
    )

    async def fake_get_composition(*args, **kwargs):
        return {"composition": {"a": 1}}

    monkeypatch.setattr(comp, "get_composition_ehrbase", fake_get_composition)
    monkeypatch.setattr(comp, "composition_check", lambda *args: None)

    result = await comp.post_composition_ehrbase(
        fake_request,
        "Basic x",
        URL_BASE,
        URL_ECIS,
        "e1",
        "tpl1",
        '{"a": 1}',
        "json",
        "2.6.0",
        True,
    )

    assert "Successful" in result["composition"]["check"]


async def test_put_composition_incrementa_la_versione(monkeypatch, fake_request):
    http = install(monkeypatch, comp)
    http.add("put", text_response(200))

    result = await comp.put_composition_ehrbase(
        fake_request,
        "Basic x",
        URL_BASE,
        URL_ECIS,
        "e1",
        "tpl1",
        "{}",
        "json",
        "2.6.0",
        False,
        "uid-1::ns::1",
    )

    assert result["compositionvid"] == "uid-1::ns::2"
    assert http.calls[0]["headers"]["If-Match"] == "uid-1::ns::1"
    assert http.calls[0]["url"].endswith("composition/uid-1")


async def test_get_composition_json_restituisce_dict(monkeypatch, fake_request):
    http = install(monkeypatch, comp)
    http.add("get", json_response(200, {"a": 1}))

    result = await comp.get_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, "c1", "e1", "json", "2.6.0"
    )

    assert result["composition"] == {"a": 1}
