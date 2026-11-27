"""Integration test per le route dashboard e log."""

from __future__ import annotations

from app.routes.home import dashboard as dashboard_route
from app.routes.log import log as log_route
from tests.integration.support import install

LOG_TEMPLATES_OK = "2026/01/01-00:00:00-Get templates: templates retrieved successfully"
LOG_EHRS_OK = "2026/01/02-00:00:00-Get EHR: ehrs retrieved successfully"
LOG_TEMPLATES_KO = (
    "2026/01/03-00:00:00-Get templates: templates could not be retrieved"
)


# --- dashboard -------------------------------------------------------------


def test_get_dashboard_success(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        dashboard_route,
        "get_dashboard_data_ehrbase",
        result=({"a": 1}, [{"x": 1}], [{"y": 2}], {"version": "2.6.0"}),
    )

    response = client.get("/dashboard", headers=auth_headers)

    assert response.status_code == 200
    payload = response.json()
    assert payload["dashboard_data"]["metrics"] == {"a": 1}
    assert payload["dashboard_data"]["barData"] == [{"x": 1}]
    assert payload["dashboard_data"]["pieData"] == [{"y": 2}]
    # la route aggiunge piattaforma e specifiche openEHR al pannello info
    assert payload["dashboard_data"]["info"] == {"version": "2.6.0", "platform": "ehrbase"}


def test_get_dashboard_errore_restituisce_500(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        dashboard_route,
        "get_dashboard_data_ehrbase",
        error=RuntimeError("boom"),
    )

    response = client.get("/dashboard", headers=auth_headers)

    assert response.status_code == 500
    assert response.json()["detail"] == "Server error during get_dashboard_data"


def test_dashboard_senza_token_restituisce_401(client):
    assert client.get("/dashboard").status_code == 401


# --- log -------------------------------------------------------------------


def test_get_log_all_returns_every_line(client, auth_headers, fake_redis):
    fake_redis.seed_list("log", [LOG_TEMPLATES_OK, LOG_EHRS_OK])

    response = client.get(
        "/log/",
        params={"methodType": "All", "onwhat": "All", "outcome": "All", "order": "oldest"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"log": [LOG_TEMPLATES_OK, LOG_EHRS_OK]}


def test_get_log_filters_by_type(client, auth_headers, fake_redis):
    fake_redis.seed_list("log", [LOG_TEMPLATES_OK, LOG_EHRS_OK])

    response = client.get(
        "/log/",
        params={
            "methodType": "Get",
            "onwhat": "templates",
            "outcome": "Success",
            "order": "oldest",
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"log": [LOG_TEMPLATES_OK]}


def test_get_log_filters_failures(client, auth_headers, fake_redis):
    fake_redis.seed_list("log", [LOG_TEMPLATES_OK, LOG_TEMPLATES_KO])

    response = client.get(
        "/log/",
        params={
            "methodType": "All",
            "onwhat": "templates",
            "outcome": "Failure",
            "order": "newest",
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"log": [LOG_TEMPLATES_KO]}


def test_get_log_empty_returns_empty_list(client, auth_headers, fake_redis):
    response = client.get(
        "/log/",
        params={"methodType": "All", "onwhat": "All", "outcome": "All", "order": "oldest"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"log": []}


def test_delete_log_removes_the_list(client, auth_headers, fake_redis):
    fake_redis.seed_list("log", [LOG_TEMPLATES_OK])

    response = client.delete("/log/", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"log": "Redis log deleted"}
    assert fake_redis.get_list("log") == []


def test_log_senza_token_restituisce_401(client):
    assert client.get("/log/").status_code == 401
    assert client.delete("/log/").status_code == 401
