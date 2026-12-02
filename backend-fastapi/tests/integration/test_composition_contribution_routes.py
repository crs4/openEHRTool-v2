"""Integration test per le route composition e contribution."""

from __future__ import annotations

from fastapi import HTTPException

from app.routes.composition import composition as composition_route
from app.routes.contribution import contribution as contribution_route
from tests.integration.support import install, log_lines

EHR_ID = "123e4567-e89b-12d3-a456-426614174000"
COMPOSITION_VID = f"{EHR_ID}::local.ehrbase.org::1"


# --- composition -----------------------------------------------------------


def test_post_composition_success_aggiorna_key_compositions(
    client, auth_headers, fake_redis, monkeypatch
):
    install(
        monkeypatch,
        composition_route,
        "post_composition_ehrbase",
        result={
            "compositionid": "c-1",
            "composition": {"uid": "c-1::local.ehrbase.org::1"},
        },
    )

    response = client.post(
        "/composition/",
        params={"ehrid": EHR_ID, "templateid": "tpl1", "format": "json"},
        json={"composition": '{"a": 1}'},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"composition": {"uid": "c-1::local.ehrbase.org::1"}}
    assert "c-1 # " + EHR_ID in fake_redis.get_list("key_compositions")


def test_post_composition_json_non_valido_restituisce_400(client, auth_headers):
    response = client.post(
        "/composition/",
        params={"ehrid": EHR_ID, "templateid": "tpl1", "format": "json"},
        json={"composition": "non-json"},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Unable to read composition"


def test_post_composition_formato_invalido_restituisce_400(client, auth_headers):
    response = client.post(
        "/composition/",
        params={"ehrid": EHR_ID, "templateid": "tpl1", "format": "inessistente"},
        json={"composition": "{}"},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert "Invalid composition enum value" in response.json()["detail"]


def test_post_composition_4xx_restituisce_lo_status(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        composition_route,
        "post_composition_ehrbase",
        error=HTTPException(status_code=422, detail="validation failed"),
    )

    response = client.post(
        "/composition/",
        params={"ehrid": EHR_ID, "templateid": "tpl1", "format": "json"},
        json={"composition": "{}"},
        headers=auth_headers,
    )

    assert response.status_code == 422
    assert response.json()["composition"]["detail"] == "validation failed"


def test_post_composition_errore_generico_restituisce_500(client, auth_headers, monkeypatch):
    # Regressione: get_exception_status_code su eccezione generica non deve esplodere.
    install(
        monkeypatch,
        composition_route,
        "post_composition_ehrbase",
        error=RuntimeError("boom"),
    )

    response = client.post(
        "/composition/",
        params={"ehrid": EHR_ID, "templateid": "tpl1", "format": "json"},
        json={"composition": "{}"},
        headers=auth_headers,
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Server error during post_composition"


def test_get_composition_passa_il_templateid_al_layer_di_backend(
    client, auth_headers, monkeypatch
):
    """Il FLAT di FerroEHR richiede il template id: la route deve inoltrarlo."""
    seen = {}

    async def fake(
        request, auth, url_base, url_base_ecis, compositionid, ehrid,
        format, ehrbase_version, templateid,
    ):
        seen.update(
            {"compositionid": compositionid, "format": format, "templateid": templateid}
        )
        return {"composition": {"uid": COMPOSITION_VID}}

    monkeypatch.setattr(composition_route, "get_composition_ehrbase", fake)

    response = client.get(
        f"/composition/{COMPOSITION_VID}",
        params={
            "ehrid": EHR_ID,
            "format": "flat",
            "templateid": "openEHR-EHR-COMPOSITION.t_x.v1.0.0",
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert seen["templateid"] == "openEHR-EHR-COMPOSITION.t_x.v1.0.0"
    assert seen["format"] == "flat"


def test_get_composition_senza_templateid_arriva_il_400_del_layer(
    client, ferroehr_auth_headers, monkeypatch
):
    """Nessun HTTP verso il server: il 400 nasce dal controllo locale."""
    install(
        monkeypatch,
        composition_route,
        "get_composition_ehrbase",
        error=AssertionError("get_composition_ehrbase non deve essere chiamata"),
    )

    response = client.get(
        f"/composition/{EHR_ID}",
        params={"ehrid": EHR_ID, "format": "flat"},
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 400
    assert "templateid is required for flat" in response.json()["composition"]["detail"]


def test_get_composition_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        composition_route,
        "get_composition_ehrbase",
        result={"composition": {"uid": COMPOSITION_VID}},
    )

    response = client.get(
        f"/composition/{COMPOSITION_VID}",
        params={"ehrid": EHR_ID, "format": "json"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"composition": {"uid": COMPOSITION_VID}}
    assert any("retrieved successfully" in line for line in log_lines(fake_redis))


def test_get_composition_404_cancella_la_voce_stantia_della_sidebar(
    client, auth_headers, fake_redis, monkeypatch
):
    """Un id che il server non conosce non deve restare proponibile in sidebar."""
    install(
        monkeypatch,
        composition_route,
        "get_composition_ehrbase",
        error=HTTPException(status_code=404, detail="COMPOSITION not found"),
    )
    fake_redis.rpush("key_compositions", f"{COMPOSITION_VID} # {EHR_ID}")

    response = client.get(
        f"/composition/{COMPOSITION_VID}",
        params={"ehrid": EHR_ID, "format": "json"},
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert fake_redis.get_list("key_compositions") == []


def test_get_composition_id_non_valido_restituisce_400(client, auth_headers):
    response = client.get(
        "/composition/id-non-valido",
        params={"ehrid": EHR_ID, "format": "json"},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid compositionid"


def test_get_composition_senza_format_restituisce_400(client, auth_headers):
    # format è dichiarato opzionale nella route: senza, il validatore deve
    # rispondere 400 (prima dell'fix era un 500 su None.lower()).
    response = client.get(
        f"/composition/{COMPOSITION_VID}",
        params={"ehrid": EHR_ID},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert "Invalid composition enum value" in response.json()["composition"]["detail"]


def test_get_composition_404_restituisce_lo_status(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        composition_route,
        "get_composition_ehrbase",
        error=HTTPException(status_code=404, detail="not found"),
    )

    response = client.get(
        f"/composition/{COMPOSITION_VID}",
        params={"ehrid": EHR_ID, "format": "json"},
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json()["composition"]["detail"] == "not found"


def test_put_composition_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        composition_route,
        "put_composition_ehrbase",
        result={
            "compositionvid": COMPOSITION_VID,
            "composition": {"uid": COMPOSITION_VID},
        },
    )

    response = client.put(
        f"/composition/{COMPOSITION_VID}",
        params={"ehrid": EHR_ID, "templateid": "tpl1", "format": "json"},
        json={"composition": '{"a": 2}'},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"composition": {"uid": COMPOSITION_VID}}
    assert f"{COMPOSITION_VID} # {EHR_ID}" in fake_redis.get_list("key_compositions")


def test_put_composition_vid_non_valido_restituisce_400(client, auth_headers):
    response = client.put(
        "/composition/id-non-valido",
        params={"ehrid": EHR_ID, "templateid": "tpl1", "format": "json"},
        json={"composition": "{}"},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid composition versioned id format"


def test_get_example_composition_success(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        composition_route,
        "get_example_composition_ehrbase",
        result={"composition": {"example": True}},
    )

    response = client.get(
        "/composition/example",
        params={"templateid": "tpl1", "format": "flat"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"composition": {"example": True}}


def test_delete_composition_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        composition_route,
        "delete_composition_ehrbase",
        result={"composition": "deleted"},
    )

    response = client.delete(
        f"/composition/{COMPOSITION_VID}",
        params={"ehrid": EHR_ID},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"composition": "deleted"}
    assert any("deleted successfully" in line for line in log_lines(fake_redis))


def test_delete_composition_cancella_la_voce_dalla_sidebar(client, auth_headers, fake_redis, monkeypatch):
    """La barra laterale legge key_compositions: una voce cancellata deve sparire."""
    install(
        monkeypatch,
        composition_route,
        "delete_composition_ehrbase",
        result={"composition": "deleted"},
    )
    fake_redis.rpush("key_compositions", f"{COMPOSITION_VID} # {EHR_ID}")

    response = client.delete(
        f"/composition/{COMPOSITION_VID}",
        params={"ehrid": EHR_ID},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert fake_redis.get_list("key_compositions") == []


def test_composition_senza_token_restituisce_401(client):
    assert client.get(f"/composition/{COMPOSITION_VID}").status_code == 401


BATCH_PARAMS = {
    "templateid": "tpl1",
    "format": "json",
    "check": "false",
    "method": "sameehrid",
    "onthefly": "false",
}


def test_post_batch_sameehrid_success_aggiorna_key_compositions(
    client, auth_headers, fake_redis, monkeypatch
):
    install(
        monkeypatch,
        composition_route,
        "post_batch_composition_ehrbase",
        result={
            "ehrid": EHR_ID,
            "compositionids": ["c-1", "c-2"],
            "composition": {"compositionids": ["c-1", "c-2"]},
        },
    )

    response = client.post(
        "/composition/batch",
        params={**BATCH_PARAMS, "ehrid": EHR_ID},
        json={"compositions": ['{"a": 1}', '{"a": 2}']},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"composition": {"compositionids": ["c-1", "c-2"]}}
    assert fake_redis.get_list("key_compositions") == [
        "c-1 # " + EHR_ID,
        "c-2 # " + EHR_ID,
    ]


def test_post_batch_differentehrid_success_aggiorna_key_compositions(
    client, auth_headers, fake_redis, monkeypatch
):
    install(
        monkeypatch,
        composition_route,
        "post_batch_composition_ehrbase",
        result={
            "ehrids": ["e-1", "e-2"],
            "compositionids": ["c-1", "c-2"],
            "composition": {"compositionids": ["c-1", "c-2"]},
        },
    )

    response = client.post(
        "/composition/batch",
        params={**BATCH_PARAMS, "method": "differentehrid"},
        json={"compositions": ['{"a": 1}', '{"a": 2}']},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert fake_redis.get_list("key_compositions") == ["c-1 # e-1", "c-2 # e-2"]


def test_post_batch_composizione_non_valida_restituisce_400(client, auth_headers):
    response = client.post(
        "/composition/batch",
        params={**BATCH_PARAMS, "ehrid": EHR_ID},
        json={"compositions": ['{"a": 1}', "non-json"]},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Unable to read composition 1"


def test_post_batch_ehrid_non_valido_restituisce_400(client, auth_headers):
    response = client.post(
        "/composition/batch",
        params={**BATCH_PARAMS, "ehrid": "non-è-un-uuid"},
        json={"compositions": ['{"a": 1}']},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid ehrid"


def test_post_batch_senza_ehr_restituisce_400(client, auth_headers, monkeypatch):
    # il layer segnala che non ci sono EHR da riusare: il 400 arriva al client
    install(
        monkeypatch,
        composition_route,
        "post_batch_composition_ehrbase",
        error=HTTPException(
            status_code=400,
            detail="No EHR available on the server: create an EHR first or use onthefly=true",
        ),
    )

    response = client.post(
        "/composition/batch",
        params={**BATCH_PARAMS, "method": "differentehrid"},
        json={"compositions": ['{"a": 1}']},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert "No EHR available" in response.json()["composition"]["detail"]


# --- contribution ----------------------------------------------------------


def test_post_contribution_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        contribution_route,
        "post_contribution_ehrbase",
        result={
            "contributionid": "ctr-1",
            "contribution": {"uid": "ctr-1::local.ehrbase.org::1"},
        },
    )

    response = client.post(
        "/contribution/",
        params={"ehrid": EHR_ID, "format": "json"},
        json={"contribution": '{"a": 1}'},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"contribution": {"uid": "ctr-1::local.ehrbase.org::1"}}
    assert any("posted successfully" in line for line in log_lines(fake_redis))


def test_post_contribution_json_non_valido_restituisce_400(client, auth_headers):
    response = client.post(
        "/contribution/",
        params={"ehrid": EHR_ID, "format": "json"},
        json={"contribution": "non-json"},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Unable to read contribution"


def test_get_contribution_success(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        contribution_route,
        "get_contribution_ehrbase",
        result={"contribution": {"uid": "ctr-1::local.ehrbase.org::1"}},
    )

    response = client.get(
        f"/contribution/{COMPOSITION_VID}",
        params={"ehrid": EHR_ID, "format": "json"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"contribution": {"uid": "ctr-1::local.ehrbase.org::1"}}


def test_get_contribution_id_non_valido_restituisce_400(client, auth_headers):
    response = client.get(
        "/contribution/id-non-valido",
        params={"ehrid": EHR_ID, "format": "json"},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid contributionid"


def test_contribution_senza_token_restituisce_401(client):
    assert client.get(f"/contribution/{COMPOSITION_VID}").status_code == 401
