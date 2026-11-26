"""Unit test per le funzioni sidebar e la cache Redis."""

from __future__ import annotations

import json

import pytest

from app.backend_ehrbase.sidebar.rsidebar import rsidebar
from tests.fakes import json_response

URL_BASE = "http://ehrbase.test/rest/openehr/v1/"


def patch_fetches(monkeypatch, get=None, post=None):
    async def fake_get(*args, **kwargs):
        assert get is not None, "fetch_get_data non atteso"
        return get()

    async def fake_post(*args, **kwargs):
        assert post is not None, "fetch_post_data non atteso"
        return post()

    monkeypatch.setattr(rsidebar, "fetch_get_data", fake_get)
    monkeypatch.setattr(rsidebar, "fetch_post_data", fake_post)


# ---------------------------------------------------------------------------
# EHR
# ---------------------------------------------------------------------------
async def test_sidebar_ehrs_usa_la_cache(monkeypatch, fake_request, fake_redis):
    patch_fetches(monkeypatch)
    fake_redis.seed_list("key_ehrs", ["e1", "e2"])

    result = await rsidebar.get_sidebar_ehrs_ehrbase(
        fake_request, "Basic x", URL_BASE, fake_redis
    )

    assert result == ["e1", "e2"]


async def test_sidebar_ehrs_cache_miss_aggiorna_redis(
    monkeypatch, fake_request, fake_redis
):
    patch_fetches(
        monkeypatch, post=lambda: json_response(200, {"rows": [["e1"], ["e2"]]})
    )

    result = await rsidebar.get_sidebar_ehrs_ehrbase(
        fake_request, "Basic x", URL_BASE, fake_redis
    )

    assert result == ["e1", "e2"]
    # lpush inserisce in testa: l'ordine in Redis e' invertito.
    assert sorted(fake_redis.get_list("key_ehrs")) == ["e1", "e2"]


async def test_sidebar_ehrs_non_disponibile(
    monkeypatch, fake_request, fake_redis
):
    patch_fetches(monkeypatch, post=lambda: json_response(500))
    result = await rsidebar.get_sidebar_ehrs_ehrbase(
        fake_request, "Basic x", URL_BASE, fake_redis
    )
    assert result == ["Unavailable"]


# ---------------------------------------------------------------------------
# Template
# ---------------------------------------------------------------------------
async def test_sidebar_templates_aggiorna_la_cache(
    monkeypatch, fake_request, fake_redis
):
    payload = [{"templateId": "t1"}, {"templateId": "t2"}]
    patch_fetches(monkeypatch, get=lambda: json_response(200, payload))

    result = await rsidebar.get_sidebar_templates_ehrbase(
        fake_request, "Basic x", URL_BASE, fake_redis
    )

    assert result == payload
    cached = [json.loads(item) for item in fake_redis.get_list("key_templates")]
    assert sorted(cached, key=lambda x: x["templateId"]) == payload


async def test_sidebar_templates_non_disponibile(
    monkeypatch, fake_request, fake_redis
):
    patch_fetches(monkeypatch, get=lambda: json_response(500))
    result = await rsidebar.get_sidebar_templates_ehrbase(
        fake_request, "Basic x", URL_BASE, fake_redis
    )
    assert result == ["Unavailable"]


# ---------------------------------------------------------------------------
# Composition
# ---------------------------------------------------------------------------
async def test_sidebar_compositions_formatta_e_usa_la_cache(
    monkeypatch, fake_request, fake_redis
):
    patch_fetches(
        monkeypatch,
        post=lambda: json_response(200, {"rows": [["c1", "e1"], ["c2", "e2"]]}),
    )

    result = await rsidebar.get_sidebar_compositions_ehrbase(
        fake_request, "Basic x", URL_BASE, fake_redis
    )

    assert result == ["c1 # e1", "c2 # e2"]
    assert sorted(fake_redis.get_list("key_compositions")) == ["c1 # e1", "c2 # e2"]


async def test_sidebar_compositions_cache_hit(
    monkeypatch, fake_request, fake_redis
):
    patch_fetches(monkeypatch)
    fake_redis.seed_list("key_compositions", ["c1 # e1"])

    result = await rsidebar.get_sidebar_compositions_ehrbase(
        fake_request, "Basic x", URL_BASE, fake_redis
    )

    assert result == ["c1 # e1"]


# ---------------------------------------------------------------------------
# Query
# ---------------------------------------------------------------------------
async def test_sidebar_queries_aggiorna_la_cache(
    monkeypatch, fake_request, fake_redis
):
    versions = [{"name": "q1", "version": "1.0.0"}]
    patch_fetches(monkeypatch, get=lambda: json_response(200, {"versions": versions}))

    result = await rsidebar.get_sidebar_queries_ehrbase(
        fake_request, "Basic x", URL_BASE, fake_redis
    )

    assert result == versions
    cached = [json.loads(item) for item in fake_redis.get_list("key_queries")]
    assert cached == versions


async def test_sidebar_queries_con_array_di_ehrbase_aggiorna_la_cache(
    monkeypatch, fake_request, fake_redis
):
    # EHRbase risponde con un array JSON diretto, non con il wrapper
    # {"versions": [...]}: deve funzionare comunque.
    queries = [{"name": "q1", "version": "1.0.0"}, {"name": "q2", "version": "1.0.0"}]
    patch_fetches(monkeypatch, get=lambda: json_response(200, queries))

    result = await rsidebar.get_sidebar_queries_ehrbase(
        fake_request, "Basic x", URL_BASE, fake_redis
    )

    assert result == queries
    # lpush inserisce in testa: l'ordine in Redis e' invertito.
    cached = [json.loads(item) for item in fake_redis.get_list("key_queries")]
    assert cached == list(reversed(queries))


async def test_sidebar_queries_senza_versions_non_disponibile(
    monkeypatch, fake_request, fake_redis
):
    patch_fetches(monkeypatch, get=lambda: json_response(200, {"altro": True}))
    result = await rsidebar.get_sidebar_queries_ehrbase(
        fake_request, "Basic x", URL_BASE, fake_redis
    )
    assert result == ["Unavailable"]


async def test_sidebar_queries_lista_vuota_non_disponibile(
    monkeypatch, fake_request, fake_redis
):
    patch_fetches(monkeypatch, get=lambda: json_response(200, {"versions": []}))
    result = await rsidebar.get_sidebar_queries_ehrbase(
        fake_request, "Basic x", URL_BASE, fake_redis
    )
    assert result == ["Unavailable"]


async def test_sidebar_queries_cache_hit(monkeypatch, fake_request, fake_redis):
    patch_fetches(monkeypatch)
    fake_redis.seed_list("key_queries", [json.dumps({"name": "q1"})])

    result = await rsidebar.get_sidebar_queries_ehrbase(
        fake_request, "Basic x", URL_BASE, fake_redis
    )

    assert result == [{"name": "q1"}]
