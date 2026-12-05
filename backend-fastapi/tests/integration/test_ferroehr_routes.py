"""Integration test per il dispatch di backend in base alla piattaforma.

Con una sessione ``platform=ferroehr`` le route devono chiamare le routine
``*_ferroehr`` e mai quelle ``*_ehrbase`` (e viceversa), e le operazioni che
FerroEHR non supporta devono chiudersi con un 400 leggibile.
"""

from __future__ import annotations

import json

import pytest
from fastapi import HTTPException

from app.routes.admin import admin as admin_route
from app.routes.archetype import archetype as archetype_route
from app.routes.composition import composition as composition_route
from app.routes.contribution import contribution as contribution_route
from app.routes.demographic import demographic as demographic_route
from app.routes.ehr import ehr as ehr_route
from app.routes.home import dashboard as dashboard_route
from app.routes.message import message as message_route
from app.routes.admin import extensions as admin_extensions_route
from app.routes.query import query as query_route
from app.routes.sidebar.rsidebar import info as sidebar_route
from app.routes.template import template as template_route
from app.routes.terminology import terminology as terminology_route
from tests.integration.support import install

EHR_ID = "123e4567-e89b-12d3-a456-426614174000"


def assert_ehrbase_never_called(monkeypatch, module, names):
    """Rende qualsiasi chiamata alle routine ehrbase un fallimento del test."""
    for name in names:
        install(monkeypatch, module, name, error=AssertionError(f"{name} non deve essere chiamata"))


def test_ehr_route_chiama_la_routine_ferroehr(client, ferroehr_auth_headers, monkeypatch):
    assert_ehrbase_never_called(monkeypatch, ehr_route, ["get_ehr_by_ehrid_ehrbase"])
    install(
        monkeypatch,
        ehr_route,
        "get_ehr_by_ehrid_ferroehr",
        result={"ehr": {"ehr_id": {"value": EHR_ID}}},
    )

    response = client.get(f"/ehr/{EHR_ID}", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {"ehr": {"ehr_id": {"value": EHR_ID}}}


def test_ehr_route_con_sessione_ehrbase_chiama_la_routine_ehrbase(
    client, auth_headers, monkeypatch
):
    install(
        monkeypatch,
        ehr_route,
        "get_ehr_by_ehrid_ehrbase",
        result={"ehr": {"ehr_id": {"value": EHR_ID}}},
    )

    response = client.get(f"/ehr/{EHR_ID}", headers=auth_headers)

    assert response.status_code == 200


def test_post_ehr_sid_sns_senza_ehrid_propaga_il_422(
    client, ferroehr_auth_headers, monkeypatch
):
    """Un 422 di FerroEHR (es. namespace non dichiarato) non deve diventare 500."""
    assert_ehrbase_never_called(monkeypatch, ehr_route, ["post_ehr_by_sid_sns_ehrbase"])
    install(
        monkeypatch,
        ehr_route,
        "post_ehr_by_sid_sns_ferroehr",
        error=HTTPException(
            status_code=422,
            detail="HTTP Error: subject namespace not in privacy.subject_namespaces",
        ),
    )

    response = client.post(
        "/ehr/subjectid/patient-1/subjectnamespace/urn:example:mpi",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 422
    assert "subject namespace" in response.json()["ehr"]["detail"]


def test_template_route_chiama_la_routine_ferroehr(client, ferroehr_auth_headers, monkeypatch):
    assert_ehrbase_never_called(monkeypatch, template_route, ["get_templates_ehrbase"])
    install(
        monkeypatch,
        template_route,
        "get_templates_ferroehr",
        result={"status_code": 200, "status": "success", "template": [{"templateId": "t1"}]},
    )

    response = client.get("/template/templates", headers=ferroehr_auth_headers)

    assert response.status_code == 200


def test_template_adl2_lista_usa_la_routine_adl2(client, ferroehr_auth_headers, monkeypatch):
    assert_ehrbase_never_called(
        monkeypatch, template_route, ["get_templates_ehrbase", "get_templates_ferroehr"]
    )
    install(
        monkeypatch,
        template_route,
        "get_templates_adl2_ferroehr",
        result={"status_code": 200, "status": "success", "template": [{"templateId": "t2"}]},
    )

    response = client.get("/template/templates?adl=adl2", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {"template": [{"templateId": "t2"}]}


def test_template_adl2_get_usa_la_routine_adl2(client, ferroehr_auth_headers, monkeypatch):
    assert_ehrbase_never_called(
        monkeypatch, template_route, ["get_template_ehrbase", "get_template_ferroehr"]
    )
    install(
        monkeypatch,
        template_route,
        "get_template_adl2_ferroehr",
        result={"status_code": 200, "status": "success", "template": "template t2\n"},
    )

    response = client.get(
        "/template/?templateid=t2&format=adl2source&adl=adl2",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"template": "template t2\n"}


def test_template_adl2_post_usa_la_routine_adl2(client, ferroehr_auth_headers, monkeypatch):
    assert_ehrbase_never_called(
        monkeypatch, template_route, ["post_template_ehrbase", "post_template_ferroehr"]
    )
    install(
        monkeypatch,
        template_route,
        "post_template_adl2_ferroehr",
        result={"status_code": 201, "status": "success"},
    )

    response = client.post(
        "/template/?adl=adl2",
        headers=ferroehr_auth_headers,
        json={"template": "template openEHR-EHR-TEMPLATE.t_x.v1\narchetype_id: openEHR-EHR-COMPOSITION.x.v1\n"},
    )

    assert response.status_code == 200


def test_template_adl2_post_legge_l_id_di_un_archetype_adl2(
    client, ferroehr_auth_headers, monkeypatch
):
    # la conversione ADL1.4 -> ADL2 risponde sorgenti di *archetipi*: FerroEHR
    # le accetta sulla stessa rotta adl2, quindi anche l'intestazione
    # `archetype (adl_version=…)` deve dare l'id artefatto
    install(
        monkeypatch,
        template_route,
        "post_template_adl2_ferroehr",
        result={"status_code": 201, "status": "success"},
    )
    source = (
        "archetype (adl_version=2.0.6; rm_release=1.0.3; generated)\n"
        "\topenEHR-EHR-CLUSTER.medication_supply_amount.v1.0.0\n\n"
        "language\n\toriginal_language = <[ISO_639-1::en]>\n"
    )

    response = client.post(
        "/template/?adl=adl2", headers=ferroehr_auth_headers, json={"template": source}
    )

    assert response.status_code == 200
    assert response.json()["template"]["template_id"] == (
        "openEHR-EHR-CLUSTER.medication_supply_amount.v1.0.0"
    )


def test_template_adl2_post_legge_l_id_di_un_template_adl2(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        template_route,
        "post_template_adl2_ferroehr",
        result={"status_code": 201, "status": "success"},
    )
    source = (
        "template (adl_version=2.0.6; rm_release=1.0.3)\n"
        "\topenEHR-EHR-COMPOSITION.t_e_prescription.v1.0.0\n\n"
        "definition\n\tCOMPOSITION[id1] matches {\n\t}\n"
    )

    response = client.post(
        "/template/?adl=adl2", headers=ferroehr_auth_headers, json={"template": source}
    )

    assert response.status_code == 200
    assert response.json()["template"]["template_id"] == (
        "openEHR-EHR-COMPOSITION.t_e_prescription.v1.0.0"
    )


def test_template_adl2_post_sorgente_non_artefatto_restituisce_400(
    client, ferroehr_auth_headers
):
    # il JSON della conversione non è un artefatto ADL2: va detto chiaro
    response = client.post(
        "/template/?adl=adl2",
        headers=ferroehr_auth_headers,
        json={"template": '{"roots": [{"archetype_id": "x"}]}'},
    )

    assert response.status_code == 400
    assert "operational_template" in response.json()["detail"]


def test_template_adl2_su_sessione_ehrbase_usa_la_routine_ehrbase(
    client, auth_headers, monkeypatch
):
    """Su EHRbase la lista ADL2 passa dalla routine ehrbase (che mostra il 501)."""
    install(
        monkeypatch,
        template_route,
        "get_templates_adl2_ehrbase",
        result={"status_code": 200, "status": "success", "template": []},
    )

    response = client.get("/template/templates?adl=adl2", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"template": []}


def test_template_adl2_get_su_sessione_ehrbase_usa_la_routine_ehrbase(
    client, auth_headers, monkeypatch
):
    install(
        monkeypatch,
        template_route,
        "get_template_adl2_ehrbase",
        result={"status_code": 200, "status": "success", "template": "template t2"},
    )

    response = client.get(
        "/template/?templateid=t2&format=adl2source&adl=adl2", headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {"template": "template t2"}


def test_template_adl2_post_su_sessione_ehrbase_usa_la_routine_ehrbase(
    client, auth_headers, monkeypatch
):
    install(
        monkeypatch,
        template_route,
        "post_template_adl2_ehrbase",
        result={"status_code": 201, "status": "success"},
    )

    response = client.post(
        "/template/?adl=adl2",
        headers=auth_headers,
        json={"template": "template (adl_version=2.0.1)\nlocal.test::t2\n"},
    )

    assert response.status_code == 200


def test_query_route_chiama_la_routine_ferroehr(client, ferroehr_auth_headers, monkeypatch):
    assert_ehrbase_never_called(monkeypatch, query_route, ["get_queries_ehrbase"])
    install(
        monkeypatch,
        query_route,
        "get_queries_ferroehr",
        result={
            "status_code": 200,
            "status": "success",
            "query": {"queriesinfo": [], "queries": ["ns::q"], "nametoversions": {"ns::q": ["1.0.0"]}},
        },
    )

    response = client.get("/query/query", headers=ferroehr_auth_headers)

    assert response.status_code == 200


def test_sidebar_route_chiama_la_routine_ferroehr(client, ferroehr_auth_headers, monkeypatch):
    assert_ehrbase_never_called(monkeypatch, sidebar_route, ["get_sidebar_ehrs_ehrbase"])
    install(
        monkeypatch,
        sidebar_route,
        "get_sidebar_ehrs_ferroehr",
        result=["e1", "e2"],
    )

    response = client.get("/rsidebar/ehrs", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {"ehrs": ["e1", "e2"]}


def test_sidebar_parties_chiama_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        sidebar_route,
        "get_sidebar_parties_ferroehr",
        result=["01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1 # person"],
    )

    response = client.get("/rsidebar/parties", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {
        "parties": ["01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1 # person"]
    }


def test_sidebar_parties_mostra_il_motivo_del_server(
    client, ferroehr_auth_headers, monkeypatch
):
    """Un popup vuoto non dice nulla: il problem detail deve arrivare al client."""
    install(
        monkeypatch,
        sidebar_route,
        "get_sidebar_parties_ferroehr",
        error=HTTPException(
            status_code=400, detail="HTTP Error: AGENT is not a demographic root"
        ),
    )

    response = client.get("/rsidebar/parties", headers=ferroehr_auth_headers)

    assert response.status_code == 400
    assert "not a demographic root" in response.json()["detail"]


def test_dashboard_route_chiama_la_routine_ferroehr(client, ferroehr_auth_headers, monkeypatch):
    assert_ehrbase_never_called(monkeypatch, dashboard_route, ["get_dashboard_data_ehrbase"])
    install(
        monkeypatch,
        dashboard_route,
        "get_dashboard_data_ferroehr",
        result={
            "metrics": {},
            "barData": [],
            "pieData": [],
            "timeData": [],
            "nameData": [],
            "topEhrs": [],
            "info": {"status": "UP", "server_version": "5.7.1-rc1"},
        },
    )

    response = client.get("/dashboard", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    payload = response.json()["dashboard_data"]
    # la route arricchisce il pannello info con piattaforma e specifiche openEHR
    assert {"label": "Platform", "value": "FerroEHR"} in payload["serverInfo"]
    assert {"label": "Status", "value": "UP"} in payload["serverInfo"]
    assert {"label": "Server version", "value": "5.7.1-rc1"} in payload["serverInfo"]
    assert {"label": "REST API spec", "value": "1.1.0"} in payload["serverInfo"]
    assert {"label": "Conformance", "value": "BASE+OPTIONS"} in payload["serverInfo"]


def test_admin_status_ferroehr_usa_la_routine_ferroehr(client, ferroehr_auth_headers, monkeypatch):
    assert_ehrbase_never_called(monkeypatch, admin_route, ["get_status_admin_ehrbase"])
    install(
        monkeypatch,
        admin_route,
        "get_status_admin_ferroehr",
        result={"message": "OK"},
    )

    response = client.get("/admin/status", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {"status": "OK"}


def test_admin_put_ehr_ferroehr_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    assert_ehrbase_never_called(monkeypatch, admin_route, ["update_ehr_admin_ehrbase"])
    install(
        monkeypatch,
        admin_route,
        "update_ehr_admin_ferroehr",
        result={"ehr": {"updated": 2}},
    )

    response = client.put(f"/admin/ehr/{EHR_ID}", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {"ehr": {"updated": 2}}


def test_admin_put_contribution_ferroehr_restituisce_400(
    client, ferroehr_auth_headers, monkeypatch
):
    # la vera routine ferroehr solleva un HTTPException 400: la route deve
    # tradurla in una risposta 400 senza chiamare l'equivalente ehrbase
    assert_ehrbase_never_called(monkeypatch, admin_route, ["put_contribution_admin_ehrbase"])

    response = client.put(
        f"/admin/contribution/{EHR_ID}?ehrid={EHR_ID}&format=json",
        headers=ferroehr_auth_headers,
        json={"contribution": "{}"},
    )

    assert response.status_code == 400


def test_admin_delete_directory_ferroehr_restituisce_400(
    client, ferroehr_auth_headers, monkeypatch
):
    assert_ehrbase_never_called(monkeypatch, admin_route, ["delete_directory_admin_ehrbase"])

    response = client.delete(
        f"/admin/ehr/{EHR_ID}/directory/{EHR_ID}",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 400


ADMIN_TEMPLATE_XML = (
    '<template xmlns="http://schemas.openehr.org/v1">'
    "<template_id><value>tpl1</value></template_id>"
    "</template>"
)


def test_admin_put_template_ferroehr_passa_entrambe_le_basi(
    client, ferroehr_auth_headers, monkeypatch
):
    # la sostituzione di un template su FerroEHR è delete (extensions admin) +
    # upload (openehr/v1): la route deve passare entrambe le basi della sessione
    calls: list[tuple[str, str, str]] = []

    async def fake(request, auth, url_base, url_base_management, templateid, template):
        calls.append((url_base, url_base_management, templateid))
        return {
            "status_code": 201,
            "status": "success",
            "note": "FerroEHR templates are immutable",
        }

    assert_ehrbase_never_called(monkeypatch, admin_route, ["put_template_admin_ehrbase"])
    monkeypatch.setattr(admin_route, "put_template_admin_ferroehr", fake)

    response = client.put(
        "/admin/template",
        json={"template": ADMIN_TEMPLATE_XML},
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert calls == [
        (
            "http://ferroehr.test/rest/openehr/v1/",
            "http://ferroehr.test/rest/extensions/v1/admin/",
            "tpl1",
        )
    ]
    assert response.json()["template"] == {
        "template_id": "tpl1",
        "status": "success",
        "note": "FerroEHR templates are immutable",
    }


def test_admin_put_template_ferroehr_409_arriva_al_pannello(
    client, ferroehr_auth_headers, monkeypatch
):
    # il 409 di FerroEHR (composizioni ancora legate al template) non deve
    # diventare un 500 generico: è l'unico modo per capire cosa cancellare
    assert_ehrbase_never_called(monkeypatch, admin_route, ["put_template_admin_ehrbase"])
    install(
        monkeypatch,
        admin_route,
        "put_template_admin_ferroehr",
        error=HTTPException(
            status_code=409,
            detail=(
                "HTTP Error: a committed version still references it - "
                "compositions committed against 'tpl1' still reference it"
            ),
        ),
    )

    response = client.put(
        "/admin/template",
        json={"template": ADMIN_TEMPLATE_XML},
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 409
    assert (
        "compositions committed against 'tpl1'"
        in response.json()["template"]["detail"]
    )


# ---------------------------------------------------------------------------
# demographic: dominio FerroEHR-only, su ehrbase deve dare 400
# ---------------------------------------------------------------------------
def test_demographic_create_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        demographic_route,
        "create_party_ferroehr",
        result={"status_code": 201, "status": "success", "party": {"name": []}, "partyid": EHR_ID},
    )

    response = client.post(
        "/demographic/person",
        headers=ferroehr_auth_headers,
        json={"party": '{"name": []}'},
    )

    assert response.status_code == 200
    assert response.json()["partyid"] == EHR_ID


def test_demographic_get_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        demographic_route,
        "get_party_ferroehr",
        result={"status_code": 200, "status": "success", "party": {"name": []}},
    )

    response = client.get(
        f"/demographic/person/{EHR_ID}", headers=ferroehr_auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {"party": {"name": []}}


def test_demographic_put_trasmette_la_versione(client, ferroehr_auth_headers, monkeypatch):
    captured = {}

    async def fake_put(request, auth, url_base, partytype, partyid, party, version):
        captured["version"] = version
        captured["partytype"] = partytype
        return {"status_code": 200, "status": "success", "party": {}, "partyid": partyid}

    monkeypatch.setattr(demographic_route, "put_party_ferroehr", fake_put)

    response = client.put(
        f"/demographic/organisation/{EHR_ID}?version={EHR_ID}:::1",
        headers=ferroehr_auth_headers,
        json={"party": "{}"},
    )

    assert response.status_code == 200
    assert captured["version"] == f"{EHR_ID}:::1"
    assert captured["partytype"] == "organisation"


def test_demographic_tags_usano_le_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        demographic_route,
        "get_party_tags_ferroehr",
        result={"status_code": 200, "status": "success", "tags": {"ccv": "1"}},
    )

    response = client.get(
        f"/demographic/person/{EHR_ID}/tags", headers=ferroehr_auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {"tags": {"ccv": "1"}}


def test_demographic_versioned_party_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    captured = {}

    async def fake_v(request, auth, url_base, partyid, option, data):
        captured["option"] = option
        return {"status_code": 200, "status": "success", "party": {"uid": partyid}}

    monkeypatch.setattr(demographic_route, "get_versioned_party_ferroehr", fake_v)

    response = client.get(
        f"/demographic/versioned_party/{EHR_ID}?data=versionedhistory",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert captured["option"] == 2


@pytest.mark.parametrize(
    "method,url",
    [
        ("post", "/demographic/person"),
        ("get", f"/demographic/person/{EHR_ID}"),
        ("get", f"/demographic/person/{EHR_ID}/tags"),
        ("get", f"/demographic/versioned_party/{EHR_ID}?data=versionedinfo"),
    ],
)
def test_demographic_su_sessione_ehrbase_restituisce_400(client, auth_headers, method, url):
    if method == "post":
        response = client.post(
            url, headers=auth_headers, json={"party": "{}"}
        )
    else:
        response = getattr(client, method)(url, headers=auth_headers)

    assert response.status_code == 400


def test_demographic_accetta_l_id_versionato_di_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    """L'id che FerroEHR dà dopo un create è ``UUID::nome::1``, non un UUID.

    Con il parametro tipizzato come UUID la route rispondeva 422 prima ancora
    di arrivare al server, e l'id copiato dalla risposta di create non poteva
    essere riusato in get/update/delete.
    """
    versioned_id = "01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1"
    captured = {}

    async def fake_get(request, auth, url_base, partytype, partyid):
        captured["partyid"] = partyid
        return {"status_code": 200, "status": "success", "party": {"uid": partyid}}

    monkeypatch.setattr(demographic_route, "get_party_ferroehr", fake_get)

    response = client.get(
        f"/demographic/person/{versioned_id}", headers=ferroehr_auth_headers
    )

    assert response.status_code == 200
    assert captured["partyid"] == versioned_id


@pytest.mark.parametrize("value", ["party-1", "01a23798-f653-71f2-a368-83887e1630b3::x"])
def test_demographic_party_id_non_valido_spiega_la_forma(
    client, ferroehr_auth_headers, value
):
    response = client.get(
        f"/demographic/person/{value}", headers=ferroehr_auth_headers
    )

    assert response.status_code == 400
    assert "UUID::name::1" in response.json()["detail"]


def test_demographic_create_e_delete_aggiornano_la_lista_parties(
    client, ferroehr_auth_headers, fake_redis, monkeypatch
):
    """Il popup della sidebar legge key_parties: create e delete la mantengono aggiornata."""
    versioned_id = "01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1"
    install(
        monkeypatch,
        demographic_route,
        "create_party_ferroehr",
        result={"status_code": 201, "status": "success", "party": {}, "partyid": versioned_id},
    )
    install(
        monkeypatch,
        demographic_route,
        "delete_party_ferroehr",
        result={"status_code": 204, "status": "success", "party": {"status": "success"}},
    )

    client.post(
        "/demographic/person", headers=ferroehr_auth_headers, json={"party": "{}"}
    )
    assert fake_redis.get_list("key_parties") == [f"{versioned_id} # person"]

    client.delete(
        f"/demographic/person/{versioned_id}", headers=ferroehr_auth_headers
    )
    assert fake_redis.get_list("key_parties") == []


def test_demographic_party_type_sconosciuto_restituisce_400(
    client, ferroehr_auth_headers
):
    response = client.get(
        f"/demographic/patient/{EHR_ID}", headers=ferroehr_auth_headers
    )

    assert response.status_code == 400


# ---------------------------------------------------------------------------
# example composition ADL2 e item tags di composizione
# ---------------------------------------------------------------------------
def test_example_composition_adl2_usa_la_routine_adl2(
    client, ferroehr_auth_headers, monkeypatch
):
    assert_ehrbase_never_called(
        monkeypatch, composition_route, ["get_example_composition_ehrbase"]
    )
    install(
        monkeypatch,
        composition_route,
        "get_example_composition_adl2_ferroehr",
        result={"status_code": 200, "status": "success", "composition": {"context": {}}},
    )

    response = client.get(
        f"/composition/example?templateid=t2&format=flat&adl=adl2",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"composition": {"context": {}}}


def test_example_composition_adl2_su_ehrbase_restituisce_400(client, auth_headers):
    response = client.get(
        "/composition/example?templateid=t2&format=flat&adl=adl2",
        headers=auth_headers,
    )

    assert response.status_code == 400


def test_composition_tags_get_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        composition_route,
        "get_composition_tags_ferroehr",
        result={"status_code": 200, "status": "success", "tags": {"ccv": "1"}},
    )

    response = client.get(
        f"/composition/{EHR_ID}/tags?ehrid={EHR_ID}", headers=ferroehr_auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {"tags": {"ccv": "1"}}


def test_composition_tags_put_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        composition_route,
        "put_composition_tags_ferroehr",
        result={"status_code": 200, "status": "success", "tags": {"ccv": "2"}},
    )

    response = client.put(
        f"/composition/{EHR_ID}/tags?ehrid={EHR_ID}",
        headers=ferroehr_auth_headers,
        json={"tags": '{"ccv": "2"}'},
    )

    assert response.status_code == 200


def test_composition_tag_delete_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        composition_route,
        "delete_composition_tag_ferroehr",
        result={"status_code": 200, "status": "success", "tags": {}},
    )

    response = client.delete(
        f"/composition/{EHR_ID}/tags/ccv?ehrid={EHR_ID}",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200


def test_composition_tags_get_usa_la_routine_ehrbase(
    client, auth_headers, monkeypatch
):
    """Su EHRbase i tag di composizione passano dalla routine ehrbase."""
    install(
        monkeypatch,
        composition_route,
        "get_composition_tags_ehrbase",
        result={"status_code": 200, "status": "success", "tags": []},
    )

    response = client.get(
        f"/composition/{EHR_ID}/tags?ehrid={EHR_ID}", headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {"tags": []}


def test_composition_tag_delete_su_ehrbase_usa_la_routine_ehrbase(
    client, auth_headers, monkeypatch
):
    install(
        monkeypatch,
        composition_route,
        "delete_composition_tag_ehrbase",
        result={
            "status_code": 204,
            "status": "success",
            "tags": {"status": "success", "action": "deleted"},
        },
    )

    response = client.delete(
        f"/composition/{EHR_ID}/tags/ccv?ehrid={EHR_ID}", headers=auth_headers
    )

    assert response.status_code == 200


# ---------------------------------------------------------------------------
# contribution list (estensione FerroEHR)
# ---------------------------------------------------------------------------
def test_contribution_list_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        contribution_route,
        "get_contributions_ferroehr",
        result={"status_code": 200, "status": "success", "contributions": []},
    )

    response = client.get(
        f"/contribution/list?ehrid={EHR_ID}", headers=ferroehr_auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {"contributions": []}


def test_contribution_list_su_ehrbase_restituisce_400(client, auth_headers):
    response = client.get(f"/contribution/list?ehrid={EHR_ID}", headers=auth_headers)

    assert response.status_code == 400


def test_contribution_list_non_confonde_list_con_contributionid(
    client, ferroehr_auth_headers, monkeypatch
):
    # /contribution/list deve matchare la rotta lista, non /{contributionid}
    called = {}

    async def fake(request, auth, url_base_ext, ehrid, offset, fetch):
        called["ok"] = True
        return {"status_code": 200, "status": "success", "contributions": []}

    monkeypatch.setattr(
        contribution_route, "get_contributions_ferroehr", fake
    )
    install(
        monkeypatch,
        contribution_route,
        "get_contribution_ferroehr",
        error=AssertionError("get_contribution_ferroehr non deve essere chiamata"),
    )

    response = client.get(
        f"/contribution/list?ehrid={EHR_ID}", headers=ferroehr_auth_headers
    )

    assert response.status_code == 200
    assert called.get("ok") is True


# ---------------------------------------------------------------------------
# archetypes (estensione FerroEHR)
# ---------------------------------------------------------------------------
def test_archetype_adl14_list_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        archetype_route,
        "get_archetypes_adl14_ferroehr",
        result={"status_code": 200, "status": "success", "archetypes": ["x.v1.0.0"]},
    )

    response = client.get("/archetype/adl14/list", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {"archetypes": ["x.v1.0.0"]}


def test_archetype_adl14_list_non_è_un_archetypeid(
    client, ferroehr_auth_headers, monkeypatch
):
    # /archetype/adl14/list deve matchare la lista, non /adl14/{archetypeid}
    install(
        monkeypatch,
        archetype_route,
        "get_archetype_adl14_ferroehr",
        error=AssertionError("get_archetype_adl14_ferroehr non deve essere chiamata"),
    )
    install(
        monkeypatch,
        archetype_route,
        "get_archetypes_adl14_ferroehr",
        result={"status_code": 200, "status": "success", "archetypes": []},
    )

    response = client.get("/archetype/adl14/list", headers=ferroehr_auth_headers)

    assert response.status_code == 200


def test_archetype_post_adl14_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        archetype_route,
        "post_archetype_adl14_ferroehr",
        result={
            "status_code": 201,
            "status": "success",
            "archetype": {"status": "success", "archetypeid": "x.v1.0.0"},
            "archetypeid": "x.v1.0.0",
        },
    )

    response = client.post(
        "/archetype/adl14",
        headers=ferroehr_auth_headers,
        json={"archetype": "archetype foo"},
    )

    assert response.status_code == 200
    assert response.json()["archetypeid"] == "x.v1.0.0"


def test_archetype_post_adl14_propaga_il_406_di_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    """The 406 the user saw was FerroEHR's own answer: the route must pass its
    reason through instead of hiding it behind a generic message."""
    install(
        monkeypatch,
        archetype_route,
        "post_archetype_adl14_ferroehr",
        error=HTTPException(
            status_code=406,
            detail="HTTP Error: this response is available as application/json only",
        ),
    )

    response = client.post(
        "/archetype/adl14",
        headers=ferroehr_auth_headers,
        json={"archetype": "archetype foo"},
    )

    assert response.status_code == 406
    assert "application/json only" in response.json()["archetype"]["detail"]


def test_archetype_convert_adl2_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        archetype_route,
        "convert_archetype_adl2_ferroehr",
        result={"status_code": 200, "status": "success", "archetype": {"@class": "A"}},
    )

    response = client.get(
        "/archetype/adl14/openEHR-EHR-CLUSTER.x.v1.0.0/adl2",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"archetype": {"@class": "A"}}


def test_archetype_adl2_count_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        archetype_route,
        "count_archetypes_adl2_ferroehr",
        result={"status_code": 200, "status": "success", "count": "7"},
    )

    response = client.get("/archetype/adl2/count", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {"count": "7"}


@pytest.mark.parametrize(
    "method,url",
    [
        ("get", "/archetype/adl14/list"),
        ("get", "/archetype/adl2/count"),
        ("delete", "/archetype/adl14/x.v1.0.0"),
        ("get", "/archetype/artefact/adl2"),
        ("get", "/archetype/artefact/adl2/count"),
        ("delete", "/archetype/artefact/adl2/x.v1.0.0"),
    ],
)
def test_archetype_su_ehrbase_restituisce_400(client, auth_headers, method, url):
    response = getattr(client, method)(url, headers=auth_headers)

    assert response.status_code == 400


# ---------------------------------------------------------------------------
# artefact ADL2 (estensione FerroEHR)
# ---------------------------------------------------------------------------
def test_artefact_adl2_list_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        archetype_route,
        "get_artefacts_adl2_ferroehr",
        result={"status_code": 200, "status": "success", "artefacts": ["x.v1.0.0"]},
    )

    response = client.get("/archetype/artefact/adl2", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {"artefacts": ["x.v1.0.0"]}


def test_artefact_adl2_count_non_è_un_artefact_id(
    client, ferroehr_auth_headers, monkeypatch
):
    # /archetype/artefact/adl2/count deve matchare il conteggio, non /artefact/adl2/{id}
    install(
        monkeypatch,
        archetype_route,
        "delete_artefact_adl2_ferroehr",
        error=AssertionError("delete_artefact_adl2_ferroehr non deve essere chiamata"),
    )
    install(
        monkeypatch,
        archetype_route,
        "count_artefacts_adl2_ferroehr",
        result={"status_code": 200, "status": "success", "count": "7"},
    )

    response = client.get("/archetype/artefact/adl2/count", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {"count": "7"}


def test_artefact_adl2_delete_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        archetype_route,
        "delete_artefact_adl2_ferroehr",
        result={
            "status_code": 204,
            "status": "success",
            "artefact": {"status": "success", "action": "Deleted artefact x.v1.0.0"},
        },
    )

    response = client.delete(
        "/archetype/artefact/adl2/x.v1.0.0", headers=ferroehr_auth_headers
    )

    assert response.status_code == 200
    assert response.json()["artefact"]["action"] == "Deleted artefact x.v1.0.0"


# ---------------------------------------------------------------------------
# conversione template ADL1.4 -> ADL2 (FerroEHR)
# ---------------------------------------------------------------------------
def test_template_convert_adl2_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    calls: list[tuple[str, str]] = []

    async def fake(request, auth, url_base_ext, template_id):
        calls.append((url_base_ext, template_id))
        return {"status_code": 200, "status": "success", "template": {"@class": "A"}}

    monkeypatch.setattr(template_route, "convert_template_adl2_ferroehr", fake)

    response = client.get(
        "/template/adl14/openEHR-EHR-TEMPLATE.t_x.v1/adl2",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"template": {"@class": "A"}}
    # regressione: la conversione è un'estensione FerroEHR, la base passata
    # deve essere la root extensions/v1, non openehr/v1
    assert calls[0][0].endswith("/rest/extensions/v1/")
    assert calls[0][1] == "openEHR-EHR-TEMPLATE.t_x.v1"


def test_template_convert_adl2_su_sessione_ehrbase_restituisce_400(
    client, auth_headers
):
    response = client.get(
        "/template/adl14/openEHR-EHR-TEMPLATE.t_x.v1/adl2", headers=auth_headers
    )

    assert response.status_code == 400


# ---------------------------------------------------------------------------
# terminology lookup (estensione FerroEHR)
# ---------------------------------------------------------------------------
def test_terminology_list_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        terminology_route,
        "get_terminologies_ferroehr",
        result={"status_code": 200, "status": "success", "terminologies": ["openehr"]},
    )

    response = client.get("/terminology/list", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {"terminologies": ["openehr"]}


def test_terminology_list_non_è_un_terminologyid(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        terminology_route,
        "get_terminology_ferroehr",
        error=AssertionError("get_terminology_ferroehr non deve essere chiamata"),
    )
    install(
        monkeypatch,
        terminology_route,
        "get_terminologies_ferroehr",
        result={"status_code": 200, "status": "success", "terminologies": []},
    )

    response = client.get("/terminology/list", headers=ferroehr_auth_headers)

    assert response.status_code == 200


def test_terminology_term_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        terminology_route,
        "get_term_ferroehr",
        result={"status_code": 200, "status": "success", "term": {"code": "at0001"}},
    )

    response = client.get(
        "/terminology/openehr/term/at0001", headers=ferroehr_auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {"term": {"code": "at0001"}}


def test_terminology_subsumes_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        terminology_route,
        "get_subsumes_ferroehr",
        result={"status_code": 200, "status": "success", "subsumes": {"subsumes": True}},
    )

    response = client.get(
        "/terminology/openehr/subsumes?ref_code=at0002&candidate=at0003",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"subsumes": {"subsumes": True}}


def test_terminology_value_set_validate_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        terminology_route,
        "validate_value_set_ferroehr",
        result={"status_code": 200, "status": "success", "validate": {"member": True}},
    )

    response = client.get(
        "/terminology/openehr/value_set/vs0001/validate?candidate_code=at0001",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"validate": {"member": True}}


@pytest.mark.parametrize(
    "url",
    [
        "/terminology/list",
        "/terminology/openehr",
        "/terminology/openehr/term/at0001",
    ],
)
def test_terminology_su_ehrbase_restituisce_400(client, auth_headers, url):
    response = client.get(url, headers=auth_headers)

    assert response.status_code == 400


# ---------------------------------------------------------------------------
# EHR tags e item tags dell'ehr_status (FerroEHR)
# ---------------------------------------------------------------------------
STATUS_ID = "123e4567-e89b-12d3-a456-426614174000::local.ferroehr.org::1"


def test_ehr_tags_usa_la_routine_ferroehr(client, ferroehr_auth_headers, monkeypatch):
    install(
        monkeypatch,
        ehr_route,
        "get_ehr_tags_ferroehr",
        result={"status_code": 200, "status": "success", "tags": {"ccv": []}},
    )

    response = client.get(f"/ehr/{EHR_ID}/tags", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {"tags": {"ccv": []}}


def test_ehrstatus_tags_get_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        ehr_route,
        "get_ehrstatus_tags_ferroehr",
        result={"status_code": 200, "status": "success", "tags": {}},
    )

    response = client.get(
        f"/ehr/{EHR_ID}/ehrstatus/tags?statusid={STATUS_ID}",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"tags": {}}


def test_ehrstatus_tags_put_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        ehr_route,
        "put_ehrstatus_tags_ferroehr",
        result={"status_code": 200, "status": "success", "tags": {"ccv": []}},
    )

    response = client.put(
        f"/ehr/{EHR_ID}/ehrstatus/tags?statusid={STATUS_ID}",
        headers=ferroehr_auth_headers,
        json={"tags": '{"ccv": []}'},
    )

    assert response.status_code == 200
    assert response.json() == {"tags": {"ccv": []}}


def test_ehrstatus_tag_delete_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        ehr_route,
        "delete_ehrstatus_tag_ferroehr",
        result={"status_code": 204, "status": "success", "tags": {}},
    )

    response = client.delete(
        f"/ehr/{EHR_ID}/ehrstatus/tags/ccv?statusid={STATUS_ID}",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"tags": {}}


def test_ehrstatus_tags_put_senza_body_restituisce_400(
    client, ferroehr_auth_headers
):
    response = client.put(
        f"/ehr/{EHR_ID}/ehrstatus/tags?statusid={STATUS_ID}",
        headers=ferroehr_auth_headers,
        json={},
    )

    assert response.status_code == 400


def test_ehr_tags_su_ehrbase_restituisce_400(client, auth_headers):
    """EHRbase non ha tag a livello EHR: lo dice la route stessa."""
    response = client.get(f"/ehr/{EHR_ID}/tags", headers=auth_headers)

    assert response.status_code == 400
    assert "ehr_status" in response.json()["detail"]


def test_ehrstatus_tags_get_su_ehrbase_usa_la_routine_ehrbase(
    client, auth_headers, monkeypatch
):
    install(
        monkeypatch,
        ehr_route,
        "get_ehrstatus_tags_ehrbase",
        result={"status_code": 200, "status": "success", "tags": []},
    )

    response = client.get(
        f"/ehr/{EHR_ID}/ehrstatus/tags?statusid={STATUS_ID}", headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {"tags": []}


# ---------------------------------------------------------------------------
# Query memorizzate (stored queries): famiglia definition/query + query/{name}
# ---------------------------------------------------------------------------
QUERY_NAME = "org.example.local::myquery"


def test_get_query_route_chiama_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    assert_ehrbase_never_called(monkeypatch, query_route, ["get_query_ehrbase"])
    install(
        monkeypatch,
        query_route,
        "get_query_ferroehr",
        result={
            "status_code": 200,
            "status": "success",
            "query": {"name": QUERY_NAME, "version": "1.0.0", "q": "SELECT e"},
        },
    )

    response = client.get(
        f"/query/?queryname={QUERY_NAME}&version=1.0.0",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["query"]["version"] == "1.0.0"


def test_put_query_route_chiama_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    assert_ehrbase_never_called(monkeypatch, query_route, ["put_query_ehrbase"])
    install(
        monkeypatch,
        query_route,
        "put_query_ferroehr",
        result={
            "status_code": 200,
            "status": "success",
            "query": {
                "name": QUERY_NAME,
                "version": "1.0.0",
                "saved": "Tue, 25 Nov 2026 10:00:00 GMT",
                "status": "success",
            },
        },
    )

    response = client.put(
        f"/query/?q=SELECT%20e&queryname={QUERY_NAME}&version=1.0.0&qtype=AQL",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200


@pytest.mark.parametrize("method", ["get", "post"])
def test_runstored_query_route_chiama_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch, method
):
    assert_ehrbase_never_called(
        monkeypatch,
        query_route,
        [
            "runstored_query_get_ehrbase",
            "runstored_query_post_ehrbase",
        ],
    )
    install(
        monkeypatch,
        query_route,
        f"runstored_query_{method}_ferroehr",
        result={
            "status_code": 200,
            "status": "success",
            "query": {"result": [[1]]},
        },
    )

    url = f"/query/runstored?queryname={QUERY_NAME}&version=1.0.0"
    response = (
        client.get(url, headers=ferroehr_auth_headers)
        if method == "get"
        else client.post(url, headers=ferroehr_auth_headers)
    )

    assert response.status_code == 200
    assert response.json() == {"query": {"result": [[1]]}}


def test_put_query_nome_semplice_passa_su_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    """'query2' is registrable on FerroEHR: the route must not reject it.

    The tool used to insist on the EHRbase three-part namespace and answered
    400 'Invalid query name format' before the server was ever called.
    """
    assert_ehrbase_never_called(monkeypatch, query_route, ["put_query_ehrbase"])
    seen = {}

    async def fake(request, auth, url_base, q, queryname, version, qtype):
        seen["queryname"] = queryname
        return {
            "status_code": 200,
            "status": "success",
            "query": {
                "name": queryname,
                "version": version,
                "saved": "Wed, 02 Dec 2026 11:57:19 GMT",
            },
        }

    monkeypatch.setattr(query_route, "put_query_ferroehr", fake)

    response = client.put(
        "/query/?q=SELECT%20e%20FROM%20EHR%20e&queryname=query2&version=1.0.0&qtype=AQL",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert seen["queryname"] == "query2"


def test_put_query_nome_illegale_su_ferroehr_spiega_la_regola(
    client, ferroehr_auth_headers, monkeypatch
):
    assert_ehrbase_never_called(monkeypatch, query_route, ["put_query_ehrbase"])
    install(monkeypatch, query_route, "put_query_ferroehr", result={"query": {}})

    response = client.put(
        "/query/?q=SELECT%20e%20FROM%20EHR%20e"
        "&queryname=query%202&version=1.0.0&qtype=AQL",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 400
    assert "characters" in response.json()["detail"]


def test_delete_admin_query_nome_semplice_passa_su_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    assert_ehrbase_never_called(monkeypatch, admin_route, ["delete_query_admin_ehrbase"])

    async def fake(request, auth, url_base, queryname, version):
        return {
            "status_code": 204,
            "status": "success",
            "query": {"name": queryname, "version": version},
        }

    monkeypatch.setattr(admin_route, "delete_query_admin_ferroehr", fake)

    response = client.delete(
        "/admin/query?queryname=query2&version=1.0.0", headers=ferroehr_auth_headers
    )

    assert response.status_code == 200
    assert response.json()["query"]["name"] == "query2"


# ---------------------------------------------------------------------------
# Demographic contributions e party relationships (FerroEHR)
# ---------------------------------------------------------------------------
CONTRIBUTION_ID = "123e4567-e89b-12d3-a456-426614174000"
RELATIONSHIP_ID = "0c6a65d6-a5b1-4a7a-9d1c-3f2b1a6e7d10"


def test_demographic_contribution_create_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        demographic_route,
        "post_demographic_contribution_ferroehr",
        result={
            "status_code": 201,
            "status": "success",
            "contribution": {"contribution": {}},
        },
    )

    response = client.post(
        "/demographic/contribution",
        headers=ferroehr_auth_headers,
        json={"contribution": '{"contribution": {}}'},
    )

    assert response.status_code == 200
    assert response.json() == {"contribution": {"contribution": {}}}


def test_demographic_contribution_create_senza_body_restituisce_400(
    client, ferroehr_auth_headers
):
    response = client.post(
        "/demographic/contribution", headers=ferroehr_auth_headers, json={}
    )

    assert response.status_code == 400


def test_demographic_contribution_get_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        demographic_route,
        "get_demographic_contribution_ferroehr",
        result={
            "status_code": 200,
            "status": "success",
            "contribution": {"contribution": {"uid": CONTRIBUTION_ID}},
        },
    )

    response = client.get(
        f"/demographic/contribution/{CONTRIBUTION_ID}",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["contribution"]["contribution"]["uid"] == CONTRIBUTION_ID


def test_party_relationship_create_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        demographic_route,
        "post_party_relationship_ferroehr",
        result={
            "status_code": 201,
            "status": "success",
            "relationship": {"relationship": {}},
        },
    )

    response = client.post(
        "/demographic/party_relationship",
        headers=ferroehr_auth_headers,
        json={"relationship": '{"relationship": {}}'},
    )

    assert response.status_code == 200
    assert response.json() == {"relationship": {"relationship": {}}}


def test_party_relationship_get_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        demographic_route,
        "get_party_relationship_ferroehr",
        result={
            "status_code": 200,
            "status": "success",
            "relationship": {"relationship": {"id": RELATIONSHIP_ID}},
        },
    )

    response = client.get(
        f"/demographic/party_relationship/{RELATIONSHIP_ID}",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200


def test_party_relationship_put_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        demographic_route,
        "put_party_relationship_ferroehr",
        result={
            "status_code": 200,
            "status": "success",
            "relationship": {"relationship": {}},
        },
    )

    response = client.put(
        f"/demographic/party_relationship/{RELATIONSHIP_ID}",
        headers=ferroehr_auth_headers,
        json={"relationship": '{"relationship": {}}'},
    )

    assert response.status_code == 200


def test_party_relationship_delete_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        demographic_route,
        "delete_party_relationship_ferroehr",
        result={"status_code": 204, "status": "success", "relationship": {}},
    )

    response = client.delete(
        f"/demographic/party_relationship/{RELATIONSHIP_ID}",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200


def test_reverse_relationships_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        demographic_route,
        "get_reverse_relationships_ferroehr",
        result={
            "status_code": 200,
            "status": "success",
            "relationship": {"relationship": []},
        },
    )

    response = client.get(
        f"/demographic/party/{EHR_ID}/reverse_relationships",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"relationship": {"relationship": []}}


def test_versioned_party_relationship_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        demographic_route,
        "get_versioned_party_relationship_ferroehr",
        result={
            "status_code": 200,
            "status": "success",
            "relationship": {"revision_history": []},
        },
    )

    response = client.get(
        f"/demographic/versioned_party_relationship/{RELATIONSHIP_ID}"
        "?data=versionedhistory",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"relationship": {"revision_history": []}}


def test_versioned_party_relationship_data_invalido_restituisce_400(
    client, ferroehr_auth_headers
):
    response = client.get(
        f"/demographic/versioned_party_relationship/{RELATIONSHIP_ID}"
        "?data=non-una-data",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 400


@pytest.mark.parametrize(
    "method,url",
    [
        ("post", "/demographic/contribution"),
        ("get", f"/demographic/contribution/{CONTRIBUTION_ID}"),
        ("post", "/demographic/party_relationship"),
        ("get", f"/demographic/party_relationship/{RELATIONSHIP_ID}"),
        ("delete", f"/demographic/party_relationship/{RELATIONSHIP_ID}"),
        ("get", f"/demographic/party/{EHR_ID}/reverse_relationships"),
        (
            "get",
            f"/demographic/versioned_party_relationship/{RELATIONSHIP_ID}"
            "?data=versionedhistory",
        ),
    ],
)
def test_relationships_su_ehrbase_restituisce_400(client, auth_headers, method, url):
    response = getattr(client, method)(url, headers=auth_headers)

    assert response.status_code == 400


# ---------------------------------------------------------------------------
# Messaging (export/import come MESSAGE) e cohort: dominio FerroEHR-only
# ---------------------------------------------------------------------------
def test_message_export_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        message_route,
        "post_export_message_ferroehr",
        result={"status_code": 200, "status": "success", "message": {"message": {}}},
    )

    response = client.post(
        "/message/export",
        headers=ferroehr_auth_headers,
        json={"message": '{"message": {}}'},
    )

    assert response.status_code == 200
    assert response.json() == {"message": {"message": {}}}


def test_message_export_senza_body_restituisce_400(client, ferroehr_auth_headers):
    response = client.post("/message/export", headers=ferroehr_auth_headers, json={})

    assert response.status_code == 400


def test_ehr_export_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        message_route,
        "get_ehr_export_ferroehr",
        result={"status_code": 200, "status": "success", "message": {"message": {}}},
    )

    response = client.get(
        f"/message/export/{EHR_ID}", headers=ferroehr_auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {"message": {"message": {}}}


def test_message_import_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    captured = {}

    async def fake(request, auth, url_base, message, ehr_id):
        captured["ehr_id"] = ehr_id
        return {"status_code": 201, "status": "success", "message": {"message": {}}}

    monkeypatch.setattr(message_route, "post_import_message_ferroehr", fake)

    response = client.post(
        f"/message/import?ehr_id={EHR_ID}",
        headers=ferroehr_auth_headers,
        json={"message": '{"message": {}}'},
    )

    assert response.status_code == 200
    assert captured["ehr_id"] == EHR_ID


def test_message_import_ehr_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        message_route,
        "post_import_message_ehr_ferroehr",
        result={
            "status_code": 204,
            "status": "success",
            "message": {"status": "success", "action": f"Imported message into EHR {EHR_ID}"},
        },
    )

    response = client.post(
        f"/message/import/{EHR_ID}",
        headers=ferroehr_auth_headers,
        json={"message": '{"message": {}}'},
    )

    assert response.status_code == 200
    assert response.json()["message"]["action"] == f"Imported message into EHR {EHR_ID}"


@pytest.mark.parametrize(
    "method,url",
    [
        ("post", "/message/export"),
        ("get", f"/message/export/{EHR_ID}"),
        ("post", "/message/import"),
        ("post", f"/message/import/{EHR_ID}"),
    ],
)
def test_message_su_ehrbase_restituisce_400(client, auth_headers, method, url):
    if method == "get":
        response = client.get(url, headers=auth_headers)
    else:
        response = getattr(client, method)(
            url, headers=auth_headers, json={"message": "{}"}
        )

    assert response.status_code == 400


COHORT_BODY = (
    '{"q": "SELECT c/uid/value FROM EHR e CONTAINS COMPOSITION c",'
    ' "cohort": [{"name": "city", "value": "Groningen"}],'
    ' "purpose": "secondary-use"}'
)


def test_cohort_usa_la_routine_ferroehr_sotto_la_base_extensions(
    client, ferroehr_auth_headers, monkeypatch
):
    calls = []

    async def fake(request, auth, url_base_ext, cohort):
        calls.append((url_base_ext, cohort))
        return {"status_code": 200, "status": "success", "query": {"result": []}}

    monkeypatch.setattr(query_route, "post_cohort_ferroehr", fake)

    response = client.post(
        "/query/cohort",
        headers=ferroehr_auth_headers,
        json={"cohort": COHORT_BODY},
    )

    assert response.status_code == 200
    assert response.json() == {"query": {"result": []}}
    # il cohort è un'estensione FerroEHR: sotto la base openEHR lo stesso
    # path verrebbe letto come una stored query chiamata "cohort"
    assert calls[0][0].endswith("/rest/extensions/v1/")
    assert json.loads(calls[0][1]) == json.loads(COHORT_BODY)


def test_cohort_un_body_solo_aql_spiega_che_il_cohort_manca(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        query_route,
        "post_cohort_ferroehr",
        error=AssertionError("un body senza cohort non deve raggiungere il server"),
    )

    response = client.post(
        "/query/cohort",
        headers=ferroehr_auth_headers,
        json={"cohort": '{"q": "SELECT c from EHR e CONTAINS COMPOSITION c"}'},
    )

    assert response.status_code == 400
    assert "needs a cohort" in response.json()["detail"]


def test_cohort_un_body_non_json_e_un_400_con_la_causa(
    client, ferroehr_auth_headers
):
    response = client.post(
        "/query/cohort", headers=ferroehr_auth_headers, json={"cohort": "{oops"}
    )

    assert response.status_code == 400
    assert "not valid JSON" in response.json()["detail"]


def test_cohort_il_404_del_server_porta_il_motivo(
    client, ferroehr_auth_headers, monkeypatch
):
    """La superficie cohort è spenta finché il server non lega dei predicati:
    l'utente deve leggere quello, non un errore generico del tool."""
    install(
        monkeypatch,
        query_route,
        "post_cohort_ferroehr",
        error=HTTPException(
            status_code=404,
            detail="HTTP Error: cohort queries are not configured on this server",
        ),
    )

    response = client.post(
        "/query/cohort",
        headers=ferroehr_auth_headers,
        json={"cohort": COHORT_BODY},
    )

    assert response.status_code == 404
    assert (
        response.json()["query"]["detail"]
        == "HTTP Error: cohort queries are not configured on this server"
    )


def test_cohort_senza_body_restituisce_400(client, ferroehr_auth_headers):
    response = client.post("/query/cohort", headers=ferroehr_auth_headers, json={})

    assert response.status_code == 400


def test_cohort_su_ehrbase_restituisce_400(client, auth_headers):
    response = client.post(
        "/query/cohort", headers=auth_headers, json={"cohort": '{"q": "x"}'}
    )

    assert response.status_code == 400


# ---------------------------------------------------------------------------
# Admin extensions (report, marks, dump/load, party): FerroEHR-only
# ---------------------------------------------------------------------------
def test_delete_party_admin_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        admin_extensions_route,
        "delete_party_admin_ferroehr",
        result={
            "status_code": 204,
            "status": "success",
            "party": {"party": f"Party {EHR_ID} deleted successfully."},
        },
    )

    response = client.delete(
        f"/admin/party/{EHR_ID}", headers=ferroehr_auth_headers
    )

    assert response.status_code == 200
    assert response.json()["party"]["party"] == f"Party {EHR_ID} deleted successfully."


def test_report_count_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    captured = {}

    async def fake(request, auth, url_base_management, a_service, time_interval):
        captured["a_service"] = a_service
        captured["time_interval"] = time_interval
        return {"status_code": 200, "status": "success", "count": "42"}

    monkeypatch.setattr(
        admin_extensions_route,
        "get_report_contribution_count_admin_ferroehr",
        fake,
    )

    response = client.get(
        "/admin/report/contribution/count?a_service=svc&time_interval=2024-01-01",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"count": "42"}
    assert captured == {"a_service": "svc", "time_interval": "2024-01-01"}


def test_marks_get_passa_ehr_id(client, ferroehr_auth_headers, monkeypatch):
    captured = {}

    async def fake(request, auth, url_base_management, ehr_id):
        captured["ehr_id"] = ehr_id
        return {"status_code": 200, "status": "success", "mark": {"delay": "P30D"}}

    monkeypatch.setattr(admin_extensions_route, "get_access_delay_admin_ferroehr", fake)

    response = client.get(
        f"/admin/access-delay?ehr_id={EHR_ID}", headers=ferroehr_auth_headers
    )

    assert response.status_code == 200
    assert captured["ehr_id"] == EHR_ID
    assert response.json()["mark"] == {"delay": "P30D"}


def test_marks_post_passa_il_body(client, ferroehr_auth_headers, monkeypatch):
    captured = {}

    async def fake(request, auth, url_base_management, body):
        captured["body"] = body
        return {"status_code": 204, "status": "success", "mark": {"action": "Restriction set"}}

    monkeypatch.setattr(admin_extensions_route, "post_restriction_admin_ferroehr", fake)

    response = client.post(
        "/admin/restriction",
        headers=ferroehr_auth_headers,
        json={"body": '{"ehr_id": "x"}'},
    )

    assert response.status_code == 200
    assert captured["body"] == '{"ehr_id": "x"}'
    assert response.json()["mark"]["action"] == "Restriction set"


def test_retention_policy_put_usa_la_routine_ferroehr(
    client, ferroehr_auth_headers, monkeypatch
):
    install(
        monkeypatch,
        admin_extensions_route,
        "put_retention_policy_admin_ferroehr",
        result={
            "status_code": 204,
            "status": "success",
            "mark": {"status": "success", "action": "Retention policy set"},
        },
    )

    response = client.put(
        "/admin/retention/policy",
        headers=ferroehr_auth_headers,
        json={"body": '{"policy": "10y"}'},
    )

    assert response.status_code == 200
    assert response.json()["mark"]["action"] == "Retention policy set"


def test_dump_usa_la_routine_ferroehr(client, ferroehr_auth_headers, monkeypatch):
    install(
        monkeypatch,
        admin_extensions_route,
        "post_dump_admin_ferroehr",
        result={"status_code": 200, "status": "success", "dump": {"dumped": 3}},
    )

    response = client.post(
        "/admin/dump", headers=ferroehr_auth_headers, json={"body": '{"ehrs": []}'}
    )

    assert response.status_code == 200
    assert response.json() == {"dump": {"dumped": 3}}


def test_marks_post_senza_body_restituisce_400(client, ferroehr_auth_headers):
    response = client.post("/admin/restriction", headers=ferroehr_auth_headers, json={})

    assert response.status_code == 400


@pytest.mark.parametrize(
    "method,url",
    [
        ("delete", f"/admin/party/{EHR_ID}"),
        ("get", "/admin/report/composition_version/count"),
        ("get", "/admin/report/contribution"),
        ("get", "/admin/report/contribution/count"),
        ("get", "/admin/report/versioned_composition/count"),
        ("get", "/admin/access-delay"),
        ("post", "/admin/access-delay"),
        ("post", "/admin/access-delay/release"),
        ("get", "/admin/access-opt-out"),
        ("post", "/admin/access-opt-out"),
        ("post", "/admin/access-opt-out/reverse"),
        ("get", "/admin/access-restriction"),
        ("post", "/admin/access-restriction"),
        ("post", "/admin/access-restriction/lift"),
        ("get", "/admin/restriction"),
        ("post", "/admin/restriction"),
        ("post", "/admin/restriction/lift"),
        ("get", "/admin/retention/policy"),
        ("put", "/admin/retention/policy"),
        ("post", "/admin/dump"),
        ("post", "/admin/load"),
    ],
)
def test_admin_extensions_su_ehrbase_restituisce_400(client, auth_headers, method, url):
    if method == "get":
        response = client.get(url, headers=auth_headers)
    elif method == "delete":
        response = client.delete(url, headers=auth_headers)
    else:
        response = getattr(client, method)(
            url, headers=auth_headers, json={"body": "{}"}
        )

    assert response.status_code == 400


def test_get_directory_204_restituisce_folder_nullo(
    client, ferroehr_auth_headers, fake_redis, monkeypatch
):
    # Regressione: dopo una cancellazione logica FerroEHR risponde 204 e la
    # route non deve esplodere in un 500 cercando di parsare un body vuoto.
    assert_ehrbase_never_called(
        monkeypatch, ehr_route, ["get_directory_ehrbase"]
    )
    install(
        monkeypatch,
        ehr_route,
        "get_directory_ferroehr",
        result={"status_code": 204, "status": "success", "json": None},
    )

    response = client.get(
        f"/ehr/{EHR_ID}/directory",
        params={"format": "json"},
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"folder": None}


# ---------------------------------------------------------------------------
# cache Redis dei popup: una definizione conservata o cancellata rende la
# lista in Redis falsa, quindi la rotta la elimina invece di correggerla
# ---------------------------------------------------------------------------
def test_template_adl2_post_cancella_le_cache_dei_popup(
    client, ferroehr_auth_headers, fake_redis, monkeypatch
):
    fake_redis.seed_list("key_templates_adl2", ["t1 # c1"])
    fake_redis.seed_list("key_archetypes_adl2", ["openEHR-EHR-CLUSTER.x.v1.0.0"])
    install(
        monkeypatch,
        template_route,
        "post_template_adl2_ferroehr",
        result={"status_code": 201, "status": "success"},
    )

    response = client.post(
        "/template/?adl=adl2",
        headers=ferroehr_auth_headers,
        json={"template": "template openEHR-EHR-TEMPLATE.t_x.v1\n"},
    )

    assert response.status_code == 200
    # l'upload adl2 accetta qualsiasi artefatto: entrambe le liste ADL 2
    assert fake_redis.get_list("key_templates_adl2") == []
    assert fake_redis.get_list("key_archetypes_adl2") == []


def test_template_adl14_post_cancella_la_cache_dei_template(
    client, ferroehr_auth_headers, fake_redis, monkeypatch
):
    fake_redis.seed_list("key_templates", ['{"template_id": "t1"}'])
    install(
        monkeypatch,
        template_route,
        "post_template_ferroehr",
        result={"status_code": 201, "status": "success"},
    )

    response = client.post(
        "/template/?adl=adl1.4",
        headers=ferroehr_auth_headers,
        json={
            "template": (
                '<template xmlns="http://schemas.openehr.org/v1">'
                "<template_id><value>t1</value></template_id>"
                "</template>"
            )
        },
    )

    assert response.status_code == 200
    assert fake_redis.get_list("key_templates") == []


def test_archetype_adl14_post_cancella_la_cache_degli_archetypes(
    client, ferroehr_auth_headers, fake_redis, monkeypatch
):
    fake_redis.seed_list("key_archetypes_adl14", ["openEHR-EHR-CLUSTER.old.v1.0.0"])
    install(
        monkeypatch,
        archetype_route,
        "post_archetype_adl14_ferroehr",
        result={
            "status_code": 201,
            "status": "success",
            "archetype": {"status": "success"},
            "archetypeid": "openEHR-EHR-CLUSTER.x.v1.0.0",
        },
    )

    response = client.post(
        "/archetype/adl14", headers=ferroehr_auth_headers, json={"archetype": "archetype foo"}
    )

    assert response.status_code == 200
    assert fake_redis.get_list("key_archetypes_adl14") == []


def test_archetype_adl14_delete_cancella_la_cache_degli_archetypes(
    client, ferroehr_auth_headers, fake_redis, monkeypatch
):
    fake_redis.seed_list("key_archetypes_adl14", ["openEHR-EHR-CLUSTER.x.v1.0.0"])
    install(
        monkeypatch,
        archetype_route,
        "delete_archetype_adl14_ferroehr",
        result={"status_code": 204, "status": "success", "archetype": {"status": "success"}},
    )

    response = client.delete(
        "/archetype/adl14/openEHR-EHR-CLUSTER.x.v1.0.0", headers=ferroehr_auth_headers
    )

    assert response.status_code == 200
    assert fake_redis.get_list("key_archetypes_adl14") == []


def test_artefact_adl2_delete_cancella_entrambe_le_liste_adl2(
    client, ferroehr_auth_headers, fake_redis, monkeypatch
):
    fake_redis.seed_list("key_archetypes_adl2", ["openEHR-EHR-CLUSTER.x.v1.0.0"])
    fake_redis.seed_list("key_templates_adl2", ["t1 # c1"])
    install(
        monkeypatch,
        archetype_route,
        "delete_artefact_adl2_ferroehr",
        result={"status_code": 204, "status": "success", "artefact": {"status": "success"}},
    )

    response = client.delete(
        "/archetype/artefact/adl2/openEHR-EHR-CLUSTER.x.v1.0.0",
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert fake_redis.get_list("key_archetypes_adl2") == []
    assert fake_redis.get_list("key_templates_adl2") == []
