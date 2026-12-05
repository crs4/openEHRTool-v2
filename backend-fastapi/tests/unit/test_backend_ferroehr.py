"""Unit test per il layer FerroEHR.

Questi test fissano i comportamenti specifici di FerroEHR che distinguono
il layer da quello EHRbase: la selezione del formato avviene solo via
Accept/Content-Type (niente ?format=), i payload flat/structured richiedono
l'header openehr-template-id, gli id di versione arrivano dall'ETag e le
operazioni non supportate dalla piattaforma rispondono con un 400 chiaro.
"""

from __future__ import annotations

import json
from contextlib import asynccontextmanager

import pytest
import httpx
from fastapi import HTTPException

from app.backend_ehrbase import etag_id
from app.backend_ferroehr.admin import contribution as admin_contribution
from app.backend_ferroehr.admin import ehr as admin_ehr
from app.backend_ferroehr.admin import report as admin_report
from app.backend_ferroehr.admin import marks as admin_marks
from app.backend_ferroehr.admin import dump as admin_dump
from app.backend_ferroehr.admin import template as admin_template
from app.backend_ferroehr.archetype import archetype as archetype_module
from app.backend_ferroehr.composition import composition as composition_module
from app.backend_ferroehr.demographic import demographic as demographic_module
from app.backend_ferroehr.contribution import contribution as contribution_module
from app.backend_ferroehr.ehr import ehr as ehr_module
from app.backend_ferroehr.query import query as query_module
from app.backend_ferroehr.message import message as message_module
from app.backend_ferroehr.status import status as status_module
from app.backend_ferroehr.template import template as template_module
from app.backend_ferroehr.terminology import terminology as terminology_module
from tests.fakes import install_http, json_response, text_response

URL_BASE = "http://ferroehr.test/rest/openehr/v1/"
URL_BASE_EXT = "http://ferroehr.test/rest/extensions/v1/"
EHR_ID = "123e4567-e89b-12d3-a456-426614174000"
COMPOSITION_VID = f"{EHR_ID}::local.ferroehr.org::1"
PARTY_ID = "0c6a65d6-a5b1-4a7a-9d1c-3f2b1a6e7d10"
AUTH = "Basic dGVzdDp0ZXN0"


# ---------------------------------------------------------------------------
# status e capability manifest (flusso di login)
# ---------------------------------------------------------------------------
async def test_get_status_chiede_rest_status(fake_request, monkeypatch):
    http = install_http(monkeypatch, status_module)
    http.add("get", json_response(200, {"server_version": "5.7.1-rc1"}))

    response = await status_module.get_status(
        fake_request, AUTH, "http://ferroehr.test/rest/status"
    )

    assert response.status_code == 200
    assert http.calls[0]["url"] == "http://ferroehr.test/rest/status"


async def test_get_capabilities_usa_options_sull_base(fake_request, monkeypatch):
    calls = []

    class FakeOptionsClient:
        async def options(self, url, headers, timeout):
            calls.append({"url": url, "headers": headers})
            return json_response(
                200, {"solution": "FerroEHR", "solution_version": "5.7.1-rc1"}
            )

    @asynccontextmanager
    async def fake_shared_client(request):
        yield FakeOptionsClient()

    monkeypatch.setattr(status_module, "shared_http_client", fake_shared_client)

    response = await status_module.get_capabilities(fake_request, AUTH, URL_BASE)

    assert response.status_code == 200
    assert response.json()["solution_version"] == "5.7.1-rc1"
    assert calls[0]["url"] == URL_BASE
    assert calls[0]["headers"]["Authorization"] == AUTH


# ---------------------------------------------------------------------------
# EHR: creazione con PUT/POST e If-Match sugli aggiornamenti
# ---------------------------------------------------------------------------
async def test_post_ehr_senza_id_usa_post_e_legge_etag(fake_request, monkeypatch):
    http = install_http(monkeypatch, ehr_module)
    http.add(
        "post",
        json_response(201, {"ehr_id": {"value": EHR_ID}}, headers={"ETag": f'"{EHR_ID}"'}),
    )

    myresp = await ehr_module.post_ehr_by_ehrid_ferroehr(fake_request, AUTH, URL_BASE, "")

    assert http.calls[0]["method"] == "post"
    assert http.calls[0]["url"] == "http://ferroehr.test/rest/openehr/v1/ehr"
    assert myresp["ehrid"] == EHR_ID


async def test_post_ehr_con_id_usa_put_sull_id_scelto(fake_request, monkeypatch):
    http = install_http(monkeypatch, ehr_module)
    http.add("put", json_response(200, {}, headers={"ETag": f'"{EHR_ID}"'}))

    myresp = await ehr_module.post_ehr_by_ehrid_ferroehr(
        fake_request, AUTH, URL_BASE, EHR_ID
    )

    assert http.calls[0]["method"] == "put"
    assert http.calls[0]["url"] == f"http://ferroehr.test/rest/openehr/v1/ehr/{EHR_ID}"
    assert myresp["ehrid"] == EHR_ID


async def test_post_ehr_etag_debole_restituisce_id_pulito(fake_request, monkeypatch):
    """FerroEHR manda ETag deboli (``W/"id"``): l'id non deve portare il W/."""
    http = install_http(monkeypatch, ehr_module)
    http.add(
        "post",
        json_response(201, {}, headers={"ETag": f'W/"{EHR_ID}"'}),
    )

    myresp = await ehr_module.post_ehr_by_ehrid_ferroehr(fake_request, AUTH, URL_BASE, "")

    assert myresp["ehrid"] == EHR_ID


async def test_post_ehr_sid_sns_etag_debole_restituisce_id_pulito(
    fake_request, monkeypatch
):
    http = install_http(monkeypatch, ehr_module)
    http.add("post", json_response(201, {}, headers={"ETag": f'W/"{EHR_ID}"'}))

    myresp = await ehr_module.post_ehr_by_sid_sns_ferroehr(
        fake_request, AUTH, URL_BASE, "", "patient-1", "urn:example:mpi"
    )

    assert myresp["ehrid"] == EHR_ID


async def test_post_ehr_sid_sns_body_porta_archetype_details(fake_request, monkeypatch):
    """FerroEHR rifiuta un EHR_STATUS senza ARCHETYPED: il body deve portarlo."""
    http = install_http(monkeypatch, ehr_module)
    http.add("post", json_response(201, {}, headers={"ETag": f'"{EHR_ID}"'}))

    await ehr_module.post_ehr_by_sid_sns_ferroehr(
        fake_request, AUTH, URL_BASE, "", "patient-1", "urn:example:mpi"
    )

    body = json.loads(http.calls[0]["data"])
    assert (
        body["archetype_details"]["archetype_id"]["value"]
        == "openEHR-EHR-EHR_STATUS.generic.v1"
    )
    assert body["archetype_details"]["rm_version"] == "1.1.0"
    assert body["subject"]["external_ref"]["namespace"] == "urn:example:mpi"


def test_etag_id_scambia_tag_debole_con_id():
    response = httpx.Response(201, headers={"ETag": f'W/"{EHR_ID}"'})
    assert etag_id(response) == EHR_ID


def test_etag_id_lascia_invariato_il_tag_forte():
    response = httpx.Response(201, headers={"ETag": f'"{EHR_ID}"'})
    assert etag_id(response) == EHR_ID


def test_etag_id_senza_header_restituisce_500():
    response = httpx.Response(201)
    with pytest.raises(HTTPException) as exc:
        etag_id(response)
    assert exc.value.status_code == 500


async def test_put_ehrstatus_invia_if_match(fake_request, monkeypatch):
    http = install_http(monkeypatch, ehr_module)
    http.add("put", json_response(200, {}))
    versioned_id = f"{EHR_ID}::local.ferroehr.org::2"

    await ehr_module.put_ehrstatus_ferroehr(
        fake_request, AUTH, URL_BASE, "{}", EHR_ID, versioned_id
    )

    assert http.calls[0]["headers"]["If-Match"] == versioned_id


async def test_get_directory_seleziona_il_formato_con_accept(fake_request, monkeypatch):
    http = install_http(monkeypatch, ehr_module)
    http.add("get", text_response(200, "<folder/>"))

    myresp = await ehr_module.get_directory_ferroehr(
        fake_request, AUTH, URL_BASE, EHR_ID, "", "", 1, "xml"
    )

    assert http.calls[0]["headers"]["accept"] == "application/xml"
    assert "xml" in myresp


async def test_get_directory_204_dopo_cancellazione_logica(
    fake_request, monkeypatch
):
    # FerroEHR risponde 204 No Content quando la directory è stata eliminata
    http = install_http(monkeypatch, ehr_module)
    http.add("get", httpx.Response(204))

    myresp = await ehr_module.get_directory_ferroehr(
        fake_request, AUTH, URL_BASE, EHR_ID, "", "", 1, "json"
    )

    assert myresp["status_code"] == 204
    assert myresp["status"] == "success"
    assert myresp["json"] is None


async def test_get_directory_formato_non_valido_restituisce_400(
    fake_request, monkeypatch
):
    with pytest.raises(HTTPException) as exc:
        await ehr_module.get_directory_ferroehr(
            fake_request, AUTH, URL_BASE, EHR_ID, "", "", 1, "yaml"
        )
    assert exc.value.status_code == 400


# ---------------------------------------------------------------------------
# template: lista, singola rappresentazione e upload OPT-XML
# ---------------------------------------------------------------------------
async def test_get_templates_avvolge_il_payload_in_template(
    fake_request, monkeypatch
):
    http = install_http(monkeypatch, template_module)
    http.add("get", json_response(200, [{"templateId": "t1"}]))

    myresp = await template_module.get_templates_ferroehr(fake_request, AUTH, URL_BASE)

    assert http.calls[0]["headers"]["Accept"] == "application/json"
    assert myresp["template"] == [{"templateId": "t1"}]


async def test_get_template_webtemplate_usa_accept_dedicato(fake_request, monkeypatch):
    http = install_http(monkeypatch, template_module)
    http.add("get", json_response(200, {"templateId": "t1"}))

    await template_module.get_template_ferroehr(
        fake_request, AUTH, URL_BASE, "", "t1", "webtemplate", ""
    )

    assert http.calls[0]["headers"]["Accept"] == "application/openehr.wt+json"
    assert http.calls[0]["url"].endswith("/definition/template/adl1.4/t1")


async def test_post_template_carica_opt_xml(fake_request, monkeypatch):
    http = install_http(monkeypatch, template_module)
    http.add("post", json_response(201, {}))

    await template_module.post_template_ferroehr(fake_request, AUTH, URL_BASE, "<opt/>")

    assert http.calls[0]["headers"]["Content-Type"] == "application/xml"


# ---------------------------------------------------------------------------
# template ADL2: generazione scelta dall'utente, mai dedotta dal contenuto
# ---------------------------------------------------------------------------
async def test_get_templates_adl2_punta_all_endpoint_adl2(
    fake_request, monkeypatch
):
    http = install_http(monkeypatch, template_module)
    http.add("get", json_response(200, [{"templateId": "t2"}]))

    myresp = await template_module.get_templates_adl2_ferroehr(
        fake_request, AUTH, URL_BASE
    )

    assert http.calls[0]["url"].endswith("/definition/template/adl2")
    assert http.calls[0]["headers"]["Accept"] == "application/json"
    assert myresp["template"] == [{"templateId": "t2"}]


async def test_get_template_adl2_source_usa_accept_text_plain(
    fake_request, monkeypatch
):
    http = install_http(monkeypatch, template_module)
    http.add("get", text_response(200, "template t2\narchetype_id: openEHR-EHR-COMPOSITION.x.v1"))

    myresp = await template_module.get_template_adl2_ferroehr(
        fake_request, AUTH, URL_BASE, "", "t2", "adl2source", ""
    )

    assert http.calls[0]["url"].endswith("/definition/template/adl2/t2")
    assert http.calls[0]["headers"]["Accept"] == "text/plain"
    assert myresp["template"].startswith("template t2")


async def test_get_template_adl2_optjson_usa_accept_json(fake_request, monkeypatch):
    http = install_http(monkeypatch, template_module)
    http.add("get", json_response(200, {"templateId": "t2"}))

    myresp = await template_module.get_template_adl2_ferroehr(
        fake_request, AUTH, URL_BASE, "", "t2", "adl2optjson", ""
    )

    assert http.calls[0]["headers"]["Accept"] == "application/json"
    assert myresp["template"] == {"templateId": "t2"}


async def test_get_template_adl2_formato_opt_non_ammesso(fake_request, monkeypatch):
    install_http(monkeypatch, template_module)

    with pytest.raises(HTTPException) as exc:
        await template_module.get_template_adl2_ferroehr(
            fake_request, AUTH, URL_BASE, "", "t2", "opt", ""
        )
    assert exc.value.status_code == 400
    assert "adl2source" in exc.value.detail


async def test_post_template_adl2_invia_sorgente_text_plain(fake_request, monkeypatch):
    http = install_http(monkeypatch, template_module)
    http.add("post", json_response(201, {}))

    await template_module.post_template_adl2_ferroehr(
        fake_request, AUTH, URL_BASE, "template t2\n"
    )

    assert http.calls[0]["url"].endswith("/definition/template/adl2")
    assert http.calls[0]["headers"]["Content-Type"] == "text/plain"
    # senza Prefer il 400 di FerroEHR non elenca i path falliti
    assert http.calls[0]["headers"]["Prefer"] == "return=representation"


# ---------------------------------------------------------------------------
# query AQL: parametri nominati uno per chiave, query_type in PUT
# ---------------------------------------------------------------------------
def test_parse_queryparams_converte_interi_e_ripulisce_spazi():
    assert query_module._parse_queryparams(" $id = 12 , name = Mario ") == {
        "$id": 12,
        "name": "Mario",
    }


def test_parse_queryparams_senza_uguale_restituisce_400():
    with pytest.raises(HTTPException) as exc:
        query_module._parse_queryparams("malfatto")
    assert exc.value.status_code == 400


async def test_run_query_get_invia_ogni_parametro_come_chiave(fake_request, monkeypatch):
    http = install_http(monkeypatch, query_module)
    http.add("get", json_response(200, {"result": []}))

    await query_module.run_query_get_ferroehr(
        fake_request, AUTH, URL_BASE, "SELECT e FROM EHR e", 10, 5, "$id=7,name=x"
    )

    params = http.calls[0]["params"]
    assert params == {"q": "SELECT e FROM EHR e", "fetch": 10, "offset": 5, "$id": 7, "name": "x"}


async def test_run_query_post_usa_query_parameters(fake_request, monkeypatch):
    http = install_http(monkeypatch, query_module)
    http.add("post", json_response(200, {"result": []}))

    await query_module.run_query_post_ferroehr(
        fake_request, AUTH, URL_BASE, "SELECT e FROM EHR e", None, None, "$id=7"
    )

    body = json.loads(http.calls[0]["data"])
    assert body["q"] == "SELECT e FROM EHR e"
    assert body["query_parameters"] == {"$id": 7}
    assert "fetch" not in body and "offset" not in body


async def test_put_query_passa_query_type(fake_request, monkeypatch):
    http = install_http(monkeypatch, query_module)
    http.add("put", json_response(201, {}))

    await query_module.put_query_ferroehr(
        fake_request, AUTH, URL_BASE, "SELECT e FROM EHR e", "ns::q", "", "AQL"
    )

    assert http.calls[0]["params"] == {"query_type": "AQL"}
    assert http.calls[0]["url"].endswith("/definition/query/ns::q")


async def test_get_queries_accetta_array_e_wrapper_versions(fake_request, monkeypatch):
    http = install_http(monkeypatch, query_module)
    http.add(
        "get",
        json_response(200, {"versions": [{"name": "ns::q", "version": "1.0.0"}]}),
    )

    myresp = await query_module.get_queries_ferroehr(fake_request, AUTH, URL_BASE)

    assert myresp["query"]["queries"] == ["ns::q"]
    assert myresp["query"]["nametoversions"] == {"ns::q": ["1.0.0"]}


# ---------------------------------------------------------------------------
# composition: content negotiation, openehr-template-id, ETag
# ---------------------------------------------------------------------------
async def test_post_composition_flat_richiede_template_id(fake_request, monkeypatch):
    with pytest.raises(HTTPException) as exc:
        await composition_module.post_composition_ferroehr(
            fake_request, AUTH, URL_BASE, "", EHR_ID, "", "{}", "flat", "", False
        )
    assert exc.value.status_code == 400
    assert "templateid is required" in exc.value.detail


async def test_post_composition_flat_invia_openehr_template_id(
    fake_request, monkeypatch
):
    http = install_http(monkeypatch, composition_module)
    http.add(
        "post",
        json_response(
            201,
            {},
            headers={"Location": f"{URL_BASE}ehr/{EHR_ID}/composition/{EHR_ID}::local::1"},
        ),
    )

    myresp = await composition_module.post_composition_ferroehr(
        fake_request, AUTH, URL_BASE, "", EHR_ID, "tpl", "{}", "flat", "", False
    )

    headers = http.calls[0]["headers"]
    assert headers["Content-Type"] == "application/openehr.wt.flat+json"
    assert headers["openehr-template-id"] == "tpl"
    assert myresp["compositionid"] == f"{EHR_ID}::local::1"


async def test_post_composition_senza_location_usa_etag(fake_request, monkeypatch):
    http = install_http(monkeypatch, composition_module)
    http.add("post", json_response(201, {}, headers={"ETag": f'"{COMPOSITION_VID}"'}))

    myresp = await composition_module.post_composition_ferroehr(
        fake_request, AUTH, URL_BASE, "", EHR_ID, "", "{}", "json", "", False
    )

    assert myresp["compositionid"] == COMPOSITION_VID


async def test_put_composition_url_uuid_nudo_e_if_match(fake_request, monkeypatch):
    http = install_http(monkeypatch, composition_module)
    http.add("put", json_response(200, {}, headers={"ETag": f'"{COMPOSITION_VID}"'}))

    myresp = await composition_module.put_composition_ferroehr(
        fake_request,
        AUTH,
        URL_BASE,
        "",
        EHR_ID,
        "",
        "{}",
        "json",
        "",
        False,
        COMPOSITION_VID,
    )

    assert http.calls[0]["url"] == (
        f"http://ferroehr.test/rest/openehr/v1/ehr/{EHR_ID}/composition/{EHR_ID}"
    )
    assert http.calls[0]["headers"]["If-Match"] == COMPOSITION_VID
    assert myresp["compositionvid"] == COMPOSITION_VID


async def test_delete_composition_usa_il_version_uid_completo(fake_request, monkeypatch):
    http = install_http(monkeypatch, composition_module)
    http.add("delete", json_response(204))

    await composition_module.delete_composition_ferroehr(
        fake_request, AUTH, URL_BASE, COMPOSITION_VID, EHR_ID
    )

    assert http.calls[0]["url"].endswith(f"/composition/{COMPOSITION_VID}")


# ---------------------------------------------------------------------------
# contribution: solo JSON, id da Location o ETag
# ---------------------------------------------------------------------------
async def test_post_contribution_xml_restituisce_400(fake_request, monkeypatch):
    with pytest.raises(HTTPException) as exc:
        await contribution_module.post_contribution_ferroehr(
            fake_request, AUTH, URL_BASE, EHR_ID, "<contribution/>", "xml"
        )
    assert exc.value.status_code == 400
    assert "JSON contributions only" in exc.value.detail


async def test_post_contribution_legge_id_da_location(fake_request, monkeypatch):
    http = install_http(monkeypatch, contribution_module)
    http.add(
        "post",
        json_response(201, {}, headers={"Location": f"{URL_BASE}ehr/{EHR_ID}/contribution/c1"}),
    )

    myresp = await contribution_module.post_contribution_ferroehr(
        fake_request, AUTH, URL_BASE, EHR_ID, "{}", "json"
    )

    assert myresp["contributionid"] == "c1"


async def test_get_contribution_xml_restituisce_400(fake_request, monkeypatch):
    with pytest.raises(HTTPException) as exc:
        await contribution_module.get_contribution_ferroehr(
            fake_request, AUTH, URL_BASE, "c1", EHR_ID, "xml"
        )
    assert exc.value.status_code == 400


# ---------------------------------------------------------------------------
# operazioni admin non supportate da FerroEHR
# ---------------------------------------------------------------------------
async def test_put_contribution_admin_non_supportato(fake_request):
    with pytest.raises(HTTPException) as exc:
        await admin_contribution.put_contribution_admin_ferroehr(
            fake_request, AUTH, "", "c1", EHR_ID, "{}", "json"
        )
    assert exc.value.status_code == 400
    assert "not supported on FerroEHR" in exc.value.detail


async def test_delete_directory_admin_non_supportato(fake_request):
    with pytest.raises(HTTPException) as exc:
        await admin_ehr.delete_directory_admin_ferroehr(
            fake_request, AUTH, "", EHR_ID, "d1"
        )
    assert exc.value.status_code == 400


# ---------------------------------------------------------------------------
# sostituzione di un template: FerroEHR non ha una PUT, solo delete + upload
# ---------------------------------------------------------------------------
async def test_put_template_admin_sostituisce_con_delete_piu_upload(
    fake_request, monkeypatch
):
    """Il template in vigore viene rimosso dall'admin API e ricaricato."""
    http = install_http(monkeypatch, admin_template)
    http.add("get", text_response(200, "<template>vecchio</template>"))
    http.add("delete", json_response(204))
    http.add("post", text_response(201, ""))

    myresp = await admin_template.put_template_admin_ferroehr(
        fake_request,
        AUTH,
        URL_BASE,
        URL_BASE_EXT + "admin/",
        "tpl1",
        "<template>nuovo</template>",
    )

    assert myresp["status"] == "success"
    assert [call["method"] for call in http.calls] == ["get", "delete", "post"]
    assert http.calls[0]["url"] == f"{URL_BASE}definition/template/adl1.4/tpl1"
    assert http.calls[0]["headers"]["Accept"] == "application/xml"
    assert http.calls[1]["url"] == f"{URL_BASE_EXT}admin/template/tpl1"
    assert http.calls[2]["url"] == f"{URL_BASE}definition/template/adl1.4"
    assert http.calls[2]["data"] == "<template>nuovo</template>"
    assert "immutable" in myresp["note"]


async def test_put_template_admin_409_non_cancella_niente(fake_request, monkeypatch):
    """Con composizioni ancora legate al template la delete è 409 e nulla viene rimosso."""
    http = install_http(monkeypatch, admin_template)
    http.add("get", text_response(200, "<template>vecchio</template>"))
    http.fail("delete", 409, "HTTP Error: a committed version still references it")

    with pytest.raises(HTTPException) as exc:
        await admin_template.put_template_admin_ferroehr(
            fake_request,
            AUTH,
            URL_BASE,
            URL_BASE_EXT + "admin/",
            "tpl1",
            "<template>nuovo</template>",
        )

    assert exc.value.status_code == 409
    assert "a committed version still references it" in exc.value.detail
    assert "compositions committed against 'tpl1'" in exc.value.detail
    assert [call["method"] for call in http.calls] == ["get", "delete"]


async def test_put_template_admin_ripristina_la_versione_precedente_se_il_nuovo_viene_rifiutato(
    fake_request, monkeypatch
):
    """La delete è irreversibile: un upload rifiutato deve rimettere la sorgente vecchia."""
    http = install_http(monkeypatch, admin_template)
    http.add("get", text_response(200, "<template>vecchio</template>"))
    http.add("delete", json_response(204))
    http.fail("post", 400, "HTTP Error: invalid template: no archetype found")
    http.add("post", text_response(201, ""))

    with pytest.raises(HTTPException) as exc:
        await admin_template.put_template_admin_ferroehr(
            fake_request,
            AUTH,
            URL_BASE,
            URL_BASE_EXT + "admin/",
            "tpl1",
            "<template>nuovo</template>",
        )

    assert exc.value.status_code == 400
    assert "The new template was rejected" in exc.value.detail
    assert "left on its previous version" in exc.value.detail
    assert http.calls[-1]["data"] == "<template>vecchio</template>"


async def test_put_template_admin_404_se_il_template_non_esiste(fake_request, monkeypatch):
    http = install_http(monkeypatch, admin_template)
    http.fail("get", 404, "HTTP Error: template tpl1")

    with pytest.raises(HTTPException) as exc:
        await admin_template.put_template_admin_ferroehr(
            fake_request, AUTH, URL_BASE, URL_BASE_EXT + "admin/", "tpl1", "<opt/>"
        )

    assert exc.value.status_code == 404
    assert "upload it instead of updating it" in exc.value.detail
    assert [call["method"] for call in http.calls] == ["get"]


async def test_put_template_admin_405_con_admin_api_spenta(fake_request, monkeypatch):
    """FerroEHR risponde 405 a ogni rotta admin quando api.admin è false."""
    http = install_http(monkeypatch, admin_template)
    http.add("get", text_response(200, "<template>vecchio</template>"))
    http.fail("delete", 405, "HTTP Error: the request method is not allowed on this resource")

    with pytest.raises(HTTPException) as exc:
        await admin_template.put_template_admin_ferroehr(
            fake_request, AUTH, URL_BASE, URL_BASE_EXT + "admin/", "tpl1", "<opt/>"
        )

    assert exc.value.status_code == 405
    assert "FERROEHR__API__ADMIN" in exc.value.detail


async def test_delete_templates_admin_non_supportato(fake_request):
    with pytest.raises(HTTPException) as exc:
        await admin_template.delete_templates_admin_ferroehr(fake_request, AUTH, "")
    assert exc.value.status_code == 400


async def test_delete_ehr_admin_usa_admin_sotto_openehr(fake_request, monkeypatch):
    http = install_http(monkeypatch, admin_ehr)
    http.add("delete", json_response(204))

    await admin_ehr.delete_ehr_admin_ferroehr(
        fake_request, AUTH, URL_BASE + "admin/", EHR_ID
    )

    assert http.calls[0]["url"] == f"{URL_BASE}admin/ehr/{EHR_ID}"


async def test_update_ehr_admin_usa_admin_sotto_openehr(fake_request, monkeypatch):
    http = install_http(monkeypatch, admin_ehr)
    http.add("put", json_response(200, {"updated": 0}))

    result = await admin_ehr.update_ehr_admin_ferroehr(
        fake_request, AUTH, URL_BASE + "admin/", EHR_ID
    )

    assert result["status"] == "success"
    assert result["ehr"] == {"updated": 0}
    assert http.calls[0]["url"] == f"{URL_BASE}admin/ehr/{EHR_ID}"


# ---------------------------------------------------------------------------
# demographic: dominio FerroEHR-only, update con If-Match, id uid-based
# ---------------------------------------------------------------------------
async def test_create_party_posta_su_demographic_e_legge_id_da_etag(
    fake_request, monkeypatch
):
    http = install_http(monkeypatch, demographic_module)
    http.add(
        "post",
        json_response(
            201,
            {"name": [{"given_name": "Mario"}]},
            headers={"ETag": f'"{PARTY_ID}"'},
        ),
    )

    myresp = await demographic_module.create_party_ferroehr(
        fake_request, AUTH, URL_BASE, "person", '{"name": []}'
    )

    call = http.calls[0]
    assert call["url"].endswith("/demographic/person")
    assert call["headers"]["Prefer"] == "return=representation"
    assert call["headers"]["Content-Type"] == "application/json"
    assert myresp["partyid"] == PARTY_ID


async def test_create_party_etag_debole_non_lascia_w_sull_id(
    fake_request, monkeypatch
):
    """FerroEHR answers a create with a weak validator: W/"01a23798-…".

    Reading the header by hand left ``W/01a23798-…`` as the party id, and the
    next request then carried an id the server refuses.
    """
    http = install_http(monkeypatch, demographic_module)
    versioned_id = "01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1"
    http.add(
        "post",
        json_response(
            201, {"name": []}, headers={"ETag": f'W/"{versioned_id}"'}
        ),
    )

    myresp = await demographic_module.create_party_ferroehr(
        fake_request, AUTH, URL_BASE, "person", '{"name": []}'
    )

    assert myresp["partyid"] == versioned_id


async def test_create_party_senza_etag_legge_l_id_da_location(
    fake_request, monkeypatch
):
    """The Location of a party ends in demographic/{kind}/{id}: the kind is a
    path segment, not part of the id."""
    http = install_http(monkeypatch, demographic_module)
    versioned_id = "01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1"
    http.add(
        "post",
        json_response(
            201,
            {"name": []},
            headers={
                "Location": f"/ferroehr/rest/openehr/v1/demographic/agent/{versioned_id}"
            },
        ),
    )

    myresp = await demographic_module.create_party_ferroehr(
        fake_request, AUTH, URL_BASE, "agent", '{"name": []}'
    )

    assert myresp["partyid"] == versioned_id


async def test_get_party_punta_a_demographic_persona(fake_request, monkeypatch):
    http = install_http(monkeypatch, demographic_module)
    http.add("get", json_response(200, {"name": []}))

    myresp = await demographic_module.get_party_ferroehr(
        fake_request, AUTH, URL_BASE, "person", PARTY_ID
    )

    assert http.calls[0]["url"].endswith(f"/demographic/person/{PARTY_ID}")
    assert myresp["party"]["name"] == []


async def test_put_party_usa_if_match_con_la_versione(fake_request, monkeypatch):
    http = install_http(monkeypatch, demographic_module)
    http.add(
        "put",
        json_response(200, {"name": []}, headers={"ETag": f'"{PARTY_ID}:::2"'}),
    )

    myresp = await demographic_module.put_party_ferroehr(
        fake_request,
        AUTH,
        URL_BASE,
        "organisation",
        PARTY_ID,
        '{"name": []}',
        f"{PARTY_ID}:::1",
    )

    call = http.calls[0]
    assert call["url"].endswith(f"/demographic/organisation/{PARTY_ID}")
    assert call["headers"]["If-Match"] == f"{PARTY_ID}:::1"
    assert myresp["partyid"] == f"{PARTY_ID}:::2"


async def test_put_party_senza_versione_non_manda_if_match(fake_request, monkeypatch):
    http = install_http(monkeypatch, demographic_module)
    http.add("put", json_response(200, {"name": []}))

    await demographic_module.put_party_ferroehr(
        fake_request, AUTH, URL_BASE, "role", PARTY_ID, "{}", ""
    )

    assert "If-Match" not in http.calls[0]["headers"]


async def test_delete_party_usa_delete_sul_party(fake_request, monkeypatch):
    http = install_http(monkeypatch, demographic_module)
    http.add("delete", json_response(200, {"name": []}))

    myresp = await demographic_module.delete_party_ferroehr(
        fake_request, AUTH, URL_BASE, "group", PARTY_ID
    )

    assert http.calls[0]["method"] == "delete"
    assert http.calls[0]["url"].endswith(f"/demographic/group/{PARTY_ID}")
    assert myresp["status"] == "success"


async def test_delete_party_204_non_cerca_un_corpo(fake_request, monkeypatch):
    """FerroEHR answers a delete with 204 No Content.

    Reading that empty body as JSON raised an error, so the route reported a
    server failure for a delete the server had actually carried out.
    """
    http = install_http(monkeypatch, demographic_module)
    http.add("delete", text_response(204))

    myresp = await demographic_module.delete_party_ferroehr(
        fake_request, AUTH, URL_BASE, "agent", PARTY_ID
    )

    assert myresp["status"] == "success"
    assert "party" not in myresp


async def test_delete_tag_party_204_lascia_i_tag_vuoti(fake_request, monkeypatch):
    http = install_http(monkeypatch, demographic_module)
    http.add("delete", text_response(204))

    myresp = await demographic_module.delete_party_tag_ferroehr(
        fake_request, AUTH, URL_BASE, "person", PARTY_ID, "ccv"
    )

    assert myresp["status"] == "success"
    assert myresp["tags"] == {}


async def test_tags_party_get_put_delete(fake_request, monkeypatch):
    http = install_http(monkeypatch, demographic_module)
    http.add("get", json_response(200, {"tags": {"ccv": "1"}}))
    http.add("put", json_response(200, {"tags": {"ccv": "2"}}))
    http.add("delete", json_response(200, {"tags": {}}))

    await demographic_module.get_party_tags_ferroehr(
        fake_request, AUTH, URL_BASE, "person", PARTY_ID
    )
    await demographic_module.put_party_tags_ferroehr(
        fake_request, AUTH, URL_BASE, "person", PARTY_ID, '{"ccv": "2"}'
    )
    await demographic_module.delete_party_tag_ferroehr(
        fake_request, AUTH, URL_BASE, "person", PARTY_ID, "ccv"
    )

    urls = [c["url"] for c in http.calls]
    assert urls[0].endswith(f"/demographic/person/{PARTY_ID}/tags")
    assert http.calls[1]["method"] == "put"
    assert urls[2].endswith(f"/demographic/person/{PARTY_ID}/tags/ccv")


@pytest.mark.parametrize(
    "option,data,suffix,params",
    [
        (1, "", "", None),
        (2, "", "/revision_history", None),
        (3, "2024-01-01T00:00:00Z", "/version", {"version_at_time": "2024-01-01T00:00:00Z"}),
        (4, f"{PARTY_ID}:::1", f"/version/{PARTY_ID}:::1", None),
        (5, "", "/version", None),
    ],
)
async def test_versioned_party_opzioni(
    fake_request, monkeypatch, option, data, suffix, params
):
    http = install_http(monkeypatch, demographic_module)
    http.add("get", json_response(200, {"uid": PARTY_ID}))

    await demographic_module.get_versioned_party_ferroehr(
        fake_request, AUTH, URL_BASE, PARTY_ID, option, data
    )

    call = http.calls[0]
    assert call["url"].endswith(f"/demographic/versioned_party/{PARTY_ID}{suffix}")
    assert call["params"] == params


async def test_versioned_party_opzione_invalida_restituisce_400(
    fake_request, monkeypatch
):
    install_http(monkeypatch, demographic_module)

    with pytest.raises(HTTPException) as exc:
        await demographic_module.get_versioned_party_ferroehr(
            fake_request, AUTH, URL_BASE, PARTY_ID, 0, ""
        )
    assert exc.value.status_code == 400


# ---------------------------------------------------------------------------
# example composition ADL2 + item tags di composizione (FerroEHR only)
# ---------------------------------------------------------------------------
async def test_example_composition_adl14_punta_ad_adl14(fake_request, monkeypatch):
    http = install_http(monkeypatch, composition_module)
    http.add("get", json_response(200, {"composition": {}}))

    await composition_module.get_example_composition_ferroehr(
        fake_request, AUTH, URL_BASE, "", "t1", "flat", ""
    )

    assert http.calls[0]["url"].endswith("/definition/template/adl1.4/t1/example")


async def test_example_composition_adl2_punta_ad_adl2(fake_request, monkeypatch):
    http = install_http(monkeypatch, composition_module)
    http.add("get", json_response(200, {"composition": {}}))

    myresp = await composition_module.get_example_composition_adl2_ferroehr(
        fake_request, AUTH, URL_BASE, "t2", "flat"
    )

    assert http.calls[0]["url"].endswith("/definition/template/adl2/t2/example")
    assert myresp["status"] == "success"


async def test_get_composition_flat_passa_openehr_template_id(fake_request, monkeypatch):
    """FLAT/STRUCTURED hanno bisogno del template id nell'header dedicato."""
    http = install_http(monkeypatch, composition_module)
    http.add("get", json_response(200, {"composition": {"a": 1}}))

    myresp = await composition_module.get_composition_ferroehr(
        fake_request,
        AUTH,
        URL_BASE,
        "",
        EHR_ID,
        EHR_ID,
        "flat",
        "",
        "openEHR-EHR-COMPOSITION.t_e_prescription.v1.0.0",
    )

    assert http.calls[0]["headers"]["openehr-template-id"] == (
        "openEHR-EHR-COMPOSITION.t_e_prescription.v1.0.0"
    )
    assert myresp["composition"] == {"composition": {"a": 1}}


async def test_get_composition_flat_senza_template_id_restituisce_400(
    fake_request, monkeypatch
):
    install_http(monkeypatch, composition_module)

    with pytest.raises(HTTPException) as exc:
        await composition_module.get_composition_ferroehr(
            fake_request, AUTH, URL_BASE, "", EHR_ID, EHR_ID, "flat", "", ""
        )

    assert exc.value.status_code == 400
    assert "templateid is required for flat" in exc.value.detail


async def test_get_composition_json_non_richiede_il_template_id(fake_request, monkeypatch):
    http = install_http(monkeypatch, composition_module)
    http.add("get", json_response(200, {"composition": {}}))

    await composition_module.get_composition_ferroehr(
        fake_request, AUTH, URL_BASE, "", EHR_ID, EHR_ID, "json", "", ""
    )

    assert "openehr-template-id" not in http.calls[0]["headers"]


async def test_composition_tags_get_put_delete(fake_request, monkeypatch):
    http = install_http(monkeypatch, composition_module)
    http.add("get", json_response(200, {"tags": {"ccv": "1"}}))
    http.add("put", json_response(200, {"tags": {"ccv": "2"}}))
    http.add("delete", json_response(200, {}))

    await composition_module.get_composition_tags_ferroehr(
        fake_request, AUTH, URL_BASE, EHR_ID, EHR_ID
    )
    await composition_module.put_composition_tags_ferroehr(
        fake_request, AUTH, URL_BASE, EHR_ID, EHR_ID, '{"ccv": "2"}'
    )
    await composition_module.delete_composition_tag_ferroehr(
        fake_request, AUTH, URL_BASE, EHR_ID, EHR_ID, "ccv"
    )

    base = f"/ehr/{EHR_ID}/composition/{EHR_ID}/tags"
    assert http.calls[0]["url"].endswith(base)
    assert http.calls[1]["method"] == "put"
    assert http.calls[1]["headers"]["Content-Type"] == "application/json"
    assert http.calls[2]["url"].endswith(f"{base}/ccv")


# ---------------------------------------------------------------------------
# contribution list (estensione FerroEHR)
# ---------------------------------------------------------------------------
async def test_get_contributions_puntalla_lista_paginata(fake_request, monkeypatch):
    http = install_http(monkeypatch, contribution_module)
    http.add("get", json_response(200, {"contributions": []}))

    myresp = await contribution_module.get_contributions_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, EHR_ID, 10, 5
    )

    assert http.calls[0]["url"].endswith(f"/ehr/{EHR_ID}/contribution")
    assert http.calls[0]["params"] == {"offset": 10, "fetch": 5}
    assert myresp["status"] == "success"


async def test_get_contribzioni_omette_i_param_non_forniti(fake_request, monkeypatch):
    http = install_http(monkeypatch, contribution_module)
    http.add("get", json_response(200, {"contributions": []}))

    await contribution_module.get_contributions_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, EHR_ID, None, None
    )

    assert http.calls[0]["params"] == {}


# ---------------------------------------------------------------------------
# archetypes (estensione FerroEHR, ADL1.4 e ADL2)
# ---------------------------------------------------------------------------
async def test_archetype_adl14_list_url_e_paginazione(fake_request, monkeypatch):
    http = install_http(monkeypatch, archetype_module)
    http.add("get", json_response(200, ["openEHR-EHR-CLUSTER.x.v1.0.0"]))

    myresp = await archetype_module.get_archetypes_adl14_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, 0, 20
    )

    assert http.calls[0]["url"].endswith("/definition/archetype/adl1.4")
    assert http.calls[0]["params"] == {"offset": 0, "fetch": 20}
    assert myresp["status"] == "success"


async def test_archetype_adl14_post_accetta_json_e_legge_l_id(fake_request, monkeypatch):
    """The id comes back as application/json: asking for text/plain is refused
    with 406 after the archetype was already stored, which reads as a failure
    for a save that worked."""
    http = install_http(monkeypatch, archetype_module)
    http.add("post", text_response(201, '"openEHR-EHR-CLUSTER.x.v1.0.0"'))

    myresp = await archetype_module.post_archetype_adl14_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, "archetype foo"
    )

    call = http.calls[0]
    assert call["url"].endswith("/definition/archetype/adl1.4")
    assert call["headers"]["Content-Type"] == "text/plain"
    assert call["headers"]["Accept"] == "application/json"
    assert call["data"] == "archetype foo"
    assert myresp["archetypeid"] == "openEHR-EHR-CLUSTER.x.v1.0.0"


async def test_archetype_adl14_get_e_delete(fake_request, monkeypatch):
    http = install_http(monkeypatch, archetype_module)
    http.add("get", text_response(200, "archetype source"))
    http.add("delete", text_response(204, ""))

    await archetype_module.get_archetype_adl14_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, "openEHR-EHR-CLUSTER.x.v1.0.0"
    )
    await archetype_module.delete_archetype_adl14_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, "openEHR-EHR-CLUSTER.x.v1.0.0"
    )

    base = "/definition/archetype/adl1.4/openEHR-EHR-CLUSTER.x.v1.0.0"
    assert http.calls[0]["url"].endswith(base)
    assert http.calls[0]["headers"]["Accept"] == "text/plain"
    assert http.calls[1]["method"] == "delete"
    assert http.calls[1]["url"].endswith(base)


async def test_archetype_convert_adl2(fake_request, monkeypatch):
    http = install_http(monkeypatch, archetype_module)
    http.add("get", json_response(200, {"@class": "Archetype"}))

    myresp = await archetype_module.convert_archetype_adl2_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, "openEHR-EHR-CLUSTER.x.v1.0.0"
    )

    assert http.calls[0]["url"].endswith(
        "/definition/archetype/adl1.4/openEHR-EHR-CLUSTER.x.v1.0.0/adl2"
    )
    assert myresp["archetype"]["@class"] == "Archetype"


async def test_archetype_adl2_list_e_count(fake_request, monkeypatch):
    http = install_http(monkeypatch, archetype_module)
    http.add("get", json_response(200, ["openEHR-EHR-CLUSTER.x.v1.0.0"]))
    http.add("get", json_response(200, 7))

    await archetype_module.get_archetypes_adl2_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, None, None
    )
    count = await archetype_module.count_archetypes_adl2_ferroehr(
        fake_request, AUTH, URL_BASE_EXT
    )

    assert http.calls[0]["url"].endswith("/definition/archetype/adl2")
    assert http.calls[0]["params"] == {}
    assert http.calls[1]["url"].endswith("/definition/archetype/adl2/count")
    # the count is only served as JSON: text/plain is refused with 406
    assert http.calls[1]["headers"]["Accept"] == "application/json"
    assert count["count"] == "7"


# ---------------------------------------------------------------------------
# terminology lookup (estensione FerroEHR)
# ---------------------------------------------------------------------------
async def test_terminology_list_e_descriptor(fake_request, monkeypatch):
    http = install_http(monkeypatch, terminology_module)
    http.add("get", json_response(200, ["openehr", "loinc"]))
    http.add("get", json_response(200, {"id": "openehr"}))

    await terminology_module.get_terminologies_ferroehr(fake_request, AUTH, URL_BASE_EXT)
    await terminology_module.get_terminology_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, "openehr"
    )

    assert http.calls[0]["url"].endswith("/terminology")
    assert http.calls[1]["url"].endswith("/terminology/openehr")


async def test_terminology_term_con_at_date(fake_request, monkeypatch):
    http = install_http(monkeypatch, terminology_module)
    http.add("get", json_response(200, {"code": "at0001"}))

    await terminology_module.get_term_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, "openehr", "at0001", "2024-01-01"
    )

    assert http.calls[0]["url"].endswith("/terminology/openehr/term/at0001")
    assert http.calls[0]["params"] == {"at_date": "2024-01-01"}


async def test_terminology_term_senza_at_date_omette_il_param(fake_request, monkeypatch):
    http = install_http(monkeypatch, terminology_module)
    http.add("get", json_response(200, {"code": "at0001"}))

    await terminology_module.get_term_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, "openehr", "at0001", ""
    )

    assert http.calls[0]["params"] == {}


async def test_terminology_subsumes_passa_ref_e_candidate(fake_request, monkeypatch):
    http = install_http(monkeypatch, terminology_module)
    http.add("get", json_response(200, {"subsumes": True}))

    myresp = await terminology_module.get_subsumes_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, "openehr", "at0002", "at0003"
    )

    assert http.calls[0]["url"].endswith("/terminology/openehr/subsumes")
    assert http.calls[0]["params"] == {"ref_code": "at0002", "candidate": "at0003"}
    assert myresp["subsumes"]["subsumes"] is True


async def test_terminology_value_set_e_validate(fake_request, monkeypatch):
    http = install_http(monkeypatch, terminology_module)
    http.add("get", json_response(200, {"codes": ["at0001"]}))
    http.add("get", json_response(200, {"member": True}))

    await terminology_module.get_value_set_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, "openehr", "vs0001"
    )
    await terminology_module.validate_value_set_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, "openehr", "vs0001", "at0001", ""
    )

    assert http.calls[0]["url"].endswith("/terminology/openehr/value_set/vs0001")
    assert http.calls[1]["url"].endswith(
        "/terminology/openehr/value_set/vs0001/validate"
    )
    assert http.calls[1]["params"] == {"candidate_code": "at0001"}


# ---------------------------------------------------------------------------
# EHR tags e item tags dell'ehr_status (FerroEHR)
# ---------------------------------------------------------------------------
STATUS_ID = "123e4567-e89b-12d3-a456-426614174000::local.ferroehr.org::1"


async def test_ehr_tags_passa_solo_i_filtri_compilati(fake_request, monkeypatch):
    http = install_http(monkeypatch, ehr_module)
    http.add("get", json_response(200, {"tags": {}}))

    myresp = await ehr_module.get_ehr_tags_ferroehr(
        fake_request, AUTH, URL_BASE, EHR_ID, "ccv", "", "/context"
    )

    assert http.calls[0]["url"].endswith(f"/ehr/{EHR_ID}/tags")
    assert http.calls[0]["params"] == {"tag_key": "ccv", "tag_target_path": "/context"}
    assert myresp["status"] == "success"


async def test_ehr_tags_senza_filtri_omette_i_params(fake_request, monkeypatch):
    http = install_http(monkeypatch, ehr_module)
    http.add("get", json_response(200, {"tags": {}}))

    await ehr_module.get_ehr_tags_ferroehr(
        fake_request, AUTH, URL_BASE, EHR_ID, "", "", ""
    )

    assert http.calls[0]["params"] == {}


async def test_ehrstatus_tags_get_e_delete(fake_request, monkeypatch):
    http = install_http(monkeypatch, ehr_module)
    http.add("get", json_response(200, {"tags": {"ccv": []}}))
    http.add("delete", text_response(204, ""))

    await ehr_module.get_ehrstatus_tags_ferroehr(
        fake_request, AUTH, URL_BASE, EHR_ID, STATUS_ID
    )
    await ehr_module.delete_ehrstatus_tag_ferroehr(
        fake_request, AUTH, URL_BASE, EHR_ID, STATUS_ID, "ccv"
    )

    base = f"/ehr/{EHR_ID}/ehr_status/{STATUS_ID}/tags"
    assert http.calls[0]["url"].endswith(base)
    assert http.calls[1]["method"] == "delete"
    assert http.calls[1]["url"].endswith(f"{base}/ccv")


async def test_ehrstatus_tags_put_usa_json_e_prefer(fake_request, monkeypatch):
    http = install_http(monkeypatch, ehr_module)
    http.add("put", json_response(200, {"tags": {"ccv": []}}))

    await ehr_module.put_ehrstatus_tags_ferroehr(
        fake_request, AUTH, URL_BASE, EHR_ID, STATUS_ID, '{"ccv": []}'
    )

    call = http.calls[0]
    assert call["url"].endswith(f"/ehr/{EHR_ID}/ehr_status/{STATUS_ID}/tags")
    assert call["headers"]["Content-Type"] == "application/json"
    assert call["headers"]["Prefer"] == "return=representation"
    assert call["data"] == '{"ccv": []}'


# ---------------------------------------------------------------------------
# Demographic contributions e party relationships (FerroEHR)
# ---------------------------------------------------------------------------
RELATIONSHIP_ID = "0c6a65d6-a5b1-4a7a-9d1c-3f2b1a6e7d10"
CONTRIBUTION_ID = "123e4567-e89b-12d3-a456-426614174000"


async def test_post_demographic_contribution_etag_e_body(fake_request, monkeypatch):
    http = install_http(monkeypatch, demographic_module)
    http.add(
        "post",
        json_response(
            201, {"contribution": {}}, headers={"ETag": f'"{CONTRIBUTION_ID}"'}
        ),
    )

    myresp = await demographic_module.post_demographic_contribution_ferroehr(
        fake_request, AUTH, URL_BASE, '{"contribution": {}}'
    )

    call = http.calls[0]
    assert call["url"].endswith("/demographic/contribution")
    assert call["data"] == '{"contribution": {}}'
    assert myresp["contributionid"] == CONTRIBUTION_ID


async def test_get_demographic_contribution_url(fake_request, monkeypatch):
    http = install_http(monkeypatch, demographic_module)
    http.add("get", json_response(200, {"contribution": {}}))

    await demographic_module.get_demographic_contribution_ferroehr(
        fake_request, AUTH, URL_BASE, CONTRIBUTION_ID
    )

    assert http.calls[0]["url"].endswith(f"/demographic/contribution/{CONTRIBUTION_ID}")


async def test_party_relationship_crud_url_ed_headers(fake_request, monkeypatch):
    http = install_http(monkeypatch, demographic_module)
    http.add("post", json_response(201, {"relationship": {}}))
    http.add("get", json_response(200, {"relationship": {}}))
    http.add("put", json_response(200, {"relationship": {}}))
    http.add("delete", text_response(204, ""))

    await demographic_module.post_party_relationship_ferroehr(
        fake_request, AUTH, URL_BASE, '{"relationship": {}}'
    )
    await demographic_module.get_party_relationship_ferroehr(
        fake_request, AUTH, URL_BASE, RELATIONSHIP_ID, "2026-01-01T00:00:00Z"
    )
    await demographic_module.put_party_relationship_ferroehr(
        fake_request,
        AUTH,
        URL_BASE,
        RELATIONSHIP_ID,
        '{"relationship": {}}',
        f"{RELATIONSHIP_ID}::local.ferroehr.org::1",
    )
    await demographic_module.delete_party_relationship_ferroehr(
        fake_request,
        AUTH,
        URL_BASE,
        RELATIONSHIP_ID,
        f"{RELATIONSHIP_ID}::local.ferroehr.org::1",
    )

    base = f"/demographic/party_relationship/{RELATIONSHIP_ID}"
    assert http.calls[0]["url"].endswith("/demographic/party_relationship")
    assert http.calls[1]["url"].endswith(base)
    assert http.calls[1]["params"] == {"version_at_time": "2026-01-01T00:00:00Z"}
    assert http.calls[2]["headers"]["If-Match"] == f"{RELATIONSHIP_ID}::local.ferroehr.org::1"
    assert http.calls[3]["method"] == "delete"
    assert http.calls[3]["headers"]["If-Match"] == f"{RELATIONSHIP_ID}::local.ferroehr.org::1"


async def test_get_reverse_relationships_url(fake_request, monkeypatch):
    http = install_http(monkeypatch, demographic_module)
    http.add("get", json_response(200, {"relationship": {}}))

    await demographic_module.get_reverse_relationships_ferroehr(
        fake_request, AUTH, URL_BASE, PARTY_ID, ""
    )

    call = http.calls[0]
    assert call["url"].endswith(f"/demographic/party/{PARTY_ID}/reverse_relationships")
    assert not call["params"]


async def test_versioned_party_relationship_opzioni(fake_request, monkeypatch):
    http = install_http(monkeypatch, demographic_module)
    for _ in range(5):
        http.add("get", json_response(200, {"relationship": {}}))

    base = f"/demographic/versioned_party_relationship/{RELATIONSHIP_ID}"
    for option, data in [(1, "versionedinfo"), (2, "x"), (3, "2026-01-01T00:00:00Z"), (4, "vid"), (5, "")]:
        await demographic_module.get_versioned_party_relationship_ferroehr(
            fake_request, AUTH, URL_BASE, RELATIONSHIP_ID, option, data
        )

    suffixes = [
        base,
        f"{base}/revision_history",
        f"{base}/version",
        f"{base}/version/vid",
        f"{base}/version",
    ]
    for call, suffix in zip(http.calls, suffixes):
        assert call["url"].endswith(suffix)
    assert http.calls[2]["params"] == {"version_at_time": "2026-01-01T00:00:00Z"}


# ---------------------------------------------------------------------------
# Artefact ADL2 (estensione FerroEHR) e conversione template ADL1.4 -> ADL2
# ---------------------------------------------------------------------------
async def test_artefact_adl2_list_url_e_paginazione(fake_request, monkeypatch):
    http = install_http(monkeypatch, archetype_module)
    http.add("get", json_response(200, ["openEHR-EHR-TEMPLATE.x.v1.0.0"]))

    myresp = await archetype_module.get_artefacts_adl2_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, 10, 5
    )

    call = http.calls[0]
    assert call["url"].endswith("/definition/artefact/adl2")
    assert call["params"] == {"offset": 10, "fetch": 5}
    assert myresp["artefacts"] == ["openEHR-EHR-TEMPLATE.x.v1.0.0"]


async def test_artefact_adl2_count_è_application_json(fake_request, monkeypatch):
    http = install_http(monkeypatch, archetype_module)
    http.add("get", json_response(200, 42))

    myresp = await archetype_module.count_artefacts_adl2_ferroehr(
        fake_request, AUTH, URL_BASE_EXT
    )

    call = http.calls[0]
    assert call["url"].endswith("/definition/artefact/adl2/count")
    # the count is only served as JSON: text/plain is refused with 406
    assert call["headers"]["Accept"] == "application/json"
    assert myresp["count"] == "42"


async def test_delete_artefact_adl2_url(fake_request, monkeypatch):
    http = install_http(monkeypatch, archetype_module)
    http.add("delete", text_response(204, ""))

    myresp = await archetype_module.delete_artefact_adl2_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, "openEHR-EHR-TEMPLATE.x.v1.0.0"
    )

    call = http.calls[0]
    assert call["url"].endswith(
        "/definition/artefact/adl2/openEHR-EHR-TEMPLATE.x.v1.0.0"
    )
    assert myresp["status"] == "success"


async def test_convert_template_adl2_url_ed_accept(fake_request, monkeypatch):
    http = install_http(monkeypatch, template_module)
    http.add("get", json_response(200, {"archetype_id": "openEHR-EHR-COMPOSITION.x.v1"}))

    myresp = await template_module.convert_template_adl2_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, "openEHR-EHR-TEMPLATE.t_x.v1"
    )

    call = http.calls[0]
    # la rotta di conversione vive sotto la root extensions, non openehr
    assert call["url"].startswith("http://ferroehr.test/rest/extensions/v1/")
    assert call["url"].endswith(
        "/definition/template/adl1.4/openEHR-EHR-TEMPLATE.t_x.v1/adl2"
    )
    assert call["headers"]["Accept"] == "application/json"
    assert myresp["template"]["archetype_id"] == "openEHR-EHR-COMPOSITION.x.v1"


# ---------------------------------------------------------------------------
# Messaging (export/import come MESSAGE) e cohort (FerroEHR-only)
# FerroEHR serves the four routes under rest/extensions/v1/message: the
# released openEHR REST API has no extract/message endpoint at all.
# ---------------------------------------------------------------------------
async def test_export_message_posta_su_message_export(fake_request, monkeypatch):
    http = install_http(monkeypatch, message_module)
    http.add("post", json_response(200, {"message": {}}))

    myresp = await message_module.post_export_message_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, '{"message": {}}'
    )

    call = http.calls[0]
    assert call["url"] == "http://ferroehr.test/rest/extensions/v1/message/export"
    assert call["data"] == '{"message": {}}'
    assert myresp["message"] == {"message": {}}


async def test_get_ehr_export_url(fake_request, monkeypatch):
    http = install_http(monkeypatch, message_module)
    http.add("get", json_response(200, {"message": {}}))

    await message_module.get_ehr_export_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, EHR_ID
    )

    assert (
        http.calls[0]["url"]
        == f"http://ferroehr.test/rest/extensions/v1/message/export/{EHR_ID}"
    )


async def test_import_message_con_e_senza_ehr_id(fake_request, monkeypatch):
    http = install_http(monkeypatch, message_module)
    http.add("post", json_response(201, {"message": {}}))
    http.add("post", json_response(201, {"message": {}}))

    await message_module.post_import_message_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, '{"message": {}}', ""
    )
    await message_module.post_import_message_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, '{"message": {}}', EHR_ID
    )

    assert (
        http.calls[0]["url"] == "http://ferroehr.test/rest/extensions/v1/message/import"
    )
    assert not http.calls[0]["params"]
    assert http.calls[1]["params"] == {"ehr_id": EHR_ID}


async def test_import_message_ehr_url_e_azione(fake_request, monkeypatch):
    http = install_http(monkeypatch, message_module)
    http.add("post", text_response(204, ""))

    myresp = await message_module.post_import_message_ehr_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, EHR_ID, '{"message": {}}'
    )

    call = http.calls[0]
    assert (
        call["url"]
        == f"http://ferroehr.test/rest/extensions/v1/message/import/{EHR_ID}"
    )
    assert myresp["message"]["action"] == f"Imported message into EHR {EHR_ID}"


async def test_post_cohort_url_e_body(fake_request, monkeypatch):
    """Il cohort è un'estensione: vive sotto rest/extensions/v1, non sotto
    rest/openehr/v1 (lì query/cohort si legge come una stored query "cohort"
    e il server risponde 404 prima ancora di guardare il body)."""
    http = install_http(monkeypatch, query_module)
    http.add("post", json_response(200, {"meta": {"_type": "RESULTSET"}, "rows": []}))

    myresp = await query_module.post_cohort_ferroehr(
        fake_request, AUTH, URL_BASE_EXT, '{"q": "SELECT c FROM EHR e"}'
    )

    call = http.calls[0]
    assert call["url"] == URL_BASE_EXT + "query/cohort"
    assert call["data"] == '{"q": "SELECT c FROM EHR e"}'
    assert myresp["query"]["meta"]["_type"] == "RESULTSET"


async def test_post_cohort_un_surface_chiuso_porta_il_motivo(fake_request, monkeypatch):
    """FerroEHR tiene la superficie spenta finché non lega dei predicati: il
    suo 404 deve arrivare al route, non trasformarsi in un errore generico."""
    http = install_http(monkeypatch, query_module)
    http.fail(
        "post",
        404,
        "HTTP Error: cohort queries are not configured on this server",
    )

    with pytest.raises(HTTPException) as exc:
        await query_module.post_cohort_ferroehr(
            fake_request, AUTH, URL_BASE_EXT, '{"q": "SELECT c FROM EHR e"}'
        )

    assert exc.value.status_code == 404
    assert "cohort queries are not configured" in exc.value.detail


# ---------------------------------------------------------------------------
# Admin extensions: report, marks, dump/load, party delete
# ---------------------------------------------------------------------------
URL_BASE_MGMT = URL_BASE_EXT + "admin/"


async def test_report_composition_version_count_aceetta_testo_puro(fake_request, monkeypatch):
    http = install_http(monkeypatch, admin_report)
    http.add("get", text_response(200, "42"))

    myresp = await admin_report.get_report_composition_version_count_admin_ferroehr(
        fake_request, AUTH, URL_BASE_MGMT, "svc", "2024-01-01/2024-02-01"
    )

    call = http.calls[0]
    assert call["url"].endswith("/report/composition_version/count")
    assert call["headers"]["Accept"] == "text/plain"
    assert call["params"] == {"a_service": "svc", "time_interval": "2024-01-01/2024-02-01"}
    assert myresp["count"] == "42"


async def test_report_senza_filtri_non_manda_parametri(fake_request, monkeypatch):
    http = install_http(monkeypatch, admin_report)
    http.add("get", json_response(200, {"contributions": []}))

    await admin_report.get_report_contribution_admin_ferroehr(
        fake_request, AUTH, URL_BASE_MGMT, "", ""
    )

    assert not http.calls[0]["params"]
    assert http.calls[0]["headers"]["Accept"] == "application/json"


@pytest.mark.parametrize(
    "routine,suffix,key",
    [
        ("get_report_contribution_count_admin_ferroehr", "report/contribution/count", "count"),
        ("get_report_versioned_composition_count_admin_ferroehr", "report/versioned_composition/count", "count"),
    ],
)
async def test_altri_report_count(fake_request, monkeypatch, routine, suffix, key):
    http = install_http(monkeypatch, admin_report)
    http.add("get", text_response(200, "7"))

    myresp = await getattr(admin_report, routine)(
        fake_request, AUTH, URL_BASE_MGMT, "", ""
    )

    assert http.calls[0]["url"].endswith("/" + suffix)
    assert myresp[key] == "7"


async def test_get_access_delay_passa_ehr_id(fake_request, monkeypatch):
    http = install_http(monkeypatch, admin_marks)
    http.add("get", json_response(200, {"delay": "P30D"}))

    myresp = await admin_marks.get_access_delay_admin_ferroehr(
        fake_request, AUTH, URL_BASE_MGMT, EHR_ID
    )

    call = http.calls[0]
    assert call["url"].endswith("/access-delay")
    assert call["params"] == {"ehr_id": EHR_ID}
    assert myresp["mark"] == {"delay": "P30D"}


@pytest.mark.parametrize(
    "routine,suffix,action",
    [
        ("post_access_delay_admin_ferroehr", "access-delay", "Access delay set"),
        ("post_access_delay_release_admin_ferroehr", "access-delay/release", "Access delay released"),
        ("post_access_opt_out_admin_ferroehr", "access-opt-out", "Access opt-out recorded"),
        ("post_access_opt_out_reverse_admin_ferroehr", "access-opt-out/reverse", "Access opt-out reversed"),
        ("post_access_restriction_admin_ferroehr", "access-restriction", "Access restriction set"),
        ("post_access_restriction_lift_admin_ferroehr", "access-restriction/lift", "Access restriction lifted"),
        ("post_restriction_admin_ferroehr", "restriction", "Restriction set"),
        ("post_restriction_lift_admin_ferroehr", "restriction/lift", "Restriction lifted"),
    ],
)
async def test_post_marks_url_body_e_azione(fake_request, monkeypatch, routine, suffix, action):
    http = install_http(monkeypatch, admin_marks)
    http.add("post", text_response(204, ""))

    myresp = await getattr(admin_marks, routine)(
        fake_request, AUTH, URL_BASE_MGMT, '{"ehr_id": "x"}'
    )

    call = http.calls[0]
    assert call["url"].endswith("/" + suffix)
    assert call["data"] == '{"ehr_id": "x"}'
    assert myresp["mark"]["action"] == action


@pytest.mark.parametrize(
    "routine,suffix",
    [
        ("get_access_opt_out_admin_ferroehr", "access-opt-out"),
        ("get_access_restriction_admin_ferroehr", "access-restriction"),
        ("get_restriction_admin_ferroehr", "restriction"),
    ],
)
async def test_get_marks_url(fake_request, monkeypatch, routine, suffix):
    http = install_http(monkeypatch, admin_marks)
    http.add("get", json_response(200, {}))

    await getattr(admin_marks, routine)(fake_request, AUTH, URL_BASE_MGMT, EHR_ID)

    assert http.calls[0]["url"].endswith("/" + suffix)


async def test_retention_policy_get_e_put(fake_request, monkeypatch):
    http = install_http(monkeypatch, admin_marks)
    http.add("get", json_response(200, {"policy": "10y"}))
    http.add("put", text_response(204, ""))

    myresp = await admin_marks.get_retention_policy_admin_ferroehr(
        fake_request, AUTH, URL_BASE_MGMT
    )
    assert myresp["mark"] == {"policy": "10y"}

    myresp = await admin_marks.put_retention_policy_admin_ferroehr(
        fake_request, AUTH, URL_BASE_MGMT, '{"policy": "10y"}'
    )
    call = http.calls[1]
    assert call["url"].endswith("/retention/policy")
    assert call["data"] == '{"policy": "10y"}'
    assert myresp["mark"]["action"] == "Retention policy set"


async def test_dump_e_load_url_e_body(fake_request, monkeypatch):
    http = install_http(monkeypatch, admin_dump)
    http.add("post", json_response(200, {"dumped": 3}))
    http.add("post", json_response(200, {"loaded": 3}))

    myresp = await admin_dump.post_dump_admin_ferroehr(
        fake_request, AUTH, URL_BASE_MGMT, '{"ehrs": []}'
    )
    assert http.calls[0]["url"].endswith("/dump")
    assert myresp["dump"] == {"dumped": 3}

    myresp = await admin_dump.post_load_admin_ferroehr(
        fake_request, AUTH, URL_BASE_MGMT, '{"ehrs": []}'
    )
    assert http.calls[1]["url"].endswith("/load")
    assert myresp["load"] == {"loaded": 3}


async def test_delete_party_admin_url_e_azione(fake_request, monkeypatch):
    http = install_http(monkeypatch, admin_ehr)
    http.add("delete", text_response(204, ""))

    myresp = await admin_ehr.delete_party_admin_ferroehr(
        fake_request, AUTH, URL_BASE_MGMT, PARTY_ID
    )

    call = http.calls[0]
    assert call["url"].endswith(f"/party/{PARTY_ID}")
    assert myresp["party"]["party"] == f"Party {PARTY_ID} deleted successfully."
