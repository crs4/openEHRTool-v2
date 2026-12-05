"""Integration test per le route admin."""

from __future__ import annotations

from fastapi import HTTPException

from app.routes.admin import admin as admin_route
from tests.integration.support import install, log_lines

EHR_ID = "123e4567-e89b-12d3-a456-426614174000"
TEMPLATE_XML = (
    '<template xmlns="http://schemas.openehr.org/v1">'
    "<template_id><value>tpl1</value></template_id>"
    "</template>"
)


def test_get_admin_status_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        admin_route,
        "get_status_admin_ehrbase",
        result={"message": "user has admin permissions"},
    )

    response = client.get("/admin/status", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"status": "user has admin permissions"}
    assert any("has admin permissions" in line for line in log_lines(fake_redis))


def test_get_admin_status_403_restituisce_lo_status(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        admin_route,
        "get_status_admin_ehrbase",
        error=HTTPException(status_code=403, detail="forbidden"),
    )

    response = client.get("/admin/status", headers=auth_headers)

    assert response.status_code == 403
    assert response.json()["status"]["detail"] == "forbidden"
    assert any("does not have admin permissions" in line for line in log_lines(fake_redis))


def test_get_admin_status_errore_generico_restituisce_500(client, auth_headers, monkeypatch):
    # Regressione: get_exception_status_code su eccezione generica non deve esplodere.
    install(
        monkeypatch, admin_route, "get_status_admin_ehrbase", error=RuntimeError("boom")
    )

    response = client.get("/admin/status", headers=auth_headers)

    assert response.status_code == 500
    assert response.json()["detail"] == "Server error during get_admin_status"


def test_put_admin_template_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        admin_route,
        "put_template_admin_ehrbase",
        result={"status": "updated"},
    )

    response = client.put(
        "/admin/template", json={"template": TEMPLATE_XML}, headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {"template": {"template_id": "tpl1", "status": "updated"}}
    assert any("template tpl1 updated successfully" in line for line in log_lines(fake_redis))


def test_put_admin_template_xml_non_valido_restituisce_400(client, auth_headers):
    response = client.put(
        "/admin/template", json={"template": "<non-xml"}, headers=auth_headers
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Unable to read template id from template"


def test_delete_admin_template_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        admin_route,
        "delete_template_admin_ehrbase",
        result={"template": "tpl1 deleted"},
    )

    response = client.delete(
        "/admin/template", params={"template_name": "tpl1"}, headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {"template": "tpl1 deleted"}
    assert any("template tpl1 deleted successfully" in line for line in log_lines(fake_redis))


def test_delete_admin_ehr_success_rimuove_dalla_cache(client, auth_headers, fake_redis, monkeypatch):
    fake_redis.seed_list("key_ehrs", [EHR_ID, "altro"])
    install(
        monkeypatch,
        admin_route,
        "delete_ehr_admin_ehrbase",
        result={"ehr": f"ehr {EHR_ID} deleted"},
    )

    response = client.delete(f"/admin/ehr/{EHR_ID}", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"ehr": f"ehr {EHR_ID} deleted"}
    assert fake_redis.get_list("key_ehrs") == ["altro"]


def test_delete_admin_ehr_4xx_restituisce_lo_status(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        admin_route,
        "delete_ehr_admin_ehrbase",
        error=HTTPException(status_code=404, detail="not found"),
    )

    response = client.delete(f"/admin/ehr/{EHR_ID}", headers=auth_headers)

    assert response.status_code == 404
    assert response.json()["ehr"]["detail"] == "not found"


def test_delete_admin_ehr_id_non_valido_restituisce_422(client, auth_headers):
    response = client.delete("/admin/ehr/non-un-uuid", headers=auth_headers)

    assert response.status_code == 422


def test_put_admin_ehr_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        admin_route,
        "update_ehr_admin_ehrbase",
        result={"ehr": {"updated": 0}},
    )

    response = client.put(f"/admin/ehr/{EHR_ID}", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"ehr": {"updated": 0}}
    assert any("updated successfully" in line for line in log_lines(fake_redis))


def test_put_admin_ehr_4xx_restituisce_lo_status(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        admin_route,
        "update_ehr_admin_ehrbase",
        error=HTTPException(status_code=404, detail="EHR does not exist"),
    )

    response = client.put(f"/admin/ehr/{EHR_ID}", headers=auth_headers)

    assert response.status_code == 404
    assert response.json()["ehr"]["detail"] == "EHR does not exist"


def test_put_admin_ehr_id_non_valido_restituisce_422(client, auth_headers):
    response = client.put("/admin/ehr/non-un-uuid", headers=auth_headers)

    assert response.status_code == 422


def test_admin_senza_token_restituisce_401(client):
    assert client.get("/admin/status").status_code == 401
