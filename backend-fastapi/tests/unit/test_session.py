"""Unit test per le sessioni per-utente in Redis (B3)."""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from app.dependencies.session_dependency import (
    SESSION_PREFIX,
    create_session,
    delete_session,
    get_session,
    get_user_session,
)
from app.security import create_jwt_token
from tests.fakes import FakeRequest

SECRET = "test-secret-key"


def test_create_and_get_session_roundtrip(fake_redis):
    session_id = create_session(fake_redis, {"username": "u", "auth": "Basic x"})
    assert fake_redis.get(SESSION_PREFIX + session_id)
    assert get_session(fake_redis, session_id) == {"username": "u", "auth": "Basic x"}


def test_get_session_sconosciuta_restituisce_none(fake_redis):
    assert get_session(fake_redis, "inesistente") is None


def test_delete_session_rimuove_i_dati(fake_redis):
    session_id = create_session(fake_redis, {"username": "u"})
    delete_session(fake_redis, session_id)
    assert get_session(fake_redis, session_id) is None


def test_sessioni_diverse_hanno_id_diversi(fake_redis):
    a = create_session(fake_redis, {"username": "u1"})
    b = create_session(fake_redis, {"username": "u2"})
    assert a != b
    assert get_session(fake_redis, a)["username"] == "u1"
    assert get_session(fake_redis, b)["username"] == "u2"


def test_get_user_session_carica_la_sessione(fake_redis):
    request = FakeRequest(secret_key=SECRET)
    session_id = create_session(fake_redis, {"auth": "Basic x"})
    token = create_jwt_token("u", SECRET, session_id=session_id)

    session = get_user_session(request, fake_redis, token)

    assert session == {"auth": "Basic x"}
    assert request.state.session_id == session_id


def test_get_user_session_senza_session_id_restituisce_401(fake_redis):
    request = FakeRequest(secret_key=SECRET)
    token = create_jwt_token("u", SECRET)

    with pytest.raises(HTTPException) as exc:
        get_user_session(request, fake_redis, token)
    assert exc.value.status_code == 401


def test_get_user_session_sessione_scaduta_restituisce_401(fake_redis):
    request = FakeRequest(secret_key=SECRET)
    token = create_jwt_token("u", SECRET, session_id="cancellata")

    with pytest.raises(HTTPException) as exc:
        get_user_session(request, fake_redis, token)
    assert exc.value.status_code == 401


def test_get_user_session_token_non_valido_restituisce_401(fake_redis):
    request = FakeRequest(secret_key=SECRET)

    with pytest.raises(HTTPException) as exc:
        get_user_session(request, fake_redis, "non-un-token")
    assert exc.value.status_code == 401
