"""Per-user sessions stored in Redis.

Login stores the EHRBase credentials and URL prefixes under a random session
id; the JWT carries that id, so every request resolves its own session
instead of reading shared ``app.state`` values (which previously leaked one
user's credentials to every other user of the same backend).
"""

from __future__ import annotations

import json
import secrets
from typing import Any, Optional

import redis as redis_module
from fastapi import Depends, HTTPException, Request

from app.dependencies.redis_dependency import get_redis_client
from app.security import get_token_from_header, verify_jwt_token

SESSION_PREFIX = "session:"
SESSION_TTL_SECONDS = 8 * 60 * 60


def create_session(
    redis_client: redis_module.StrictRedis, data: dict[str, Any]
) -> str:
    """Store session data in Redis, return the new session id."""
    session_id = secrets.token_urlsafe(32)
    redis_client.set(
        SESSION_PREFIX + session_id,
        json.dumps(data),
        ex=SESSION_TTL_SECONDS,
    )
    return session_id


def get_session(
    redis_client: redis_module.StrictRedis, session_id: str
) -> Optional[dict[str, Any]]:
    """Return the session payload, or None when missing/expired."""
    raw = redis_client.get(SESSION_PREFIX + session_id)
    if raw is None:
        return None
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    try:
        return json.loads(raw)
    except ValueError:
        return None


def delete_session(redis_client: redis_module.StrictRedis, session_id: str) -> None:
    redis_client.delete(SESSION_PREFIX + session_id)


def get_user_session(
    request: Request,
    redis_client: redis_module.StrictRedis,
    token: str,
) -> dict[str, Any]:
    """Validate the JWT and load its session; raise 401 when invalid."""
    secret_key = getattr(request.app.state, "secret_key", None)
    if not secret_key:
        raise HTTPException(status_code=500, detail="Server configuration error")
    decoded = verify_jwt_token(token, secret_key)
    session_id = decoded.get("session_id") if isinstance(decoded, dict) else None
    if not session_id:
        raise HTTPException(status_code=401, detail="Unauthorized")
    session = get_session(redis_client, session_id)
    if session is None:
        raise HTTPException(status_code=401, detail="Session expired or not found")
    request.state.session = session
    request.state.session_id = session_id
    return session


def require_session(
    request: Request,
    redis_client: redis_module.StrictRedis = Depends(get_redis_client),
    token: str = Depends(get_token_from_header),
) -> dict[str, Any]:
    """FastAPI dependency wrapper around :func:`get_user_session`."""
    return get_user_session(request, redis_client, token)
