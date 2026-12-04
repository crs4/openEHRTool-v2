"""Piccoli doppi di test condivisi.

Nessuno di questi oggetti apre connessioni reali verso Redis, EHRBase o rete.
"""

from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import Any

import httpx
from fastapi import HTTPException


class FakeRedis:
    """Sottoinsieme minimo di redis.StrictRedis usato dal backend.

    Supporta solo le operazioni effettivamente chiamate dal codice applicativo
    (ping, exists, llen, lrange, lpush, rpush, delete, lrem).
    """

    def __init__(self) -> None:
        self._data: dict[str, list[str]] = {}
        self.fail_ping = False
        self.fail_rpush = False

    # -- connessione -------------------------------------------------------
    def ping(self) -> bool:
        if self.fail_ping:
            raise ConnectionError("redis non raggiungibile")
        return True

    # -- chiavi ------------------------------------------------------------
    def exists(self, key: str) -> int:
        return 1 if self._data.get(key) else 0

    def keys(self, pattern: str = "*") -> list[str]:
        import fnmatch

        return [k for k in self._data if fnmatch.fnmatch(k, pattern)]

    def get(self, key: str) -> str | None:
        return self._data.get(key)

    def set(self, key: str, value: str, ex: int | None = None) -> None:
        self._data[key] = value

    def delete(self, *keys: str) -> int:
        # redis-py takes any number of keys and answers how many were removed
        return sum(1 for key in keys if self._data.pop(key, None) is not None)

    # -- liste -------------------------------------------------------------
    def llen(self, key: str) -> int:
        return len(self._data.get(key, []))

    def lrange(self, key: str, start: int, end: int) -> list[str]:
        values = list(self._data.get(key, []))
        if end == -1:
            end = len(values) - 1
        if start < 0:
            start = max(len(values) + start, 0)
        if end < 0:
            end = len(values) + end
        return values[start : end + 1]

    def lpush(self, key: str, *values: Any) -> int:
        target = self._data.setdefault(key, [])
        for value in values:
            target.insert(0, value)
        return len(target)

    def rpush(self, key: str, *values: Any) -> int:
        if self.fail_rpush:
            raise ConnectionError("rpush fallita")
        target = self._data.setdefault(key, [])
        target.extend(values)
        return len(target)

    def lrem(self, key: str, count: int, value: str) -> int:
        values = self._data.get(key, [])
        if count == 0:
            remaining = [item for item in values if item != value]
            removed = len(values) - len(remaining)
        elif count > 0:
            remaining, removed = [], 0
            for item in values:
                if item == value and removed < count:
                    removed += 1
                else:
                    remaining.append(item)
        else:
            remaining, removed = [], 0
            for item in reversed(values):
                if item == value and removed < abs(count):
                    removed += 1
                else:
                    remaining.insert(0, item)
        self._data[key] = remaining
        return removed

    # -- utility di test ---------------------------------------------------
    def seed_list(self, key: str, values: list[str]) -> None:
        self._data[key] = list(values)

    def get_list(self, key: str) -> list[str]:
        return list(self._data.get(key, []))


class FakeRequest:
    """Request minimale: il backend usa solo request.app.state."""

    def __init__(self, **state: Any) -> None:
        state.setdefault("logger", logging.getLogger("tests.fake_request"))
        self.app = SimpleNamespace(state=SimpleNamespace(**state))
        self.state = SimpleNamespace()


class FakeHTTP:
    """Doppio degli helper fetch_get_data/fetch_post_data/fetch_put_data/fetch_delete_data.

    Registra ogni chiamata (url, header, body, params) e restituisce in ordine
    le risposte aggiunte con add(). Una chiamata non prevista fa fallire il test.
    """

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.queues = {"get": [], "post": [], "put": [], "delete": []}
        self.failures = {"get": [], "post": [], "put": [], "delete": []}

    def add(self, method: str, response: httpx.Response) -> "FakeHTTP":
        self.queues[method].append(response)
        return self

    def fail(self, method: str, status_code: int, detail: str) -> "FakeHTTP":
        """La prossima chiamata di ``method`` solleva come fa l'helper vero.

        Gli helper ``fetch_*`` convertono ogni 4xx del server in una
        ``HTTPException`` che porta il detail del server: un test che vuole
        verificare la gestione dell'errore ha bisogno di questo comportamento,
        non della risposta cruda (che il codice reale non vede mai).
        """
        self.failures[method].append((status_code, detail))
        return self

    async def _call(self, method, client, url, headers, data=None, params=None, timeout=None):
        self.calls.append(
            {
                "method": method,
                "url": url,
                "headers": headers,
                "data": data,
                "params": params,
            }
        )
        if self.failures[method]:
            status_code, detail = self.failures[method].pop(0)
            raise HTTPException(status_code=status_code, detail=detail)
        if not self.queues[method]:
            raise AssertionError(f"chiamata {method} non prevista: {url}")
        return self.queues[method].pop(0)

    async def get(self, client, url, headers, params=None, timeout=None):
        return await self._call("get", client, url, headers, params=params, timeout=timeout)

    async def post(self, client, url, headers, data=None, params=None, timeout=None):
        return await self._call(
            "post", client, url, headers, data=data, params=params, timeout=timeout
        )

    async def put(self, client, url, headers, data=None, params=None, timeout=None):
        return await self._call(
            "put", client, url, headers, data=data, params=params, timeout=timeout
        )

    async def delete(self, client, url, headers, params=None, data=None, timeout=None):
        return await self._call(
            "delete", client, url, headers, data=data, params=params, timeout=timeout
        )


def install_http(monkeypatch, module) -> FakeHTTP:
    """Installa FakeHTTP sugli helper HTTP del modulo dato."""
    http = FakeHTTP()
    monkeypatch.setattr(module, "fetch_get_data", http.get, raising=False)
    monkeypatch.setattr(module, "fetch_post_data", http.post, raising=False)
    monkeypatch.setattr(module, "fetch_put_data", http.put, raising=False)
    monkeypatch.setattr(module, "fetch_delete_data", http.delete, raising=False)
    return http


def json_response(
    status_code: int = 200,
    payload: Any = None,
    headers: dict[str, str] | None = None,
    url: str = "http://ehrbase.test",
) -> httpx.Response:
    """httpx.Response con request associata, così raise_for_status() funziona."""
    return httpx.Response(
        status_code,
        json=payload,
        headers=headers or {},
        request=httpx.Request("GET", url),
    )


def text_response(
    status_code: int = 200,
    text: str = "",
    headers: dict[str, str] | None = None,
    url: str = "http://ehrbase.test",
) -> httpx.Response:
    return httpx.Response(
        status_code,
        text=text,
        headers=headers or {},
        request=httpx.Request("GET", url),
    )
