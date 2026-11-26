"""Integration test per le route delle query AQL."""

from __future__ import annotations

import json

from fastapi import HTTPException

from app.routes.query import query as query_route
from tests.integration.support import install, log_lines

QUERY_NAME = "org.ehrbase.local::myquery"


def test_get_queries_success(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        query_route,
        "get_queries_ehrbase",
        result={"query": [{"name": QUERY_NAME}]},
    )

    response = client.get("/query/query", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"query": [{"name": QUERY_NAME}]}


def test_get_queries_4xx_restituisce_lo_status(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        query_route,
        "get_queries_ehrbase",
        error=HTTPException(status_code=403, detail="forbidden"),
    )

    response = client.get("/query/query", headers=auth_headers)

    assert response.status_code == 403
    assert response.json()["query"]["detail"] == "forbidden"


def test_get_queries_errore_generico_restituisce_500(client, auth_headers, monkeypatch):
    # Regressione: get_exception_status_code su eccezione generica non deve esplodere.
    install(monkeypatch, query_route, "get_queries_ehrbase", error=RuntimeError("boom"))

    response = client.get("/query/query", headers=auth_headers)

    assert response.status_code == 500
    assert response.json()["detail"] == "Server error during get_queries"


def test_get_query_con_versione_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        query_route,
        "get_query_ehrbase",
        result={"query": {"name": QUERY_NAME, "version": "1.0.0"}},
    )

    response = client.get(
        "/query/",
        params={"queryname": QUERY_NAME, "version": "1.0.0"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"query": {"name": QUERY_NAME, "version": "1.0.0"}}
    assert any(
        f"query {QUERY_NAME} version 1.0.0 retrieved successfully" in line
        for line in log_lines(fake_redis)
    )


def test_get_query_versione_non_valida_restituisce_400(client, auth_headers):
    response = client.get(
        "/query/",
        params={"queryname": QUERY_NAME, "version": "1.0"},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert "Invalid version format" in response.json()["detail"]


def test_get_query_nome_non_valido_restituisce_400(client, auth_headers):
    response = client.get(
        "/query/", params={"queryname": "nomesenzadoppiduepunti"}, headers=auth_headers
    )

    assert response.status_code == 400
    assert "Invalid query name format" in response.json()["detail"]


def test_put_query_success_aggiorna_key_queries(client, auth_headers, fake_redis, monkeypatch):
    saved = {"name": QUERY_NAME, "version": "1.0.0", "saved": "true"}
    install(monkeypatch, query_route, "put_query_ehrbase", result={"query": saved})

    response = client.put(
        "/query/",
        params={"q": "SELECT a FROM ehr", "queryname": QUERY_NAME, "version": "1.0.0", "qtype": "aql"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"query": saved}
    cached = [json.loads(item) for item in fake_redis.get_list("key_queries")]
    assert cached == [saved]


def test_runstored_query_versione_non_valida_restituisce_400(client, auth_headers):
    # Il validatore AQLName/AQLVersion solleva HTTPException(400) che propaga
    # direttamente dalla validazione di FastAPI.
    response = client.get(
        "/query/runstored",
        params={"queryname": QUERY_NAME, "version": "non-valida"},
        headers=auth_headers,
    )

    assert response.status_code == 400


def test_runstored_query_get_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        query_route,
        "runstored_query_get_ehrbase",
        result={"query": {"result": [[1]]}},
    )

    response = client.get(
        "/query/runstored",
        params={"queryname": QUERY_NAME, "version": "1.0.0"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"query": {"result": [[1]]}}
    assert any("ran query" in line for line in log_lines(fake_redis))


def test_run_query_get_success(client, auth_headers, fake_redis, monkeypatch):
    install(
        monkeypatch,
        query_route,
        "run_query_get_ehrbase",
        result={"query": {"result": [[2]]}},
    )

    response = client.get(
        "/query/run", params={"q": "SELECT a FROM ehr"}, headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json() == {"query": {"result": [[2]]}}
    assert any("ran query=SELECT a FROM ehr successfully" in line for line in log_lines(fake_redis))


def test_run_query_4xx_restituisce_lo_status(client, auth_headers, monkeypatch):
    install(
        monkeypatch,
        query_route,
        "run_query_get_ehrbase",
        error=HTTPException(status_code=400, detail="bad aql"),
    )

    response = client.get(
        "/query/run", params={"q": "SELECT FROM"}, headers=auth_headers
    )

    assert response.status_code == 400
    assert response.json()["query"]["detail"] == "bad aql"


def test_query_senza_token_restituisce_401(client):
    assert client.get("/query/query").status_code == 401
