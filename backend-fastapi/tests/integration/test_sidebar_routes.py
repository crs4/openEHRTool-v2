"""Integration test per le route della sidebar e la cache Redis.

Questi test usano il backend reale della sidebar e verificano che la route
passi il client Redis: con la cache piena EHRBase non deve essere contattato.
"""

from __future__ import annotations

import json

import pytest

from app.backend_ehrbase.sidebar.rsidebar import rsidebar
from tests.fakes import json_response


async def backend_non_atteso(*args, **kwargs):
    raise AssertionError("EHRBase non deve essere chiamato quando la cache e' piena")


def test_sidebar_ehrs_usa_la_cache(client, auth_headers, fake_redis, monkeypatch):
    fake_redis.seed_list("key_ehrs", ["e1", "e2"])
    monkeypatch.setattr(rsidebar, "fetch_post_data", backend_non_atteso)

    response = client.get("/rsidebar/ehrs", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"ehrs": ["e1", "e2"]}


def test_sidebar_ehrs_cache_miss_aggiorna_redis(
    client, auth_headers, fake_redis, monkeypatch
):
    async def fake_post(*args, **kwargs):
        return json_response(200, {"rows": [["e1"], ["e2"]]})

    monkeypatch.setattr(rsidebar, "fetch_post_data", fake_post)

    response = client.get("/rsidebar/ehrs", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"ehrs": ["e1", "e2"]}
    assert sorted(fake_redis.get_list("key_ehrs")) == ["e1", "e2"]


def test_sidebar_templates_aggiorna_la_cache(
    client, auth_headers, fake_redis, monkeypatch
):
    payload = [{"templateId": "t1"}, {"templateId": "t2"}]

    async def fake_get(*args, **kwargs):
        return json_response(200, payload)

    monkeypatch.setattr(rsidebar, "fetch_get_data", fake_get)

    response = client.get("/rsidebar/templates", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"templates": payload}
    cached = [json.loads(item) for item in fake_redis.get_list("key_templates")]
    assert sorted(cached, key=lambda item: item["templateId"]) == payload


def test_sidebar_compositions_usa_la_cache(
    client, auth_headers, fake_redis, monkeypatch
):
    fake_redis.seed_list("key_compositions", ["c1 # e1"])
    monkeypatch.setattr(rsidebar, "fetch_post_data", backend_non_atteso)

    response = client.get("/rsidebar/compositions", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"compositions": ["c1 # e1"]}


def test_sidebar_queries_usa_la_cache(client, auth_headers, fake_redis, monkeypatch):
    fake_redis.seed_list("key_queries", [json.dumps({"name": "q1"})])
    monkeypatch.setattr(rsidebar, "fetch_get_data", backend_non_atteso)

    response = client.get("/rsidebar/queries", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"queries": [{"name": "q1"}]}


def test_sidebar_queries_cache_miss_aggiorna_redis(
    client, auth_headers, fake_redis, monkeypatch
):
    versions = [{"name": "q1", "version": "1.0.0"}]

    async def fake_get(*args, **kwargs):
        return json_response(200, {"versions": versions})

    monkeypatch.setattr(rsidebar, "fetch_get_data", fake_get)

    response = client.get("/rsidebar/queries", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"queries": versions}
    cached = [json.loads(item) for item in fake_redis.get_list("key_queries")]
    assert cached == versions


def test_sidebar_parties_su_sessione_ehrbase_restituisce_400(client, auth_headers):
    """EHRbase non ha il dominio demografico: non c'è nessuna lista da mostrare."""
    response = client.get("/rsidebar/parties", headers=auth_headers)

    assert response.status_code == 400
    assert "FerroEHR" in response.json()["detail"]


def test_sidebar_senza_token_restituisce_401(client):
    assert client.get("/rsidebar/templates").status_code == 401
