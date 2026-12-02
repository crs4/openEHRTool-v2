"""Integration test per login e protezione delle route."""

from __future__ import annotations

import httpx
import pytest

from app.routes.auth import login as login_route
from app.security import create_jwt_token
from tests.fakes import json_response
from tests.integration.support import install, log_lines

LOGIN_BODY = {
    "username": "ehrbase-user",
    "password": "SuperSecretPassword",
    "url": "http://ehrbase.test/",
}


def test_login_success_crea_sessione_e_restituisce_il_token(
    client, fake_redis, monkeypatch
):
    install(
        monkeypatch,
        login_route,
        "get_status",
        result=json_response(200, {"ehrbase_version": "2.6.0"}),
    )

    response = client.post("/auth/login", json=LOGIN_BODY)

    assert response.status_code == 200
    token = response.json()["token"]
    assert token
    session_keys = [k for k in fake_redis.keys() if k.startswith("session:")]
    assert len(session_keys) == 1
    session = fake_redis.get(session_keys[0])
    assert '"auth": "Basic ' in session
    assert '"url_base": "http://ehrbase.test/rest/openehr/v1/"' in session
    assert any("Successfully logged in" in line for line in log_lines(fake_redis))


def test_login_credenziali_non_valide_restituisce_401(
    client, fake_redis, monkeypatch
):
    install(
        monkeypatch,
        login_route,
        "get_status",
        result=json_response(401, {"error": "invalid credentials"}),
    )

    response = client.post("/auth/login", json=LOGIN_BODY)

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid credentials"
    assert any("Unsuccessfully logged in" in line for line in log_lines(fake_redis))


def test_login_server_irraggiungibile_restituisce_400_con_il_motivo(
    client, fake_redis, monkeypatch
):
    install(
        monkeypatch,
        login_route,
        "get_status",
        error=httpx.ConnectError("ehrbase non raggiungibile"),
    )

    response = client.post("/auth/login", json=LOGIN_BODY)

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Cannot reach the EHR server at 'ehrbase.test': "
        "the connection to 'ehrbase.test' was refused"
    )
    assert any("Unsuccessfully logged in" in line for line in log_lines(fake_redis))


def test_login_host_non_risolvibile_indica_il_typo(client, monkeypatch):
    """Il caso reale: l'utente scrive locahost e il backend non lo sa risolvere.

    La sessione è ferroehr, quindi è ``get_status_ferroehr`` la chiamata che
    deve fallire: mockare l'altra lascerebbe partire una richiesta DNS vera,
    il cui esito dipende dal risolutore del container.
    """
    install(
        monkeypatch,
        login_route,
        "get_status_ferroehr",
        error=httpx.ConnectError(
            "[Errno -2] Name or service not known", request=httpx.Request("GET", "http://locahost:8080/")
        ),
    )

    body = dict(LOGIN_BODY)
    body["url"] = "http://locahost:8080/ferroehr/"
    body["platform"] = "ferroehr"
    response = client.post("/auth/login", json=body)

    assert response.status_code == 400
    detail = response.json()["detail"]
    assert "locahost" in detail
    assert "cannot be resolved" in detail


def test_login_timeout_restituisce_400(client, monkeypatch):
    install(
        monkeypatch,
        login_route,
        "get_status",
        error=httpx.ConnectTimeout("timed out"),
    )

    response = client.post("/auth/login", json=LOGIN_BODY)

    assert response.status_code == 400
    assert "timed out" in response.json()["detail"]


def test_login_body_non_valido_restituisce_422(client):
    response = client.post(
        "/auth/login",
        json={"username": "u", "password": "p", "url": "non-un-url"},
    )

    assert response.status_code == 422


def test_login_platform_sconosciuta_restituisce_422(client):
    response = client.post(
        "/auth/login",
        json={**LOGIN_BODY, "platform": "not-a-platform"},
    )

    assert response.status_code == 422


FERRO_LOGIN_BODY = {
    "username": "ferro-user",
    "password": "SuperSecretPassword",
    "url": "http://ferroehr.test/",
    "platform": "ferroehr",
}


def test_login_ferroehr_success_crea_sessione_con_platform(
    client, fake_redis, monkeypatch
):
    install(
        monkeypatch,
        login_route,
        "get_status_ferroehr",
        result=json_response(200, {"server_version": "5.7.1-rc1"}),
    )
    install(
        monkeypatch,
        login_route,
        "get_capabilities",
        result=json_response(
            200,
            {
                "solution": "FerroEHR",
                "solution_version": "5.7.1-rc1",
                "restapi_specs_version": "1.1.0",
                "conformance_profile": "BASE+OPTIONS",
            },
        ),
    )

    response = client.post("/auth/login", json=FERRO_LOGIN_BODY)

    assert response.status_code == 200
    assert response.json()["token"]
    assert response.json()["platform"] == "ferroehr"
    session_keys = [k for k in fake_redis.keys() if k.startswith("session:")]
    assert len(session_keys) == 1
    session = fake_redis.get(session_keys[0])
    assert '"platform": "ferroehr"' in session
    assert '"url_base": "http://ferroehr.test/rest/openehr/v1/"' in session
    assert '"url_base_ext": "http://ferroehr.test/rest/extensions/v1/"' in session
    assert '"restapi_specs_version": "1.1.0"' in session
    assert '"conformance_profile": "BASE+OPTIONS"' in session
    assert '"ehrbase_version": "5.7.1-rc1"' in session


def test_login_ferroehr_server_irraggiungibile_restituisce_401(
    client, fake_redis, monkeypatch
):
    install(
        monkeypatch,
        login_route,
        "get_status_ferroehr",
        result=json_response(503, {"error": "maintenance"}),
    )

    response = client.post("/auth/login", json=FERRO_LOGIN_BODY)

    assert response.status_code == 401
    assert any("Unsuccessfully logged in" in line for line in log_lines(fake_redis))


def test_login_ferroehr_credenziali_non_valide_restituisce_401(
    client, fake_redis, monkeypatch
):
    install(
        monkeypatch,
        login_route,
        "get_status_ferroehr",
        result=json_response(200, {"server_version": "5.7.1-rc1"}),
    )
    install(
        monkeypatch,
        login_route,
        "get_capabilities",
        result=json_response(401, {"error": "invalid credentials"}),
    )

    response = client.post("/auth/login", json=FERRO_LOGIN_BODY)

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid credentials"
    assert any("Unsuccessfully logged in" in line for line in log_lines(fake_redis))


def test_login_ferroehr_versione_da_status_quando_manifesto_manca(
    client, fake_redis, monkeypatch
):
    install(
        monkeypatch,
        login_route,
        "get_status_ferroehr",
        result=json_response(200, {"server_version": "5.7.1-rc1"}),
    )
    install(
        monkeypatch,
        login_route,
        "get_capabilities",
        result=json_response(200, {"solution": "FerroEHR"}),
    )

    response = client.post("/auth/login", json=FERRO_LOGIN_BODY)

    assert response.status_code == 200
    session_keys = [k for k in fake_redis.keys() if k.startswith("session:")]
    session = fake_redis.get(session_keys[0])
    assert '"ehrbase_version": "5.7.1-rc1"' in session


def test_session_info_restituisce_la_platform(client, ferroehr_auth_headers):
    response = client.get("/auth/session", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    payload = response.json()
    assert payload["platform"] == "ferroehr"
    assert payload["ehrbase_version"] == "5.7.1-rc1"
    assert payload["restapi_specs_version"] == "1.1.0"
    assert payload["conformance_profile"] == "BASE+OPTIONS"
    assert "auth" not in payload


def test_route_protetta_senza_token_restituisce_401(client):
    response = client.get("/rsidebar/ehrs")

    assert response.status_code == 401
    assert response.json()["detail"] == "Unauthorized"


@pytest.mark.parametrize("header", ["Basic abc", "Bearer", "bearer", ""])
def test_header_authorization_malformato_restituisce_401(client, header):
    headers = {"Authorization": header} if header else {}

    response = client.get("/rsidebar/ehrs", headers=headers)

    assert response.status_code == 401


def test_token_con_firma_errata_restituisce_401(client, app):
    token = create_jwt_token("tester", "chiave-sbagliata")

    response = client.get(
        "/rsidebar/ehrs", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 401


def test_token_valido_ma_sessione_scaduta_restituisce_401(
    client, app, fake_redis, session_id
):
    token = create_jwt_token("tester", app.state.secret_key, session_id=session_id)
    fake_redis.delete("session:" + session_id)

    response = client.get(
        "/rsidebar/ehrs", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 401


def test_token_senza_session_id_restituisce_401(client, app):
    token = create_jwt_token("tester", app.state.secret_key)

    response = client.get(
        "/rsidebar/ehrs", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 401


def test_session_info_con_token_valido_restituisce_l_utente(client, auth_headers):
    response = client.get("/auth/session", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "tester"
    assert body["ehrbase_version"] == "2.6.0"
    # le credenziali EHRBase non devono mai arrivare al browser
    assert "auth" not in body
    assert "Basic" not in response.text


def test_session_info_senza_token_restituisce_401(client):
    response = client.get("/auth/session")

    assert response.status_code == 401


def test_session_info_con_token_obsoleto_restituisce_401(
    client, app, fake_redis, session_id
):
    """Un token avanzato nel browser non deve riaprire una sessione chiusa."""
    token = create_jwt_token("tester", app.state.secret_key, session_id=session_id)
    fake_redis.delete("session:" + session_id)

    response = client.get(
        "/auth/session", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 401


def test_logout_elimina_la_sessione(client, fake_redis, auth_headers, session_id):
    response = client.post("/auth/logout", headers=auth_headers)

    assert response.status_code == 200
    assert fake_redis.get("session:" + session_id) is None
    assert any("Logged out" in line for line in log_lines(fake_redis))

    # la sessione eliminata non è più utilizzabile
    response = client.get("/rsidebar/ehrs", headers=auth_headers)
    assert response.status_code == 401


def test_sessioni_utenti_diversi_non_si_mescolano(client, app, fake_redis, monkeypatch):
    install(
        monkeypatch,
        login_route,
        "get_status",
        result=json_response(200, {"ehrbase_version": "2.6.0"}),
    )

    first = client.post(
        "/auth/login",
        json={"username": "u1", "password": "p1", "url": "http://ehrbase.test/"},
    ).json()["token"]
    second = client.post(
        "/auth/login",
        json={"username": "u2", "password": "p2", "url": "http://other.test/"},
    ).json()["token"]

    keys = [k for k in fake_redis.keys() if k.startswith("session:")]
    assert len(keys) == 2
    import jwt as pyjwt

    sid1 = pyjwt.decode(first, app.state.secret_key, algorithms=["HS256"])["session_id"]
    sid2 = pyjwt.decode(second, app.state.secret_key, algorithms=["HS256"])["session_id"]
    a = fake_redis.get("session:" + sid1)
    b = fake_redis.get("session:" + sid2)
    assert '"username": "u1"' in a and '"username": "u2"' in b
    assert "http://ehrbase.test/" in a and "http://other.test/" in b
    assert a != b
    assert first != second
