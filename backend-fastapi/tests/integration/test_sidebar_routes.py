"""Integration test per le route della sidebar e la cache Redis.

Questi test usano il backend reale della sidebar e verificano che la route
passi il client Redis: con la cache piena EHRBase non deve essere contattato.
"""

from __future__ import annotations

import json

import pytest

from app.backend_ehrbase.sidebar.rsidebar import rsidebar as ehrbase_rsidebar
from app.backend_ferroehr.sidebar.rsidebar import rsidebar as ferroehr_rsidebar
from fastapi import HTTPException
from tests.fakes import json_response


async def backend_non_atteso(*args, **kwargs):
    raise AssertionError("EHRBase non deve essere chiamato quando la cache e' piena")


def test_sidebar_ehrs_usa_la_cache(client, auth_headers, fake_redis, monkeypatch):
    fake_redis.seed_list("key_ehrs", ["e1", "e2"])
    monkeypatch.setattr(ehrbase_rsidebar, "fetch_post_data", backend_non_atteso)

    response = client.get("/rsidebar/ehrs", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"ehrs": ["e1", "e2"]}


def test_sidebar_ehrs_cache_miss_aggiorna_redis(
    client, auth_headers, fake_redis, monkeypatch
):
    async def fake_post(*args, **kwargs):
        return json_response(200, {"rows": [["e1"], ["e2"]]})

    monkeypatch.setattr(ehrbase_rsidebar, "fetch_post_data", fake_post)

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

    monkeypatch.setattr(ehrbase_rsidebar, "fetch_get_data", fake_get)

    response = client.get("/rsidebar/templates", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"templates": payload}
    cached = [json.loads(item) for item in fake_redis.get_list("key_templates")]
    assert sorted(cached, key=lambda item: item["templateId"]) == payload


def test_sidebar_compositions_usa_la_cache(
    client, auth_headers, fake_redis, monkeypatch
):
    fake_redis.seed_list("key_compositions", ["c1 # e1"])
    monkeypatch.setattr(ehrbase_rsidebar, "fetch_post_data", backend_non_atteso)

    response = client.get("/rsidebar/compositions", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"compositions": ["c1 # e1"]}


def test_sidebar_queries_usa_la_cache(client, auth_headers, fake_redis, monkeypatch):
    fake_redis.seed_list("key_queries", [json.dumps({"name": "q1"})])
    monkeypatch.setattr(ehrbase_rsidebar, "fetch_get_data", backend_non_atteso)

    response = client.get("/rsidebar/queries", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"queries": [{"name": "q1"}]}


def test_sidebar_queries_cache_miss_aggiorna_redis(
    client, auth_headers, fake_redis, monkeypatch
):
    versions = [{"name": "q1", "version": "1.0.0"}]

    async def fake_get(*args, **kwargs):
        return json_response(200, {"versions": versions})

    monkeypatch.setattr(ehrbase_rsidebar, "fetch_get_data", fake_get)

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


# ---------------------------------------------------------------------------
# liste di definizioni (solo FerroEHR): template ADL 2 e archetypes
# ---------------------------------------------------------------------------
def _ferroehr_backend_non_atteso(*args, **kwargs):
    raise AssertionError("FerroEHR non deve essere chiamato quando la cache e' piena")


def test_sidebar_templates_adl2_usa_la_cache(
    client, ferroehr_auth_headers, fake_redis, monkeypatch
):
    fake_redis.seed_list(
        "key_templates_adl2", ["openEHR-EHR-COMPOSITION.t_x.v1.0.0 # t_x"]
    )
    monkeypatch.setattr(ferroehr_rsidebar, "fetch_get_data", _ferroehr_backend_non_atteso)

    response = client.get("/rsidebar/templates-adl2", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {
        "templates": ["openEHR-EHR-COMPOSITION.t_x.v1.0.0 # t_x"]
    }


def test_sidebar_templates_adl2_cache_miss_aggiorna_redis(
    client, ferroehr_auth_headers, fake_redis, monkeypatch
):
    async def fake_get(*args, **kwargs):
        assert kwargs["url"].endswith("definition/template/adl2")
        return json_response(
            200, [{"template_id": "t1", "concept": "c1"}, {"template_id": "t2"}]
        )

    monkeypatch.setattr(ferroehr_rsidebar, "fetch_get_data", fake_get)

    response = client.get("/rsidebar/templates-adl2", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {"templates": ["t1 # c1", "t2"]}
    assert fake_redis.get_list("key_templates_adl2") == ["t1 # c1", "t2"]


def test_sidebar_archetypes_adl2_aggiorna_la_cache(
    client, ferroehr_auth_headers, fake_redis, monkeypatch
):
    async def fake_get(*args, **kwargs):
        assert kwargs["url"].endswith("definition/archetype/adl2")
        return json_response(200, ["openEHR-EHR-CLUSTER.x.v1.0.0"])

    monkeypatch.setattr(ferroehr_rsidebar, "fetch_get_data", fake_get)

    response = client.get("/rsidebar/archetypes-adl2", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {"archetypes": ["openEHR-EHR-CLUSTER.x.v1.0.0"]}
    assert fake_redis.get_list("key_archetypes_adl2") == ["openEHR-EHR-CLUSTER.x.v1.0.0"]


def test_sidebar_archetypes_adl14_usa_la_cache(
    client, ferroehr_auth_headers, fake_redis, monkeypatch
):
    fake_redis.seed_list("key_archetypes_adl14", ["openEHR-EHR-CLUSTER.x.v1.0.0"])
    monkeypatch.setattr(ferroehr_rsidebar, "fetch_get_data", _ferroehr_backend_non_atteso)

    response = client.get("/rsidebar/archetypes-adl14", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json() == {"archetypes": ["openEHR-EHR-CLUSTER.x.v1.0.0"]}


@pytest.mark.parametrize(
    "path", ["/rsidebar/archetypes-adl14", "/rsidebar/archetypes-adl2"]
)
def test_sidebar_definizioni_su_sessione_ehrbase_restituiscono_400(client, auth_headers, path):
    """EHRbase non conserva archetypes: niente elenco da mostrare."""
    response = client.get(path, headers=auth_headers)

    assert response.status_code == 400
    assert "FerroEHR" in response.json()["detail"]


def test_sidebar_templates_adl2_su_ehrbase_arriva_al_popup(
    client, auth_headers, fake_redis, monkeypatch
):
    """EHRbase dichiara la lista ADL 2 ma risponde 501: il popup lo legge."""

    async def fake_request(request, client, method, url, headers, data):
        assert url.endswith("definition/template/adl2")
        raise HTTPException(
            status_code=400,
            detail=(
                "EHRbase does not implement the ADL2.0 template API: "
                "the server answers 501 Not Implemented"
            ),
        )

    monkeypatch.setattr(ehrbase_rsidebar, "_adl2_request", fake_request)

    response = client.get("/rsidebar/templates-adl2", headers=auth_headers)

    assert response.status_code == 400
    assert "501 Not Implemented" in response.json()["detail"]


def test_sidebar_archetypes_adl2_un_errore_del_server_arriva_al_popup(
    client, ferroehr_auth_headers, fake_redis, monkeypatch
):
    async def fake_get(*args, **kwargs):
        return json_response(404, {"detail": "definition surface not enabled"})

    monkeypatch.setattr(ferroehr_rsidebar, "fetch_get_data", fake_get)

    response = client.get("/rsidebar/archetypes-adl2", headers=ferroehr_auth_headers)

    assert response.status_code == 404
    assert "definition surface not enabled" in response.json()["detail"]
