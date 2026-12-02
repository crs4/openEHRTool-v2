"""Unit test per le funzioni sidebar e la cache Redis."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager

import pytest
from fastapi import HTTPException

from app.backend_ehrbase.sidebar.rsidebar import rsidebar
from app.backend_ferroehr.sidebar.rsidebar import rsidebar as ferroehr_rsidebar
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


# ---------------------------------------------------------------------------
# parties: dominio FerroEHR-only, letto dall'AQL demografica
# ---------------------------------------------------------------------------
def patch_ferroehr_aql(monkeypatch, responses, errors=None):
    """Risponde alle AQL demografiche con il dizionario {radice: risposta}.

    ``errors`` mappa invece una radice sull'eccezione che la chiamata HTTP
    solleva: è la via reale, perché fetch_post_data trasforma un 4xx del
    server in una HTTPException con il problem detail di FerroEHR.
    """
    calls = []
    errors = errors or {}

    class FakeClient:
        pass

    @asynccontextmanager
    async def fake_shared_client(request):
        yield FakeClient()

    async def fake_post(*args, **kwargs):
        body = json.loads(kwargs["data"])["q"]
        calls.append({"url": kwargs["url"], "aql": body})
        root = body.split(" FROM ")[1].split(" ")[0]
        if root in errors:
            raise errors[root]
        if root not in responses:
            raise AssertionError(f"AQL non attesa per {root}: {body}")
        return responses[root]

    monkeypatch.setattr(ferroehr_rsidebar, "shared_http_client", fake_shared_client)
    monkeypatch.setattr(ferroehr_rsidebar, "fetch_post_data", fake_post)
    return calls


def test_sidebar_parties_sono_solo_le_radici_interrogabili():
    """AGENT e GROUP non sono radici AQL: interrogarli significa un 400 certo."""
    assert [root for _, root in ferroehr_rsidebar.PARTY_AQL_ROOTS] == ["PERSON", "ORGANISATION", "ROLE"]


async def test_sidebar_parties_usa_la_cache(monkeypatch, fake_request, fake_redis):
    patch_ferroehr_aql(monkeypatch, {})
    fake_redis.seed_list(
        "key_parties", ["01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1 # person"]
    )

    result = await ferroehr_rsidebar.get_sidebar_parties_ferroehr(
        fake_request, "Basic x", URL_BASE, fake_redis
    )

    assert result == [
        "01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1 # person"
    ]


async def test_sidebar_parties_uniscono_le_radici_e_scrivono_redis(
    monkeypatch, fake_request, fake_redis
):
    calls = patch_ferroehr_aql(
        monkeypatch,
        {
            "PERSON": json_response(200, {"rows": [["p1"], ["p2"]]}),
            "ORGANISATION": json_response(200, {"rows": []}),
            "ROLE": json_response(200, {"rows": [["r1"]]}),
        },
    )

    result = await ferroehr_rsidebar.get_sidebar_parties_ferroehr(
        fake_request, "Basic x", URL_BASE, fake_redis
    )

    # ogni riga porta il tipo del party: è ciò che il popup deve mostrare
    assert result == ["p1 # person", "p2 # person", "r1 # role"]
    assert [call["aql"] for call in calls] == [
        "SELECT p/uid/value FROM PERSON p",
        "SELECT p/uid/value FROM ORGANISATION p",
        "SELECT p/uid/value FROM ROLE p",
    ]
    assert fake_redis.get_list("key_parties") == result


async def test_sidebar_parties_una_radice_negata_propaga_il_motivo(
    monkeypatch, fake_request, fake_redis
):
    """Il problem detail di FerroEHR arriva alla route: il popup lo mostra."""
    patch_ferroehr_aql(
        monkeypatch,
        {"PERSON": json_response(200, {"rows": [["p1"]]})},
        errors={
            "ORGANISATION": HTTPException(
                status_code=400, detail="HTTP Error: AGENT is not a demographic root"
            )
        },
    )

    with pytest.raises(HTTPException) as exc:
        await ferroehr_rsidebar.get_sidebar_parties_ferroehr(
            fake_request, "Basic x", URL_BASE, fake_redis
        )

    assert exc.value.status_code == 400
    assert "not a demographic root" in exc.value.detail


async def test_sidebar_parties_una_radice_negata_rendero_indisponibile(
    monkeypatch, fake_request, fake_redis
):
    patch_ferroehr_aql(
        monkeypatch,
        {
            "PERSON": json_response(200, {"rows": [["p1"]]}),
            "ORGANISATION": json_response(400, {"detail": "not a demographic root"}),
            "ROLE": json_response(200, {"rows": []}),
        },
    )

    result = await ferroehr_rsidebar.get_sidebar_parties_ferroehr(
        fake_request, "Basic x", URL_BASE, fake_redis
    )

    assert result == ["Unavailable"]


# ---------------------------------------------------------------------------
# definizioni conservate: template ADL 2 e archetypes (solo FerroEHR)
# ---------------------------------------------------------------------------
URL_BASE_EXT = "http://ferroehr.test/rest/extensions/v1/"


def patch_ferroehr_get(monkeypatch, response=None):
    """Risponde alla GET di una lista di definizioni e registra l'URL.

    ``response=None`` rende la chiamata un errore: la cache piena non deve
    mai arrivare al server.
    """
    calls = []

    class FakeClient:
        pass

    @asynccontextmanager
    async def fake_shared_client(request):
        yield FakeClient()

    async def fake_get(*args, **kwargs):
        calls.append({"url": kwargs["url"], "params": kwargs.get("params")})
        if response is None:
            raise AssertionError("fetch_get_data non atteso")
        return response()

    monkeypatch.setattr(ferroehr_rsidebar, "shared_http_client", fake_shared_client)
    monkeypatch.setattr(ferroehr_rsidebar, "fetch_get_data", fake_get)
    return calls


async def test_sidebar_templates_adl2_usa_la_cache(monkeypatch, fake_request, fake_redis):
    patch_ferroehr_get(monkeypatch)
    fake_redis.seed_list("key_templates_adl2", ["openEHR-EHR-COMPOSITION.t_x.v1.0.0 # t_x"])

    result = await ferroehr_rsidebar.get_sidebar_templates_adl2_ferroehr(
        fake_request, "Basic x", URL_BASE, fake_redis
    )

    assert result == ["openEHR-EHR-COMPOSITION.t_x.v1.0.0 # t_x"]


async def test_sidebar_templates_adl2_uniscono_id_e_concept(
    monkeypatch, fake_request, fake_redis
):
    calls = patch_ferroehr_get(
        monkeypatch,
        lambda: json_response(
            200,
            [
                {"template_id": "t1", "concept": "c1", "created_timestamp": "2026"},
                {"template_id": "t2", "concept": "c2"},
            ],
        ),
    )

    result = await ferroehr_rsidebar.get_sidebar_templates_adl2_ferroehr(
        fake_request, "Basic x", URL_BASE, fake_redis
    )

    assert result == ["t1 # c1", "t2 # c2"]
    assert calls[0]["url"] == URL_BASE + "definition/template/adl2"
    # la lista e' paginata: senza fetch il server ne restituisce solo un pezzo
    assert calls[0]["params"] == {"offset": 0, "fetch": 1000}
    # rpush: il popup rilegge con lrange e deve vedere l'ordine del server
    assert fake_redis.get_list("key_templates_adl2") == ["t1 # c1", "t2 # c2"]


async def test_sidebar_templates_adl2_senza_concept_mostra_solo_il_id(
    monkeypatch, fake_request, fake_redis
):
    patch_ferroehr_get(
        monkeypatch, lambda: json_response(200, [{"template_id": "t1"}])
    )

    result = await ferroehr_rsidebar.get_sidebar_templates_adl2_ferroehr(
        fake_request, "Basic x", URL_BASE, fake_redis
    )

    assert result == ["t1"]


async def test_sidebar_archetypes_adl14_chiedono_le_estensioni(
    monkeypatch, fake_request, fake_redis
):
    calls = patch_ferroehr_get(
        monkeypatch, lambda: json_response(200, ["openEHR-EHR-CLUSTER.x.v1.0.0"])
    )

    result = await ferroehr_rsidebar.get_sidebar_archetypes_adl14_ferroehr(
        fake_request, "Basic x", URL_BASE_EXT, fake_redis
    )

    assert result == ["openEHR-EHR-CLUSTER.x.v1.0.0"]
    assert calls[0]["url"] == URL_BASE_EXT + "definition/archetype/adl1.4"
    assert fake_redis.get_list("key_archetypes_adl14") == ["openEHR-EHR-CLUSTER.x.v1.0.0"]


async def test_sidebar_archetypes_adl2_usa_la_cache(monkeypatch, fake_request, fake_redis):
    patch_ferroehr_get(monkeypatch)
    fake_redis.seed_list("key_archetypes_adl2", ["openEHR-EHR-CLUSTER.x.v1.0.0"])

    result = await ferroehr_rsidebar.get_sidebar_archetypes_adl2_ferroehr(
        fake_request, "Basic x", URL_BASE_EXT, fake_redis
    )

    assert result == ["openEHR-EHR-CLUSTER.x.v1.0.0"]


async def test_sidebar_definizioni_lista_vuota_lascia_la_cache_vuota(
    monkeypatch, fake_request, fake_redis
):
    """Niente definizioni conservate e' una risposta, non un errore.

    La cache resta vuota cosi la prossima apertura del popup chiede di nuovo:
    una cache vuota non puo' essere scambiata per 'nessuna definizione'.
    """
    patch_ferroehr_get(monkeypatch, lambda: json_response(200, []))

    result = await ferroehr_rsidebar.get_sidebar_archetypes_adl14_ferroehr(
        fake_request, "Basic x", URL_BASE_EXT, fake_redis
    )

    assert result == []
    assert fake_redis.get_list("key_archetypes_adl14") == []


async def test_sidebar_definizioni_un_4xx_porta_il_motivo_del_server(
    monkeypatch, fake_request, fake_redis
):
    patch_ferroehr_get(
        monkeypatch,
        lambda: json_response(404, {"detail": "no such definition surface"}),
    )

    with pytest.raises(HTTPException) as exc:
        await ferroehr_rsidebar.get_sidebar_archetypes_adl2_ferroehr(
            fake_request, "Basic x", URL_BASE_EXT, fake_redis
        )

    assert exc.value.status_code == 404
    assert "no such definition surface" in exc.value.detail
