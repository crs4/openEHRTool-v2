"""Unit test per il layer EHRBase delle composition.

Copre i rami che test_backend_modules.py non tocca: i formati xml/flat/
structured (compreso il passaggio agli endpoint ECIS per EHRbase <= 2.5.0),
le versioni delle composition, gli esempi di template e l'inserimento batch.

I payload di esempio hanno la forma reale restituita da EHRbase 2.x:
flat con chiavi "template/path|value", structured annidato con "|code",
json openEHR con "_type", xml con archetype_node_id.
"""

from __future__ import annotations

import httpx
import pytest
from fastapi import HTTPException

from app.backend_ehrbase.composition import composition as comp
from tests.fakes import install_http, json_response, text_response

URL_BASE = "http://ehrbase.test/rest/openehr/v1/"
URL_ECIS = "http://ehrbase.test/rest/ecis/v1/"
EHRID = "58fa61f1-b0c8-4940-897c-c57c97301157"
COMPOSITION_ID = "b29c4d0a-2f55-4d12-9943-f01cf25afcb6"
COMPOSITION_VID = f"{COMPOSITION_ID}::local::1"
TEMPLATE_ID = "vcf_report"

FLAT_COMPOSITION = (
    '{"composition": {'
    '"vcf_report/category|code": "433", '
    '"vcf_report/category|value": "event", '
    '"composition/uid|value": "' + COMPOSITION_ID + '", '
    '"content[openEHR-EHR-OBSERVATION.observation.v0/data|any_event/numerical_value|magnitude": 36.5'
    "}}"
)
STRUCTURED_COMPOSITION = (
    '{"composition": {"vcf_report": {'
    '"category": [{"|code": "433", "|value": "event"}], '
    '"content": [{"numerical_value": [{"magnitude": 36.5}]}]'
    "}}}"
)
OPENEHR_JSON_COMPOSITION = (
    '{"_type": "COMPOSITION", "name": {"_type": "DV_TEXT", "value": "vcf_report"}, '
    '"content": [{"_type": "OBSERVATION", "name": {"_type": "DV_TEXT", "value": "oss"}}]}'
)
XML_COMPOSITION = (
    '<composition xmlns:ns2="http://schemas.openehr.org/v1" '
    'archetype_node_id="openEHR-EHR-COMPOSITION.report.v1">'
    "<name><value>vcf_report</value></name>"
    "</composition>"
)


def location_response(composition_id: str = COMPOSITION_VID, status: int = 200):
    return text_response(
        status,
        headers={"Location": f"http://ehrbase.test/ehr/{EHRID}/composition/{composition_id}"},
    )


# ---------------------------------------------------------------------------
# POST (single composition)
# ---------------------------------------------------------------------------
async def test_post_composition_xml_usa_header_e_parametri_xml(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())

    result = await comp.post_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
        XML_COMPOSITION, "xml", "2.6.0", False,
    )

    assert result["compositionid"] == COMPOSITION_VID
    call = http.calls[0]
    assert call["url"].endswith(f"ehr/{EHRID}/composition")
    assert call["params"] == {"format": "XML"}
    assert call["headers"]["Content-Type"] == "application/xml"
    assert call["headers"]["Accept"] == "application/xml"


async def test_post_composition_flat_versione_nuova_resta_su_openehr(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())

    await comp.post_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
        FLAT_COMPOSITION, "flat", "2.6.0", False,
    )

    call = http.calls[0]
    assert call["url"].startswith(URL_BASE)
    assert call["params"] == {"format": "FLAT", "templateId": TEMPLATE_ID, "ehrId": EHRID}


async def test_post_composition_flat_versione_legacy_usa_ecis(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())

    await comp.post_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
        FLAT_COMPOSITION, "flat", "2.4.0", False,
    )

    assert http.calls[0]["url"] == URL_ECIS + "composition"


async def test_post_composition_structured_versione_nuova(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())

    await comp.post_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
        STRUCTURED_COMPOSITION, "structured", "2.6.0", False,
    )

    assert http.calls[0]["url"].startswith(URL_BASE)
    assert http.calls[0]["params"] == {
        "format": "STRUCTURED",
        "templateId": TEMPLATE_ID,
        "ehrId": EHRID,
    }


async def test_post_composition_check_diverso_segnala_avviso(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())

    async def fake_get(*args, **kwargs):
        return {"composition": {"a": 2}}

    monkeypatch.setattr(comp, "get_composition_ehrbase", fake_get)
    monkeypatch.setattr(comp, "composition_check", lambda *args: '["- a: 1", "+ a: 2"]')

    result = await comp.post_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
        '{"a": 1}', "json", "2.6.0", True,
    )

    assert result["composition"]["check"].startswith("WARNING")
    assert result["composition"]["checkinfo"] == '["- a: 1", "+ a: 2"]'


async def test_post_composition_check_xml_confronta_testo_senza_json(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())

    seen = {}

    async def fake_get(*args, **kwargs):
        return {"composition": XML_COMPOSITION}

    def fake_check(posted, retrieved, format):
        seen["posted"] = posted
        seen["retrieved"] = retrieved
        seen["format"] = format
        return None

    monkeypatch.setattr(comp, "get_composition_ehrbase", fake_get)
    monkeypatch.setattr(comp, "composition_check", fake_check)

    result = await comp.post_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
        XML_COMPOSITION, "xml", "2.6.0", True,
    )

    assert "Successful" in result["composition"]["check"]
    # in xml il confronto avviene sul testo, non su json.dumps
    assert seen["retrieved"] == XML_COMPOSITION
    assert seen["format"] == "xml"


async def test_post_composition_errore_upstream_propagato(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("post", text_response(404, text="not found"))

    with pytest.raises(httpx.HTTPStatusError):
        await comp.post_composition_ehrbase(
            fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
            "{}", "json", "2.6.0", False,
        )


async def test_post_composition_location_malformato_restituisce_500(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("post", text_response(200))

    with pytest.raises(HTTPException) as exc:
        await comp.post_composition_ehrbase(
            fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
            "{}", "json", "2.6.0", False,
        )

    assert exc.value.status_code == 500


# ---------------------------------------------------------------------------
# PUT
# ---------------------------------------------------------------------------
async def test_put_composition_xml(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("put", text_response(200))

    result = await comp.put_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
        XML_COMPOSITION, "xml", "2.6.0", False, COMPOSITION_VID,
    )

    assert result["compositionvid"] == f"{COMPOSITION_ID}::local::2"
    call = http.calls[0]
    assert call["headers"]["If-Match"] == COMPOSITION_VID
    assert call["params"] == {"format": "XML"}
    assert call["url"].endswith(f"ehr/{EHRID}/composition/{COMPOSITION_ID}")


async def test_put_composition_structured_legacy_usa_ecis(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("put", text_response(200))

    await comp.put_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
        STRUCTURED_COMPOSITION, "structured", "2.4.0", False, COMPOSITION_VID,
    )

    assert http.calls[0]["url"] == URL_ECIS + f"composition/{COMPOSITION_ID}"


async def test_put_composition_flat_legacy_usa_ecis(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("put", text_response(200))

    await comp.put_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
        FLAT_COMPOSITION, "flat", "2.4.0", False, COMPOSITION_VID,
    )

    call = http.calls[0]
    assert call["url"] == URL_ECIS + f"composition/{COMPOSITION_ID}"
    assert call["params"] == {"format": "FLAT", "templateId": TEMPLATE_ID, "ehrId": EHRID}


async def test_put_composition_formato_invalido_restituisce_400(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)

    with pytest.raises(HTTPException) as exc:
        await comp.put_composition_ehrbase(
            fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
            "{}", "yaml", "2.6.0", False, COMPOSITION_VID,
        )

    assert exc.value.status_code == 400
    assert http.calls == []


async def test_put_composition_con_check_di_confronto(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("put", text_response(200))

    calls = []

    async def fake_get(request, auth, url_base, url_base_ecis, compositionid, *args):
        calls.append(compositionid)
        return {"composition": {"a": 1}}

    monkeypatch.setattr(comp, "get_composition_ehrbase", fake_get)
    monkeypatch.setattr(comp, "composition_check", lambda *args: None)

    result = await comp.put_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
        '{"a": 1}', "json", "2.6.0", True, COMPOSITION_VID,
    )

    assert "Successful" in result["composition"]["check"]
    # il re-fetch usa la nuova versioned id
    assert calls == [f"{COMPOSITION_ID}::local::2"]


async def test_put_composition_json_versione_legacy_usa_raw(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("put", text_response(200))

    await comp.put_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
        OPENEHR_JSON_COMPOSITION, "json", "2.4.0", False, COMPOSITION_VID,
    )

    assert http.calls[0]["params"] == {"format": "RAW"}
    assert http.calls[0]["url"].startswith(URL_BASE)


async def test_put_composition_check_xml_confronta_testo(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("put", text_response(200))

    seen = {}

    async def fake_get(*args, **kwargs):
        return {"composition": XML_COMPOSITION}

    def fake_check(posted, retrieved, format):
        seen["retrieved"] = retrieved
        return ["<name> different"]

    monkeypatch.setattr(comp, "get_composition_ehrbase", fake_get)
    monkeypatch.setattr(comp, "composition_check", fake_check)

    result = await comp.put_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
        XML_COMPOSITION, "xml", "2.6.0", True, COMPOSITION_VID,
    )

    assert seen["retrieved"] == XML_COMPOSITION
    assert result["composition"]["check"].startswith("WARNING")
    assert result["composition"]["checkinfo"] == ["<name> different"]


async def test_put_composition_con_check_diverso_segnala_avviso(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("put", text_response(200))

    async def fake_get(*args, **kwargs):
        return {"composition": {"a": 2}}

    monkeypatch.setattr(comp, "get_composition_ehrbase", fake_get)
    monkeypatch.setattr(comp, "composition_check", lambda *args: "[diff]")

    result = await comp.put_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, EHRID, TEMPLATE_ID,
        '{"a": 1}', "json", "2.6.0", True, COMPOSITION_VID,
    )

    assert result["composition"]["checkinfo"] == "[diff]"


# ---------------------------------------------------------------------------
# GET
# ---------------------------------------------------------------------------
async def test_get_composition_xml_normalizza_il_markup(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("get", text_response(200, "<composition><name>x</name></composition>"))

    result = await comp.get_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, COMPOSITION_ID, EHRID, "xml", "2.6.0"
    )

    assert result["composition"].startswith("<composition>")
    assert "\n" in result["composition"]  # pretty_print
    assert http.calls[0]["params"] == {"format": "XML"}


async def test_get_composition_flat_versione_nuova(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    payload = {"composition": {"vcf_report/category|code": "433"}}
    http.add("get", json_response(200, payload))

    result = await comp.get_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, COMPOSITION_ID, EHRID, "flat", "2.6.0"
    )

    assert result["composition"] == payload
    assert http.calls[0]["params"] == {"format": "FLAT", "ehrId": EHRID}
    assert http.calls[0]["url"].startswith(URL_BASE)


async def test_get_composition_flat_legacy_sveste_il_wrapper(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("get", json_response(200, {"composition": {"a": 1}}))

    result = await comp.get_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, COMPOSITION_ID, EHRID, "flat", "2.4.0"
    )

    assert result["composition"] == {"a": 1}
    assert http.calls[0]["url"] == URL_ECIS + f"composition/{COMPOSITION_ID}"


async def test_get_composition_structured_legacy_sveste_il_wrapper(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("get", json_response(200, {"composition": {"vcf_report": {}}}))

    result = await comp.get_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, COMPOSITION_ID, EHRID,
        "structured", "2.4.0",
    )

    assert result["composition"] == {"vcf_report": {}}
    assert http.calls[0]["url"] == URL_ECIS + f"composition/{COMPOSITION_ID}"


async def test_get_composition_structured_versione_nuova(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    payload = {"composition": {"vcf_report": {"category": [{"|code": "433"}]}}}
    http.add("get", json_response(200, payload))

    result = await comp.get_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, COMPOSITION_ID, EHRID,
        "structured", "2.6.0",
    )

    # dalla 2.5.0 in poi la risposta non ha il wrapper ECIS da svestire
    assert result["composition"] == payload
    assert http.calls[0]["url"].startswith(URL_BASE)


async def test_get_composition_formato_invalido_restituisce_400(monkeypatch, fake_request):
    install_http(monkeypatch, comp)

    with pytest.raises(HTTPException) as exc:
        await comp.get_composition_ehrbase(
            fake_request, "Basic x", URL_BASE, URL_ECIS, COMPOSITION_ID, EHRID,
            "yaml", "2.6.0",
        )

    assert exc.value.status_code == 400


# ---------------------------------------------------------------------------
# GET versioni (versioned_composition)
# ---------------------------------------------------------------------------
async def test_get_compositionv_opzione_1_info(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("get", json_response(200, {"_type": "VERSIONED_COMPOSITION"}))

    result = await comp.get_compositionv_ehrbase(
        fake_request, "Basic x", URL_BASE, COMPOSITION_ID, EHRID, 1, ""
    )

    assert result["composition"] == {"_type": "VERSIONED_COMPOSITION"}
    assert http.calls[0]["url"].endswith(f"ehr/{EHRID}/versioned_composition/{COMPOSITION_ID}")
    assert http.calls[0]["params"] == {}


async def test_get_compositionv_opzione_2_revision_history(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("get", json_response(200, {"_type": "REVISION_HISTORY", "items": []}))

    await comp.get_compositionv_ehrbase(
        fake_request, "Basic x", URL_BASE, COMPOSITION_ID, EHRID, 2, ""
    )

    assert http.calls[0]["url"].endswith(
        f"ehr/{EHRID}/versioned_composition/{COMPOSITION_ID}/revision_history"
    )


async def test_get_compositionv_opzione_3_version_at_time(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("get", json_response(200, {"_type": "ORIGINAL_VERSION"}))

    await comp.get_compositionv_ehrbase(
        fake_request, "Basic x", URL_BASE, COMPOSITION_ID, EHRID, 3, "2024-01-01T00:00:00Z"
    )

    assert http.calls[0]["url"].endswith(
        f"ehr/{EHRID}/versioned_composition/{COMPOSITION_ID}/version"
    )
    assert http.calls[0]["params"] == {"version_at_time": "2024-01-01T00:00:00Z"}


async def test_get_compositionv_opzione_4_version_by_id(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("get", json_response(200, {"_type": "ORIGINAL_VERSION"}))

    await comp.get_compositionv_ehrbase(
        fake_request, "Basic x", URL_BASE, COMPOSITION_ID, EHRID, 4, f"{COMPOSITION_ID}::local::2"
    )

    assert http.calls[0]["url"].endswith(
        f"ehr/{EHRID}/versioned_composition/{COMPOSITION_ID}/version/{COMPOSITION_ID}::local::2"
    )


async def test_get_compositionv_opzione_5_elenco_versioni(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("get", json_response(200, {"results": []}))

    await comp.get_compositionv_ehrbase(
        fake_request, "Basic x", URL_BASE, COMPOSITION_ID, EHRID, 5, ""
    )

    assert http.calls[0]["url"].endswith(
        f"ehr/{EHRID}/versioned_composition/{COMPOSITION_ID}/version"
    )
    assert http.calls[0]["params"] == {}


async def test_get_compositionv_opzione_invalida_restituisce_400(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)

    with pytest.raises(HTTPException) as exc:
        await comp.get_compositionv_ehrbase(
            fake_request, "Basic x", URL_BASE, COMPOSITION_ID, EHRID, 9, ""
        )

    assert exc.value.status_code == 400
    assert http.calls == []


# ---------------------------------------------------------------------------
# DELETE
# ---------------------------------------------------------------------------
async def test_delete_composition_ehrbase(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("delete", text_response(204))

    result = await comp.delete_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, COMPOSITION_VID, EHRID
    )

    assert result["status_code"] == 204
    assert result["composition"]["action"] == (
        f"Deleted composition {COMPOSITION_VID} ehrid {EHRID}"
    )
    assert http.calls[0]["url"].endswith(f"ehr/{EHRID}/composition/{COMPOSITION_VID}")


async def test_delete_composition_errore_upstream_propagato(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("delete", text_response(404, text="not found"))

    with pytest.raises(httpx.HTTPStatusError):
        await comp.delete_composition_ehrbase(
            fake_request, "Basic x", URL_BASE, COMPOSITION_VID, EHRID
        )


# ---------------------------------------------------------------------------
# GET esempio di template
# ---------------------------------------------------------------------------
async def test_get_example_composition_json(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("get", json_response(200, {"composition": {"a": 1}}))

    result = await comp.get_example_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, TEMPLATE_ID, "json", "2.6.0"
    )

    assert result["composition"] == {"composition": {"a": 1}}
    assert http.calls[0]["url"].endswith(
        f"definition/template/adl1.4/{TEMPLATE_ID}/example"
    )
    assert http.calls[0]["params"] == {"format": "JSON"}


async def test_get_example_composition_xml(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("get", text_response(200, XML_COMPOSITION))

    result = await comp.get_example_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, TEMPLATE_ID, "xml", "2.6.0"
    )

    assert "archetype_node_id" in result["composition"]
    assert http.calls[0]["headers"]["Accept"] == "application/xml"


async def test_get_example_composition_flat_versione_nuova(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    payload = {"composition": {"vcf_report/category|code": "433"}}
    http.add("get", json_response(200, payload))

    result = await comp.get_example_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, TEMPLATE_ID, "flat", "2.6.0"
    )

    assert result["composition"] == payload
    assert http.calls[0]["url"].startswith(URL_BASE)
    assert http.calls[0]["params"] == {"format": "FLAT"}


async def test_get_example_composition_structured_legacy_usa_ecis(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("get", json_response(200, {"composition": {"vcf_report": {}}}))

    result = await comp.get_example_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, TEMPLATE_ID, "structured", "2.4.0"
    )

    assert result["composition"] == {"vcf_report": {}}
    assert http.calls[0]["url"] == URL_ECIS + f"template/{TEMPLATE_ID}/example"


async def test_get_example_composition_structured_versione_nuova(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    payload = {"composition": {"vcf_report": {"category": [{"|code": "433"}]}}}
    http.add("get", json_response(200, payload))

    result = await comp.get_example_composition_ehrbase(
        fake_request, "Basic x", URL_BASE, URL_ECIS, TEMPLATE_ID, "structured", "2.6.0"
    )

    assert result["composition"] == payload
    assert http.calls[0]["url"].startswith(URL_BASE)
    assert http.calls[0]["params"] == {"format": "STRUCTURED"}


async def test_get_example_composition_formato_invalido_restituisce_400(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)

    with pytest.raises(HTTPException) as exc:
        await comp.get_example_composition_ehrbase(
            fake_request, "Basic x", URL_BASE, URL_ECIS, TEMPLATE_ID, "yaml", "2.6.0"
        )

    assert exc.value.status_code == 400
    assert http.calls == []


# ---------------------------------------------------------------------------
# POST batch
# ---------------------------------------------------------------------------
async def run_batch(
    fake_request,
    fake_redis,
    compositions,
    *,
    method="sameehrid",
    ehrid="",
    check=False,
    onthefly=False,
    format="json",
    ehrbase_version="2.6.0",
):
    return await comp.post_batch_composition_ehrbase(
        fake_request,
        "Basic x",
        URL_BASE,
        URL_ECIS,
        ehrid,
        TEMPLATE_ID,
        compositions,
        format,
        ehrbase_version,
        check,
        method,
        onthefly,
        fake_redis,
    )


def patch_ehr_layer(monkeypatch, *, existing=None, created=None, sidebar=None):
    """Sostituisce le coroutine del layer EHR/sidebar usate dal batch."""
    calls = {"get": [], "post": [], "sidebar": 0}

    async def fake_get_ehr(request, auth, url_base, ehrid):
        calls["get"].append(ehrid)
        if existing is not None:
            return existing
        raise HTTPException(status_code=404, detail="ehr non trovato")

    async def fake_post_ehr(request, auth, url_base, ehrid):
        calls["post"].append(ehrid)
        if created is not None:
            return created
        return {"status_code": 201, "status": "success", "ehrid": "ehr-nuovo"}

    async def fake_sidebar_ehrs(request, auth, url_base, redis_client):
        calls["sidebar"] += 1
        return sidebar if sidebar is not None else []

    monkeypatch.setattr(comp, "get_ehr_by_ehrid_ehrbase", fake_get_ehr)
    monkeypatch.setattr(comp, "post_ehr_by_ehrid_ehrbase", fake_post_ehr)
    monkeypatch.setattr(comp, "get_sidebar_ehrs_ehrbase", fake_sidebar_ehrs)
    return calls


async def test_post_batch_sameehrid_con_ehr_esistente(monkeypatch, fake_request, fake_redis):
    http = install_http(monkeypatch, comp)
    for i in range(2):
        http.add("post", location_response(f"cid-{i}::local::1"))
    ehr_calls = patch_ehr_layer(monkeypatch, existing={"status_code": 200, "ehrid": EHRID})

    result = await run_batch(
        fake_request, fake_redis, ['{"a": 1}', '{"a": 2}'], ehrid=EHRID
    )

    assert result["composition"]["status"] == "success"
    assert result["compositionids"] == ["cid-0::local::1", "cid-1::local::1"]
    assert result["ehrid"] == EHRID
    # nessun EHR creato: quello passato esiste gia'
    assert ehr_calls["post"] == []
    assert [c["url"] for c in http.calls] == [
        f"{URL_BASE}ehr/{EHRID}/composition",
        f"{URL_BASE}ehr/{EHRID}/composition",
    ]


async def test_post_batch_sameehrid_senza_ehrid_crea_ehr_e_lo_caches(
    monkeypatch, fake_request, fake_redis
):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())
    ehr_calls = patch_ehr_layer(monkeypatch)

    result = await run_batch(fake_request, fake_redis, ['{"a": 1}'])

    assert ehr_calls["post"] == [""]
    assert result["ehrid"] == "ehr-nuovo"
    assert fake_redis.get_list("key_ehrs") == ["ehr-nuovo"]


async def test_post_batch_sameehrid_ehr_inesistente_viene_creato(
    monkeypatch, fake_request, fake_redis
):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())
    ehr_calls = patch_ehr_layer(monkeypatch, created={"status_code": 201, "ehrid": EHRID})

    result = await run_batch(fake_request, fake_redis, ['{"a": 1}'], ehrid=EHRID)

    assert ehr_calls["get"] == [EHRID]
    assert ehr_calls["post"] == [EHRID]
    assert result["ehrid"] == EHRID
    assert fake_redis.get_list("key_ehrs") == [EHRID]


async def test_post_batch_sameehrid_creazione_ehr_fallita_restituisce_errore(
    monkeypatch, fake_request, fake_redis
):
    install_http(monkeypatch, comp)
    patch_ehr_layer(monkeypatch, created={"status_code": 422, "status": "invalid ehr"})

    with pytest.raises(HTTPException) as exc:
        await run_batch(fake_request, fake_redis, ['{"a": 1}'])

    assert exc.value.status_code == 422
    assert "Error creating EHR" in exc.value.detail


async def test_post_batch_sameehrid_ehr_inesistente_e_creazione_fallita(
    monkeypatch, fake_request, fake_redis
):
    install_http(monkeypatch, comp)
    patch_ehr_layer(
        monkeypatch,
        created={"status_code": 403, "status": "forbidden"},
    )

    with pytest.raises(HTTPException) as exc:
        await run_batch(fake_request, fake_redis, ['{"a": 1}'], ehrid=EHRID)

    assert exc.value.status_code == 403


async def test_post_batch_sameehrid_check_tutti_uguali(monkeypatch, fake_request, fake_redis):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response("cid-0::local::1"))
    http.add("post", location_response("cid-1::local::1"))
    patch_ehr_layer(monkeypatch, existing={"status_code": 200, "ehrid": EHRID})

    async def fake_get(request, auth, url_base, url_base_ecis, compositionid, *args):
        return {"composition": {"a": 1}}

    monkeypatch.setattr(comp, "get_composition_ehrbase", fake_get)
    monkeypatch.setattr(comp, "composition_check", lambda *args: None)

    result = await run_batch(
        fake_request, fake_redis, ['{"a": 1}', '{"a": 1}'], ehrid=EHRID, check=True
    )

    assert "Successful" in result["composition"]["check"]
    assert "checkinfo" not in result["composition"]


async def test_post_batch_sameehrid_check_con_discordanze(monkeypatch, fake_request, fake_redis):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response("cid-0::local::1"))
    http.add("post", location_response("cid-1::local::1"))
    patch_ehr_layer(monkeypatch, existing={"status_code": 200, "ehrid": EHRID})

    async def fake_get(request, auth, url_base, url_base_ecis, compositionid, *args):
        return {"composition": {"a": 9}}

    monkeypatch.setattr(comp, "get_composition_ehrbase", fake_get)
    monkeypatch.setattr(comp, "composition_check", lambda *args: "[diff]")

    result = await run_batch(
        fake_request, fake_redis, ['{"a": 1}', '{"a": 2}'], ehrid=EHRID, check=True
    )

    assert result["composition"]["check"].startswith("2 retrieved compositions")
    assert result["composition"]["checkinfo"] == ["cid-0::local::1", "cid-1::local::1"]


async def test_post_batch_ehrid_diversi_usa_ehr_gia_presenti(
    monkeypatch, fake_request, fake_redis
):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response("cid-0::local::1"))
    http.add("post", location_response("cid-1::local::1"))
    ehr_calls = patch_ehr_layer(monkeypatch, sidebar=["e-a", "e-b"])

    result = await run_batch(
        fake_request, fake_redis, ['{"a": 1}', '{"a": 2}'], method="differentehrid"
    )

    assert result["ehrids"] == ["e-a", "e-b"]
    assert result["compositionids"] == ["cid-0::local::1", "cid-1::local::1"]
    assert ehr_calls["sidebar"] == 1
    assert ehr_calls["post"] == []
    assert http.calls[0]["url"].endswith("ehr/e-a/composition")
    assert http.calls[1]["url"].endswith("ehr/e-b/composition")


async def test_post_batch_ehrid_diversi_riusa_gli_ehr_se_non_bastano(
    monkeypatch, fake_request, fake_redis
):
    http = install_http(monkeypatch, comp)
    for i in range(3):
        http.add("post", location_response(f"cid-{i}::local::1"))
    patch_ehr_layer(monkeypatch, sidebar=["e-a"])

    result = await run_batch(
        fake_request,
        fake_redis,
        ['{"a": 1}', '{"a": 2}', '{"a": 3}'],
        method="differentehrid",
    )

    assert result["ehrids"] == ["e-a", "e-a", "e-a"]
    assert len(result["compositionids"]) == 3


async def test_post_batch_ehrid_diversi_onthefly_crea_un_ehr_per_composizione(
    monkeypatch, fake_request, fake_redis
):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response("cid-0::local::1"))
    http.add("post", location_response("cid-1::local::1"))
    ehr_calls = patch_ehr_layer(monkeypatch)

    result = await run_batch(
        fake_request,
        fake_redis,
        ['{"a": 1}', '{"a": 2}'],
        method="differentehrid",
        onthefly=True,
    )

    assert ehr_calls["post"] == ["", ""]
    assert ehr_calls["sidebar"] == 0
    assert result["ehrids"] == ["ehr-nuovo", "ehr-nuovo"]
    assert fake_redis.get_list("key_ehrs") == ["ehr-nuovo", "ehr-nuovo"]


async def test_post_batch_ehrid_diversi_onthefly_creazione_ehr_fallita(
    monkeypatch, fake_request, fake_redis
):
    install_http(monkeypatch, comp)
    patch_ehr_layer(monkeypatch, created={"status_code": 500, "status": "boom"})

    with pytest.raises(HTTPException) as exc:
        await run_batch(
            fake_request,
            fake_redis,
            ['{"a": 1}'],
            method="differentehrid",
            onthefly=True,
        )

    assert exc.value.status_code == 500


async def test_post_batch_ehrid_diversi_check_con_discordanze(
    monkeypatch, fake_request, fake_redis
):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response("cid-0::local::1"))
    patch_ehr_layer(monkeypatch, sidebar=["e-a"])

    async def fake_get(request, auth, url_base, url_base_ecis, compositionid, *args):
        return {"composition": {"a": 9}}

    monkeypatch.setattr(comp, "get_composition_ehrbase", fake_get)
    monkeypatch.setattr(comp, "composition_check", lambda *args: "[diff]")

    result = await run_batch(
        fake_request,
        fake_redis,
        ['{"a": 1}'],
        method="differentehrid",
        check=True,
    )

    assert result["composition"]["checkinfo"] == ["cid-0::local::1"]
    assert "different from posted ones" in result["composition"]["check"]


async def test_post_batch_flat_legacy_usa_ecis(monkeypatch, fake_request, fake_redis):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())
    patch_ehr_layer(monkeypatch, existing={"status_code": 200, "ehrid": EHRID})

    await run_batch(
        fake_request,
        fake_redis,
        [FLAT_COMPOSITION],
        ehrid=EHRID,
        format="flat",
        ehrbase_version="2.4.0",
    )

    assert http.calls[0]["params"] == {
        "format": "FLAT",
        "templateId": TEMPLATE_ID,
        "ehrId": EHRID,
    }


async def test_post_batch_xml_usa_header_e_parametri_xml(monkeypatch, fake_request, fake_redis):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())
    patch_ehr_layer(monkeypatch, existing={"status_code": 200, "ehrid": EHRID})

    await run_batch(
        fake_request, fake_redis, [XML_COMPOSITION], ehrid=EHRID, format="xml"
    )

    assert http.calls[0]["params"] == {"format": "XML"}
    assert http.calls[0]["headers"]["Content-Type"] == "application/xml"


async def test_post_batch_json_versione_legacy_usa_raw(monkeypatch, fake_request, fake_redis):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())
    patch_ehr_layer(monkeypatch, existing={"status_code": 200, "ehrid": EHRID})

    await run_batch(
        fake_request,
        fake_redis,
        [OPENEHR_JSON_COMPOSITION],
        ehrid=EHRID,
        format="json",
        ehrbase_version="2.4.0",
    )

    assert http.calls[0]["params"] == {"format": "RAW"}


async def test_post_batch_structured_versione_nuova(monkeypatch, fake_request, fake_redis):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())
    patch_ehr_layer(monkeypatch, existing={"status_code": 200, "ehrid": EHRID})

    await run_batch(
        fake_request,
        fake_redis,
        [STRUCTURED_COMPOSITION],
        ehrid=EHRID,
        format="structured",
        ehrbase_version="2.6.0",
    )

    assert http.calls[0]["url"].startswith(URL_BASE)
    assert http.calls[0]["params"] == {
        "format": "STRUCTURED",
        "templateId": TEMPLATE_ID,
        "ehrId": EHRID,
    }


async def test_post_batch_structured_versione_legacy_usa_ecis(
    monkeypatch, fake_request, fake_redis
):
    """Dalla 2.5.0 in poi flat/structured viaggiano sull'endpoint openEHR;
    sulle versioni precedenti devono passare da ECIS, come per POST singolo."""
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())
    patch_ehr_layer(monkeypatch, existing={"status_code": 200, "ehrid": EHRID})

    await run_batch(
        fake_request,
        fake_redis,
        [STRUCTURED_COMPOSITION],
        ehrid=EHRID,
        format="structured",
        ehrbase_version="2.4.0",
    )

    assert http.calls[0]["url"] == URL_ECIS + "composition"
    assert http.calls[0]["params"] == {
        "format": "STRUCTURED",
        "templateId": TEMPLATE_ID,
        "ehrId": EHRID,
    }


async def test_post_batch_flat_versione_legacy_usa_ecis(monkeypatch, fake_request, fake_redis):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())
    patch_ehr_layer(monkeypatch, existing={"status_code": 200, "ehrid": EHRID})

    await run_batch(
        fake_request,
        fake_redis,
        [FLAT_COMPOSITION],
        ehrid=EHRID,
        format="flat",
        ehrbase_version="2.4.0",
    )

    assert http.calls[0]["url"] == URL_ECIS + "composition"


async def test_post_batch_sameehrid_ehr_creato_al_volo_corregge_ehrid_param(
    monkeypatch, fake_request, fake_redis
):
    """L'ehrId dei parametri deve seguire l'id creato al volo (ECIS lo legge da li)."""
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())
    patch_ehr_layer(monkeypatch)

    result = await run_batch(
        fake_request,
        fake_redis,
        [FLAT_COMPOSITION],
        format="flat",
        ehrbase_version="2.4.0",
    )

    assert result["ehrid"] == "ehr-nuovo"
    assert http.calls[0]["url"] == URL_ECIS + "composition"
    assert http.calls[0]["params"]["ehrId"] == "ehr-nuovo"


async def test_post_batch_ehrid_diversi_flat_legacy_usa_ecis_per_ogni_ehr(
    monkeypatch, fake_request, fake_redis
):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response("cid-0::local::1"))
    http.add("post", location_response("cid-1::local::1"))
    patch_ehr_layer(monkeypatch, sidebar=["e-a", "e-b"])

    result = await run_batch(
        fake_request,
        fake_redis,
        [FLAT_COMPOSITION, FLAT_COMPOSITION],
        method="differentehrid",
        format="flat",
        ehrbase_version="2.4.0",
    )

    assert [c["url"] for c in http.calls] == [URL_ECIS + "composition"] * 2
    assert [c["params"]["ehrId"] for c in http.calls] == ["e-a", "e-b"]
    assert result["compositionids"] == ["cid-0::local::1", "cid-1::local::1"]


async def test_post_batch_json_legacy_rimane_sull_endpoint_openehr(
    monkeypatch, fake_request, fake_redis
):
    """Solo flat/structured cambiano endpoint sulle versioni vecchie."""
    http = install_http(monkeypatch, comp)
    http.add("post", location_response())
    patch_ehr_layer(monkeypatch, existing={"status_code": 200, "ehrid": EHRID})

    await run_batch(
        fake_request,
        fake_redis,
        [OPENEHR_JSON_COMPOSITION],
        ehrid=EHRID,
        format="json",
        ehrbase_version="2.4.0",
    )

    assert http.calls[0]["url"] == f"{URL_BASE}ehr/{EHRID}/composition"
    assert http.calls[0]["params"] == {"format": "RAW"}


async def test_post_batch_ehrid_diversi_senza_ehr_restituisce_400(
    monkeypatch, fake_request, fake_redis
):
    """Nessun EHR sul server: niente rapporto di riuso, errore pulito (no 500)."""
    http = install_http(monkeypatch, comp)
    patch_ehr_layer(monkeypatch, sidebar=[])

    with pytest.raises(HTTPException) as exc:
        await run_batch(
            fake_request,
            fake_redis,
            ['{"a": 1}'],
            method="differentehrid",
        )

    assert exc.value.status_code == 400
    assert "onthefly" in exc.value.detail
    assert http.calls == []


async def test_post_batch_sameehrid_check_in_xml_confronta_testo(
    monkeypatch, fake_request, fake_redis
):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response("cid-0::local::1"))
    patch_ehr_layer(monkeypatch, existing={"status_code": 200, "ehrid": EHRID})

    seen = {}

    async def fake_get(request, auth, url_base, url_base_ecis, compositionid, *args):
        return {"composition": XML_COMPOSITION}

    def fake_check(posted, retrieved, format):
        seen["retrieved"] = retrieved
        return None

    monkeypatch.setattr(comp, "get_composition_ehrbase", fake_get)
    monkeypatch.setattr(comp, "composition_check", fake_check)

    result = await run_batch(
        fake_request, fake_redis, [XML_COMPOSITION], ehrid=EHRID, check=True, format="xml"
    )

    assert seen["retrieved"] == XML_COMPOSITION
    assert "Successful" in result["composition"]["check"]


async def test_post_batch_ehrid_diversi_check_tutti_uguali(
    monkeypatch, fake_request, fake_redis
):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response("cid-0::local::1"))
    patch_ehr_layer(monkeypatch, sidebar=["e-a"])

    async def fake_get(request, auth, url_base, url_base_ecis, compositionid, *args):
        return {"composition": {"a": 1}}

    monkeypatch.setattr(comp, "get_composition_ehrbase", fake_get)
    monkeypatch.setattr(comp, "composition_check", lambda *args: None)

    result = await run_batch(
        fake_request, fake_redis, ['{"a": 1}'], method="differentehrid", check=True
    )

    assert "Successful" in result["composition"]["check"]
    assert "checkinfo" not in result["composition"]


async def test_post_batch_ehrid_diversi_check_in_xml_confronta_testo(
    monkeypatch, fake_request, fake_redis
):
    http = install_http(monkeypatch, comp)
    http.add("post", location_response("cid-0::local::1"))
    patch_ehr_layer(monkeypatch, sidebar=["e-a"])

    seen = {}

    async def fake_get(request, auth, url_base, url_base_ecis, compositionid, *args):
        return {"composition": XML_COMPOSITION}

    def fake_check(posted, retrieved, format):
        seen["retrieved"] = retrieved
        return ["<name> different"]

    monkeypatch.setattr(comp, "get_composition_ehrbase", fake_get)
    monkeypatch.setattr(comp, "composition_check", fake_check)

    result = await run_batch(
        fake_request,
        fake_redis,
        [XML_COMPOSITION],
        method="differentehrid",
        check=True,
        format="xml",
    )

    assert seen["retrieved"] == XML_COMPOSITION
    assert result["composition"]["checkinfo"] == ["cid-0::local::1"]


async def test_post_batch_formato_invalido_restituisce_400(monkeypatch, fake_request, fake_redis):
    http = install_http(monkeypatch, comp)

    with pytest.raises(HTTPException) as exc:
        await run_batch(fake_request, fake_redis, ['{"a": 1}'], format="yaml")

    assert exc.value.status_code == 400
    assert http.calls == []


# ---------------------------------------------------------------------------
# Item tags (experimental Item Tag API di EHRbase)
# ---------------------------------------------------------------------------
URL_TAGS = "http://ehrbase.test/rest/experimental/tags/"


async def test_composition_tags_get_url_e_headers(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("get", json_response(200, [{"id": "t1", "key": "ccv", "value": "1"}]))

    result = await comp.get_composition_tags_ehrbase(
        fake_request, "Basic x", URL_TAGS, EHRID, COMPOSITION_ID
    )

    assert result["status"] == "success"
    assert result["tags"] == [{"id": "t1", "key": "ccv", "value": "1"}]
    call = http.calls[0]
    assert call["url"] == (
        f"{URL_TAGS}ehr/{EHRID}/composition/{COMPOSITION_ID}/item_tag"
    )
    assert call["headers"]["Accept"] == "application/json"


async def test_composition_tags_put_usa_prefer_rappresentazione(monkeypatch, fake_request):
    http = install_http(monkeypatch, comp)
    http.add("put", json_response(200, [{"id": "t1", "key": "ccv", "value": "2"}]))

    result = await comp.put_composition_tags_ehrbase(
        fake_request, "Basic x", URL_TAGS, EHRID, COMPOSITION_ID,
        '[{"key": "ccv", "value": "2"}]',
    )

    assert result["status"] == "success"
    call = http.calls[0]
    assert call["headers"]["Prefer"] == "return=representation"
    assert call["data"] == '[{"key": "ccv", "value": "2"}]'


async def test_composition_tag_delete_cerca_il_key_e_cancella_per_id(
    monkeypatch, fake_request
):
    """La DELETE di EHRbase vuole gli id nel body: il GET di lookup e' dovuto."""
    http = install_http(monkeypatch, comp)
    http.add(
        "get",
        json_response(
            200,
            [
                {"id": "id-1", "key": "ccv", "value": "1"},
                {"id": "id-2", "key": "altro", "value": "x"},
            ],
        ),
    )
    http.add("delete", json_response(204, None))

    result = await comp.delete_composition_tag_ehrbase(
        fake_request, "Basic x", URL_TAGS, EHRID, COMPOSITION_ID, "ccv"
    )

    assert result["status"] == "success"
    delete_call = http.calls[1]
    assert delete_call["method"] == "delete"
    assert delete_call["data"] == '["id-1"]'


async def test_composition_tag_delete_key_assente_restituisce_404(
    monkeypatch, fake_request
):
    http = install_http(monkeypatch, comp)
    http.add("get", json_response(200, [{"id": "id-2", "key": "altro"}]))

    with pytest.raises(HTTPException) as excinfo:
        await comp.delete_composition_tag_ehrbase(
            fake_request, "Basic x", URL_TAGS, EHRID, COMPOSITION_ID, "ccv"
        )

    assert excinfo.value.status_code == 404
    assert "ccv" in excinfo.value.detail
    assert not [c for c in http.calls if c["method"] == "delete"]


# ---------------------------------------------------------------------------
# ehr_status item tags (stessa experimental Item Tag API di EHRbase)
# ---------------------------------------------------------------------------
from app.backend_ehrbase.ehr import ehr as ehr_module

STATUS_ID = "6dce0cf0-ffa4-405b-86bd-f2b3e594aa57"


async def test_ehrstatus_tags_get_url(monkeypatch, fake_request):
    http = install_http(monkeypatch, ehr_module)
    http.add("get", json_response(200, [{"id": "s1", "key": "k", "value": "v"}]))

    result = await ehr_module.get_ehrstatus_tags_ehrbase(
        fake_request, "Basic x", URL_TAGS, EHRID, STATUS_ID
    )

    assert result["tags"] == [{"id": "s1", "key": "k", "value": "v"}]
    assert http.calls[0]["url"] == (
        f"{URL_TAGS}ehr/{EHRID}/ehr_status/{STATUS_ID}/item_tag"
    )


async def test_ehrstatus_tag_delete_cerca_il_key_e_cancella_per_id(
    monkeypatch, fake_request
):
    http = install_http(monkeypatch, ehr_module)
    http.add("get", json_response(200, [{"id": "s1", "key": "ccv"}]))
    http.add("delete", json_response(204, None))

    result = await ehr_module.delete_ehrstatus_tag_ehrbase(
        fake_request, "Basic x", URL_TAGS, EHRID, STATUS_ID, "ccv"
    )

    assert result["status"] == "success"
    assert http.calls[1]["data"] == '["s1"]'
