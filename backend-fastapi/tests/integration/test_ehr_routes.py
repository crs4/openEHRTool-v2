"""Integration test per le route EHR."""

from __future__ import annotations

from fastapi import HTTPException

from app.routes.ehr import ehr as ehr_route
from tests.integration.support import install, log_lines

EHR_ID = "123e4567-e89b-12d3-a456-426614174000"
VERSIONED_EHR_STATUS_ID = f"{EHR_ID}::local.ehrbase.org::1"


def test_get_ehr_by_ehrid_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        ehr_route,
        "get_ehr_by_ehrid_ehrbase",
        result={"ehr": {"ehr_id": {"value": EHR_ID}}},
    )

    response = client.get(f"/ehr/{EHR_ID}", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"ehr": {"ehr_id": {"value": EHR_ID}}}
    assert any("retrieved successfully" in line for line in log_lines(fake_redis))


def test_get_ehr_by_ehrid_4xx_restituisce_lo_status(
    client, auth_headers, fake_redis, monkeypatch
):
    install(
        monkeypatch,
        ehr_route,
        "get_ehr_by_ehrid_ehrbase",
        error=HTTPException(status_code=404, detail="not found"),
    )

    response = client.get(f"/ehr/{EHR_ID}", headers=auth_headers)

    assert response.status_code == 404
    assert response.json()["ehr"]["detail"] == "not found"
    assert any("could not be retrieved" in line for line in log_lines(fake_redis))


def test_get_ehr_by_ehrid_errore_generico_restituisce_500_json(
    client, auth_headers, monkeypatch
):
    # Regressione: e.status_code su un'eccezione generica non deve rompere la route.
    install(
        monkeypatch,
        ehr_route,
        "get_ehr_by_ehrid_ehrbase",
        error=RuntimeError("boom"),
    )

    response = client.get(f"/ehr/{EHR_ID}", headers=auth_headers)

    assert response.status_code == 500
    assert response.json()["detail"] == "Server error during get_ehr_by_ehrid"


def test_get_ehr_by_ehrid_id_non_valido_restituisce_422(client, auth_headers):
    response = client.get("/ehr/non-un-uuid", headers=auth_headers)

    assert response.status_code == 422


def test_get_ehrstatus_success(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        ehr_route,
        "get_ehrstatus_ehrbase",
        result={"ehrstatus": {"status": "ok"}},
    )

    response = client.get(f"/ehr/{EHR_ID}/ehrstatus", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"ehrstatus": {"status": "ok"}}


def test_get_ehrstatus_con_data_restituisce_400(client, auth_headers):
    response = client.get(
        f"/ehr/{EHR_ID}/ehrstatus",
        params={"data": "ne-data-ne-versione"},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid data"


def test_get_ehrstatus_con_versionedid_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        ehr_route,
        "get_ehrstatus_ehrbase",
        result={"ehrstatus": {"name": "ehrstatus"}},
    )

    response = client.get(
        f"/ehr/{EHR_ID}/ehrstatus",
        params={"data": VERSIONED_EHR_STATUS_ID},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"ehrstatus": {"name": "ehrstatus"}}
    assert any(
        f"versionedId={VERSIONED_EHR_STATUS_ID} retrieved successfully" in line
        for line in log_lines(fake_redis)
    )


def test_get_ehrstatus_con_data_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        ehr_route,
        "get_ehrstatus_ehrbase",
        result={"ehrstatus": {"name": "ehrstatus"}},
    )

    response = client.get(
        f"/ehr/{EHR_ID}/ehrstatus",
        params={"data": "2026-01-01T00:00:00Z"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert any(
        "and date=2026-01-01T00:00:00Z retrieved successfully" in line
        for line in log_lines(fake_redis)
    )


def test_post_ehr_by_ehrstatus_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        ehr_route,
        "post_ehr_by_ehrstatus_ehrbase",
        result={"ehrid": EHR_ID},
    )

    response = client.post(
        "/ehr/ehrstatus", json={"ehrstatus": '{"name": "ehrstatus"}'}, headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {"ehr": f"Successfully posted ehrstatus. ehrid={EHR_ID}"}
    assert EHR_ID in fake_redis.get_list("key_ehrs")


def test_post_ehr_by_ehrstatus_json_non_valido_restituisce_400(client, auth_headers):
    response = client.post(
        "/ehr/ehrstatus", json={"ehrstatus": "non-json"}, headers=auth_headers
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid JSON"


def test_put_ehrstatus_success(client, auth_headers, fake_redis, monkeypatch):
    install(monkeypatch, ehr_route, "put_ehrstatus_ehrbase", result={})

    response = client.put(
        "/ehr/ehrstatus",
        json={
            "ehrstatus": "{}",
            "ehrid": EHR_ID,
            "ehrstatusVersionedId": VERSIONED_EHR_STATUS_ID,
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert EHR_ID in response.json()["ehr"]
    assert any("posted successfully" in line for line in log_lines(fake_redis))


def test_put_ehrstatus_json_non_valido_restituisce_400(client, auth_headers):
    response = client.put(
        "/ehr/ehrstatus",
        json={
            "ehrstatus": "non-json",
            "ehrid": EHR_ID,
            "ehrstatusVersionedId": VERSIONED_EHR_STATUS_ID,
        },
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid JSON"


def test_post_ehr_senza_ehrid_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        ehr_route,
        "post_ehr_by_ehrid_ehrbase",
        result={"ehrid": EHR_ID, "ehr": {"ehr_id": {"value": EHR_ID}}},
    )

    response = client.post("/ehr/", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"ehr": {"ehr_id": {"value": EHR_ID}}}
    assert EHR_ID in fake_redis.get_list("key_ehrs")


def test_ehr_senza_token_restituisce_401(client):
    assert client.get(f"/ehr/{EHR_ID}").status_code == 401


# --- directory -------------------------------------------------------------


def test_post_directory_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        ehr_route,
        "post_directory_ehrbase",
        result={"json": {"folders": {}}},
    )

    response = client.post(
        f"/ehr/{EHR_ID}/directory",
        json={"directory": '{"folders": {}}'},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"folder": {"folders": {}}}
    assert any("posted successfully" in line for line in log_lines(fake_redis))


def test_post_directory_json_non_valido_restituisce_400(client, auth_headers):
    response = client.post(
        f"/ehr/{EHR_ID}/directory",
        json={"directory": "non-json"},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid JSON"


def test_put_directory_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        ehr_route,
        "put_directory_ehrbase",
        result={"json": {"folders": {"a": {}}}},
    )

    response = client.put(
        f"/ehr/{EHR_ID}/directory",
        json={
            "directory": '{"folders": {"a": {}}}',
            "directoryVersionedId": VERSIONED_EHR_STATUS_ID,
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"folder": {"folders": {"a": {}}}}
    assert any("updated successfully" in line for line in log_lines(fake_redis))


def test_get_directory_success(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        ehr_route,
        "get_directory_ehrbase",
        result={"json": {"folders": {}}},
    )

    response = client.get(
        f"/ehr/{EHR_ID}/directory", params={"format": "json"}, headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {"folder": {"folders": {}}}


def test_get_directory_formato_invalido_restituisce_400(client, auth_headers):
    response = client.get(
        f"/ehr/{EHR_ID}/directory",
        params={"format": "inessistente"},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert "Invalid enum value" in response.json()["detail"]


def test_get_directory_data_non_valido_restituisce_400(client, auth_headers):
    response = client.get(
        f"/ehr/{EHR_ID}/directory",
        params={"format": "json", "data": "ne-data-ne-versione"},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid data"


def test_delete_directory_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        ehr_route,
        "delete_directory_ehrbase",
        result={"json": {"folders": {}}},
    )

    response = client.delete(
        f"/ehr/{EHR_ID}/directory",
        params={"directoryversionedId": VERSIONED_EHR_STATUS_ID},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"folder": {"folders": {}}}
    assert any("deleted successfully" in line for line in log_lines(fake_redis))


def test_delete_directory_id_non_valido_restituisce_400(client, auth_headers):
    # Regressione: VersionedObjectId come query param causava un 500 non gestito.
    response = client.delete(
        f"/ehr/{EHR_ID}/directory",
        params={"directoryversionedId": "id-non-valido"},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid directoryversionedId"
