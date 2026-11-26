"""Unit test per app/security.py."""

from __future__ import annotations

import datetime
from types import SimpleNamespace

import jwt
import pytest
from fastapi import HTTPException

from app.security import create_jwt_token, get_token_from_header, verify_jwt_token

SECRET = "test-secret"


def test_create_and_verify_jwt_token():
    token = create_jwt_token("mario", SECRET)
    decoded = verify_jwt_token(token, SECRET)
    assert decoded["user_id"] == "mario"
    assert "exp" in decoded


def test_verify_jwt_token_firma_errata():
    token = create_jwt_token("mario", "chiave-sbagliata")
    with pytest.raises(HTTPException) as exc:
        verify_jwt_token(token, SECRET)
    assert exc.value.status_code == 401
    assert exc.value.detail == "Invalid token"


def test_verify_jwt_token_scaduto():
    expired = jwt.encode(
        {
            "user_id": "mario",
            "exp": datetime.datetime.now(datetime.timezone.utc)
            - datetime.timedelta(seconds=10),
        },
        SECRET,
        algorithm="HS256",
    )
    with pytest.raises(HTTPException) as exc:
        verify_jwt_token(expired, SECRET)
    assert exc.value.status_code == 401
    assert exc.value.detail == "Token has expired"


def test_verify_jwt_token_malformato():
    with pytest.raises(HTTPException) as exc:
        verify_jwt_token("non-un-token", SECRET)
    assert exc.value.status_code == 401


def test_get_token_from_header_valido():
    request = SimpleNamespace(headers={"Authorization": "Bearer abc.def.ghi"})
    assert get_token_from_header(request) == "abc.def.ghi"


def test_get_token_from_header_assente():
    request = SimpleNamespace(headers={})
    with pytest.raises(HTTPException) as exc:
        get_token_from_header(request)
    assert exc.value.status_code == 401
    assert exc.value.detail == "Unauthorized"


def test_get_token_from_header_schema_errato_restituisce_401():
    request = SimpleNamespace(headers={"Authorization": "Basic abc"})
    with pytest.raises(HTTPException) as exc:
        get_token_from_header(request)
    assert exc.value.status_code == 401
    assert exc.value.detail == "Unauthorized"


@pytest.mark.parametrize(
    "header",
    ["Bearer", "Bearer ", "bearer", "Token abc", ""],
)
def test_get_token_from_header_valori_malformati(header):
    request = SimpleNamespace(headers={"Authorization": header})
    with pytest.raises(HTTPException) as exc:
        get_token_from_header(request)
    assert exc.value.status_code == 401
