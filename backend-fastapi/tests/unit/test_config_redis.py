"""Unit test per configurazione, client Redis e dipendenza Redis."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import HTTPException

from app.backend_redis import myredis
from app.backend_redis.myredis import (
    create_redis_client,
    get_redis_status,
    remove_item_from_redis_list,
)
from app.config import (
    get_config,
    get_cors_origins,
    get_http_timeout_seconds,
    get_secret_key,
    readconfigfromfile,
)
from app.dependencies.redis_dependency import get_redis_client
from tests.fakes import FakeRequest

ENV_KEYS = (
    "EHRBASESERVER_nodename",
    "REDISSERVER_hostname",
    "REDISSERVER_port",
)

CONFIG_FILE = (
    Path(__file__).resolve().parents[2]
    / "app"
    / "configuration"
    / "openehrtool.cfg"
)


def test_readconfigfromfile_legge_il_file_reale():
    nodename, hostname, port = readconfigfromfile(str(CONFIG_FILE))
    assert nodename == "local.ehrbase.org"
    assert hostname == "localhost"
    assert port == "6379"


def test_readconfigfromfile_legge_file_temporaneo(tmp_path):
    settings = tmp_path / "settings.cfg"
    settings.write_text(
        "[EHRBASESERVER]\nnodename = nodo.test\n"
        "[REDISSERVER]\nhostname = redis.test\nport = 6380\n"
    )
    assert readconfigfromfile(str(settings)) == ("nodo.test", "redis.test", "6380")


def test_get_config_usa_il_file_quando_le_env_non_sono_definite(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    assert get_config() == ("local.ehrbase.org", "localhost", "6379")


def test_get_config_le_env_hanno_la_precedenza(monkeypatch):
    monkeypatch.setenv("EHRBASESERVER_nodename", "nodo.env")
    monkeypatch.setenv("REDISSERVER_hostname", "redis.env")
    monkeypatch.setenv("REDISSERVER_port", "7000")
    assert get_config() == ("nodo.env", "redis.env", "7000")


def test_create_redis_client_successo(monkeypatch):
    created = {}

    class FakeStrictRedis:
        def __init__(self, **kwargs):
            created.update(kwargs)

        def ping(self):
            return True

    monkeypatch.setattr(myredis.redis, "StrictRedis", FakeStrictRedis)
    client = create_redis_client("redis-host", 6379)
    assert isinstance(client, FakeStrictRedis)
    assert created == {
        "host": "redis-host",
        "port": 6379,
        "db": 0,
        "decode_responses": True,
    }


def test_create_redis_client_converte_la_porta_in_int(monkeypatch):
    created = {}

    class FakeStrictRedis:
        def __init__(self, **kwargs):
            created.update(kwargs)

        def ping(self):
            return True

    monkeypatch.setattr(myredis.redis, "StrictRedis", FakeStrictRedis)
    create_redis_client("redis-host", "6379")
    assert created["port"] == 6379


def test_create_redis_client_configurazione_mancante_solleva(monkeypatch):
    class FakeStrictRedis:  # pragma: no cover - non deve essere costruito
        def __init__(self, **kwargs):
            raise AssertionError("non deve essere creato")

    monkeypatch.setattr(myredis.redis, "StrictRedis", FakeStrictRedis)
    with pytest.raises(RuntimeError):
        create_redis_client(None, None)
    with pytest.raises(RuntimeError):
        create_redis_client("redis-host", "non-una-porta")


def test_create_redis_client_fallisce_e_solleva(monkeypatch):
    class FakeStrictRedis:
        def __init__(self, **kwargs):
            pass

        def ping(self):
            raise ConnectionError("down")

    monkeypatch.setattr(myredis.redis, "StrictRedis", FakeStrictRedis)
    with pytest.raises(RuntimeError):
        create_redis_client("redis-host", 6379)


def test_get_redis_status_ok(fake_redis):
    assert get_redis_status(fake_redis) == "ok"


def test_get_redis_status_errore(fake_redis):
    fake_redis.fail_ping = True
    assert get_redis_status(fake_redis) == "error"


def test_get_redis_status_oggetto_non_redis():
    assert get_redis_status(object()) == "error"


def test_remove_item_from_redis_list_senza_versione(fake_redis):
    fake_redis.rpush("key_compositions", "c1 # e1", "c2 # e2")
    assert remove_item_from_redis_list(fake_redis, "key_compositions", "c1") == 1
    assert fake_redis.get_list("key_compositions") == ["c2 # e2"]


def test_remove_item_from_redis_list_con_versione(fake_redis):
    fake_redis.rpush(
        "key_queries",
        json.dumps({"name": "q1", "version": "1.0.0", "saved": "true"}),
        json.dumps({"name": "q1", "version": "1.0.1", "saved": "true"}),
    )
    assert (
        remove_item_from_redis_list(fake_redis, "key_queries", "q1", "1.0.1") == 1
    )
    assert json.loads(fake_redis.get_list("key_queries")[0])["version"] == "1.0.0"


def test_remove_item_from_redis_list_nessun_match(fake_redis):
    fake_redis.rpush("key_queries", json.dumps({"name": "q1", "version": "1.0.0"}))
    assert remove_item_from_redis_list(fake_redis, "key_queries", "q1", "9.9.9") == 0


def test_remove_item_from_redis_list_non_cancella_per_sottostringa(fake_redis):
    fake_redis.rpush(
        "key_queries",
        json.dumps({"name": "myquery", "version": "1.0.0"}),
        json.dumps({"name": "othermyquery", "version": "1.0.0.1"}),
    )
    assert remove_item_from_redis_list(fake_redis, "key_queries", "myquery") == 1
    remaining = fake_redis.get_list("key_queries")
    assert len(remaining) == 1
    assert json.loads(remaining[0])["name"] == "othermyquery"


def test_remove_item_from_redis_list_versione_non_ambigua(fake_redis):
    fake_redis.rpush(
        "key_queries",
        json.dumps({"name": "q1", "version": "1.0.0"}),
        json.dumps({"name": "q1", "version": "1.0.0.1"}),
    )
    assert remove_item_from_redis_list(fake_redis, "key_queries", "q1", "1.0.0") == 1
    remaining = fake_redis.get_list("key_queries")
    assert json.loads(remaining[0])["version"] == "1.0.0.1"


def test_get_redis_client_restituisce_il_client(fake_redis):
    request = FakeRequest(redis_client=fake_redis)
    assert get_redis_client(request) is fake_redis


def test_get_redis_client_none_solleva_500():
    request = FakeRequest(redis_client=None)
    with pytest.raises(HTTPException) as exc:
        get_redis_client(request)
    assert exc.value.status_code == 500


# -- secret key ------------------------------------------------------------


def test_get_secret_key_dall_env(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "chiave-di-test")
    assert get_secret_key() == "chiave-di-test"


def test_get_secret_key_mancante_solleva(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError):
        get_secret_key()


# -- timeout HTTP ----------------------------------------------------------


def test_get_http_timeout_default(monkeypatch):
    monkeypatch.delenv("HTTP_TIMEOUT_SECONDS", raising=False)
    assert get_http_timeout_seconds() == 20


def test_get_http_timeout_dall_env(monkeypatch):
    monkeypatch.setenv("HTTP_TIMEOUT_SECONDS", "45")
    assert get_http_timeout_seconds() == 45


@pytest.mark.parametrize("value", ["zero", "0", "-3"])
def test_get_http_timeout_valore_non_valido_solleva(monkeypatch, value):
    monkeypatch.setenv("HTTP_TIMEOUT_SECONDS", value)
    with pytest.raises(RuntimeError):
        get_http_timeout_seconds()


# -- CORS ------------------------------------------------------------------


def test_get_cors_origins_default(monkeypatch):
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    assert get_cors_origins() == [
        "http://frontend.localhost",
        "http://frontend.localhost:5173",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def test_get_cors_origins_default_include_il_port_del_dev_server(monkeypatch):
    """Il frontend in dev (Vite) ha la porta nell'origine: deve essere ammesso."""
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    assert "http://frontend.localhost:5173" in get_cors_origins()


def test_get_cors_origins_da_env_lista(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "http://a.test, https://b.test")
    assert get_cors_origins() == ["http://a.test", "https://b.test"]


# -- file di settings ------------------------------------------------------


def test_readconfigfromfile_redis_mancante_solleva(tmp_path):
    settings = tmp_path / "settings.cfg"
    settings.write_text("[EHRBASESERVER]\nnodename = nodo.test\n")
    with pytest.raises(RuntimeError):
        readconfigfromfile(str(settings))
