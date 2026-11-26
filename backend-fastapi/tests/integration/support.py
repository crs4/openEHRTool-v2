from __future__ import annotations

from typing import Any


def install(
    monkeypatch,
    module: Any,
    name: str,
    *,
    result: Any = None,
    error: Exception | None = None,
):
    """Sostituisce una coroutine del modulo con un fake controllabile."""

    async def fake(*args, **kwargs):
        if error is not None:
            raise error
        return result

    monkeypatch.setattr(module, name, fake)
    return fake


def log_lines(fake_redis) -> list[str]:
    return fake_redis.get_list("log")
