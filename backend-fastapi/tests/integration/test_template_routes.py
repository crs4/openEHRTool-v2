"""Integration test per le route dei template."""

from __future__ import annotations

from fastapi import HTTPException

from app.routes.template import template as template_route
from tests.integration.support import install, log_lines

TEMPLATE_XML = (
    '<template xmlns="http://schemas.openehr.org/v1">'
    "<template_id><value>tpl1</value></template_id>"
    "</template>"
)


def test_get_templates_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        template_route,
        "get_templates_ehrbase",
        result={"template": [{"templateId": "t1"}]},
    )

    response = client.get("/template/templates", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"template": [{"templateId": "t1"}]}
    assert any("templates retrieved successfully" in line for line in log_lines(fake_redis))


def test_get_templates_4xx_restituisce_lo_status_e_registra_il_log(
    client, auth_headers, fake_redis, monkeypatch
):
    install(
        monkeypatch,
        template_route,
        "get_templates_ehrbase",
        error=HTTPException(status_code=404, detail="not found"),
    )

    response = client.get("/template/templates", headers=auth_headers)

    assert response.status_code == 404
    assert response.json()["template"]["detail"] == "not found"
    assert any("could not be retrieved" in line for line in log_lines(fake_redis))


def test_get_templates_errore_generico_restituisce_500(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        template_route,
        "get_templates_ehrbase",
        error=RuntimeError("boom"),
    )

    response = client.get("/template/templates", headers=auth_headers)

    assert response.status_code == 500
    assert response.json()["detail"] == "Server error during get_templates"


def test_get_template_success(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        template_route,
        "get_template_ehrbase",
        result={"template": {"tree": {"id": "t1"}}},
    )

    response = client.get(
        "/template/",
        params={"templateid": "t1", "format": "webtemplate"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"template": {"tree": {"id": "t1"}}}


def test_get_template_formato_invalido_restituisce_400(client, auth_headers):
    response = client.get(
        "/template/",
        params={"templateid": "t1", "format": "inesistente"},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert "Invalid template enum value" in response.text


def test_get_template_4xx_usa_templateid_nel_log(
    client, auth_headers, fake_redis, monkeypatch
):
    # Regressione: il ramo 4xx usava una variabile template_id inesistente.
    install(
        monkeypatch,
        template_route,
        "get_template_ehrbase",
        error=HTTPException(status_code=404, detail="missing"),
    )

    response = client.get(
        "/template/",
        params={"templateid": "t1", "format": "webtemplate"},
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json()["template"]["detail"] == "missing"
    assert any("template t1 could not be retrieved" in line for line in log_lines(fake_redis))


def test_post_template_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        template_route,
        "post_template_ehrbase",
        result={"status": "success"},
    )

    response = client.post(
        "/template/", json={"template": TEMPLATE_XML}, headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {
        "template": {"template_id": "tpl1", "status": "success"}
    }
    assert any("template tpl1 posted successfully" in line for line in log_lines(fake_redis))


def test_post_template_xml_non_valido_restituisce_400(client, auth_headers):
    response = client.post(
        "/template/", json={"template": "<non-xml"}, headers=auth_headers
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Unable to read template id from template"


def test_post_template_4xx_restituisce_lo_status(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        template_route,
        "post_template_ehrbase",
        error=HTTPException(status_code=409, detail="already exists"),
    )

    response = client.post(
        "/template/", json={"template": TEMPLATE_XML}, headers=auth_headers
    )

    assert response.status_code == 409
    assert response.json()["template"]["detail"] == "already exists"


def test_template_senza_token_restituisce_401(client):
    assert client.get("/template/templates").status_code == 401
