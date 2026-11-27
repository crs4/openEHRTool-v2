from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import app_factory
from app.dependencies.session_dependency import create_session
from app.security import create_jwt_token

URL_BASE = "http://ehrbase.test/rest/openehr/v1/"
URL_ECIS = "http://ehrbase.test/rest/ecis/v1/"
URL_ADMIN = "http://ehrbase.test/rest/admin/"
URL_MANAGEMENT = "http://ehrbase.test/management/"
URL_STATUS = "http://ehrbase.test/rest/status"
BASIC_AUTH = "Basic dGVzdDp0ZXN0"

FERRO_URL_BASE = "http://ferroehr.test/rest/openehr/v1/"
FERRO_URL_ADMIN = FERRO_URL_BASE + "admin/"
FERRO_URL_MANAGEMENT = "http://ferroehr.test/rest/extensions/v1/admin/"
FERRO_URL_EXT = "http://ferroehr.test/rest/extensions/v1/"
FERRO_URL_STATUS = "http://ferroehr.test/rest/status"

SESSION_DATA = {
    "username": "tester",
    "platform": "ehrbase",
    "auth": BASIC_AUTH,
    "url_base": URL_BASE,
    "url_base_ecis": URL_ECIS,
    "url_base_admin": URL_ADMIN,
    "url_base_management": URL_MANAGEMENT,
    "url_base_status": URL_STATUS,
    "ehrbase_version": "2.6.0",
}

FERROEHR_SESSION_DATA = {
    "username": "tester",
    "platform": "ferroehr",
    "auth": BASIC_AUTH,
    "url_base": FERRO_URL_BASE,
    "url_base_ecis": "",
    "url_base_admin": FERRO_URL_ADMIN,
    "url_base_management": FERRO_URL_MANAGEMENT,
    "url_base_status": FERRO_URL_STATUS,
    "url_base_ext": FERRO_URL_EXT,
    "ehrbase_version": "5.7.1-rc1",
    "restapi_specs_version": "1.1.0",
    "conformance_profile": "BASE+OPTIONS",
}


@pytest.fixture
def app(monkeypatch, fake_redis):
    """Applicazione reale con Redis in memoria al posto di quello di produzione."""
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.setattr(
        app_factory,
        "create_redis_client",
        lambda *args, **kwargs: fake_redis,
    )
    application = app_factory.create_app()
    return application


@pytest.fixture
def client(app):
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def session_id(fake_redis) -> str:
    """Sessione valida precaricata nel Redis finto, come farebbe il login."""
    return create_session(fake_redis, dict(SESSION_DATA))


@pytest.fixture
def ferroehr_session_id(fake_redis) -> str:
    """Sessione FerroEHR precaricata, per testare il dispatch di backend."""
    return create_session(fake_redis, dict(FERROEHR_SESSION_DATA))


@pytest.fixture
def auth_headers(app, session_id) -> dict[str, str]:
    token = create_jwt_token("tester", app.state.secret_key, session_id=session_id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def ferroehr_auth_headers(app, ferroehr_session_id) -> dict[str, str]:
    token = create_jwt_token(
        "tester", app.state.secret_key, session_id=ferroehr_session_id
    )
    return {"Authorization": f"Bearer {token}"}
