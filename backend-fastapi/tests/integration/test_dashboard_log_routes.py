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


def _dashboard_payload(info):
    """Shape the two dashboard routines return, for route-level tests."""
    return {
        "metrics": {"a": 1},
        "barData": [{"x": 1}],
        "pieData": [{"y": 2}],
        "timeData": {},
        "nameData": {},
        "topEhrs": {},
        "info": info,
    }


# --- dashboard -------------------------------------------------------------


def test_get_dashboard_success(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        dashboard_route,
        "get_dashboard_data_ehrbase",
        result=_dashboard_payload({"version": "2.6.0"}),
    )

    response = client.get("/dashboard", headers=auth_headers)

    assert response.status_code == 200
    payload = response.json()["dashboard_data"]
    assert payload["metrics"] == {"a": 1}
    assert payload["barData"] == [{"x": 1}]
    assert payload["pieData"] == [{"y": 2}]
    assert payload["info"]["version"] == "2.6.0"
    # EHRbase non invia uno status: se /rest/status ha risposto la route lo segna UP
    assert payload["info"]["status"] == "UP"
    assert {"label": "Status", "value": "UP"} in payload["serverInfo"]
    assert any(row["label"] == "Last response" for row in payload["serverInfo"])
    # la route trasforma lo status in righe etichettate, piattaforma inclusa
    assert {"label": "Platform", "value": "EHRbase"} in payload["serverInfo"]
    assert {"label": "Version", "value": "2.6.0"} in payload["serverDetails"]


def test_get_dashboard_status_ko_non_diventa_up(client, auth_headers, monkeypatch):
    """Un server muto resta Unavailable: il ping non ha risposto."""
    install(
        monkeypatch,
        dashboard_route,
        "get_dashboard_data_ehrbase",
        result=_dashboard_payload({"status": "Unavailable"}),
    )

    response = client.get("/dashboard", headers=auth_headers)

    payload = response.json()["dashboard_data"]
    assert payload["info"] == {"status": "Unavailable"}
    assert {"label": "Status", "value": "Unavailable"} in payload["serverInfo"]
    assert not any(row["label"] == "Last response" for row in payload["serverInfo"])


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


def test_build_server_info_normalizza_le_chiavi_dei_due_server():
    """EHRbase e FerroEHR rispondono con chiavi diverse: le etichette sono le stesse."""
    rows, details = dashboard_route.build_server_info(
        {
            "app": "EHRbase",
            "app_version": "2.15.0",
            "rest_version": "1.1.0",
            "encoding": "UTF-8",
        },
        {"platform": "ehrbase"},
    )

    assert rows[0] == {"label": "Platform", "value": "EHRbase"}
    assert {"label": "Server version", "value": "2.15.0"} in rows
    assert {"label": "REST API spec", "value": "1.1.0"} in rows
    assert {"label": "Application", "value": "EHRbase"} in rows
    assert {"label": "Encoding", "value": "UTF-8"} in rows
    assert details == []


def test_build_server_info_appiattisce_i_vali_annidati():
    rows, details = dashboard_route.build_server_info(
        {"status": "UP", "deployment": {"profile": "sandbox", "nodes": ["a", "b"]}},
        {"platform": "ferroehr"},
    )

    assert {"label": "Deployment profile", "value": "sandbox"} in rows
    # una chiave che la dashboard non conosce finisce nel dettaglio, leggibile
    assert {"label": "Deployment nodes", "value": "a, b"} in details


def test_build_server_info_leggegli_timestamp():
    """Il timestamp del server arriva con i nanosecondi: la dashboard lo pulisce."""
    rows, _ = dashboard_route.build_server_info(
        {"status": "UP", "timestamp": "2026-12-04T18:32:59.676733199Z"},
        {"platform": "ferroehr"},
    )

    assert {"label": "Last response", "value": "2026-12-04 18:32:59 UTC"} in rows


def test_build_server_info_non_stampa_json_grezzo():
    rows, details = dashboard_route.build_server_info(
        {"status": "Unavailable"}, {"platform": "ehrbase"}
    )

    # un server che non risponde resta visibile, senza chiavi tecniche in giro
    assert rows == [
        {"label": "Platform", "value": "EHRbase"},
        {"label": "Status", "value": "Unavailable"},
    ]
    assert details == []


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
