"""Unit test per gli helper HTTP del package FerroEHR.

FerroEHR legge la query string alla lettera (RFC 3986): uno spazio codificato
come ``+``, come fa httpx quando riceve ``params=``, diventa un token
illegale dell'AQL (``unexpected token "+"``). Gli helper del package
costruiscono quindi la query string da soli, con la percent-encoding.
"""

from __future__ import annotations

import httpx
import pytest
from fastapi import HTTPException

from app.backend_ferroehr import fetch_get_data, fetch_post_data, fetch_put_data


class _RecordingClient:
    """Cattura l'URL e i params che arrivano davvero a httpx."""

    def __init__(self) -> None:
        self.calls: list[dict] = []

    def _response(self, method: str, url: str) -> httpx.Response:
        request = httpx.Request(method, url)
        return httpx.Response(200, json={}, request=request)

    async def get(self, url, headers=None, params=None, timeout=None):
        self.calls.append({"url": url, "params": params})
        return self._response("GET", url)

    async def post(self, url, headers=None, data=None, params=None, timeout=None):
        self.calls.append({"url": url, "params": params, "data": data})
        return self._response("POST", url)

    async def put(self, url, headers=None, data=None, params=None, timeout=None):
        self.calls.append({"url": url, "params": params, "data": data})
        return self._response("PUT", url)


async def test_get_codifica_gli_spazi_con_percent_encoding():
    client = _RecordingClient()

    await fetch_get_data(
        client=client,
        url="http://ferroehr.test/rest/openehr/v1/query/aql",
        headers={},
        params={"q": "SELECT e/ehr_id/value FROM EHR e", "fetch": 10},
        timeout=30,
    )

    call = client.calls[0]
    assert call["params"] is None
    assert "q=SELECT%20e%2Fehr_id%2Fvalue%20FROM%20EHR%20e" in call["url"]
    assert "&fetch=10" in call["url"]
    assert "+" not in call["url"]


async def test_get_lascia_stessa_url_senza_params():
    client = _RecordingClient()

    await fetch_get_data(
        client=client,
        url="http://ferroehr.test/rest/openehr/v1/ehr",
        headers={},
        timeout=30,
    )

    assert client.calls[0]["url"] == "http://ferroehr.test/rest/openehr/v1/ehr"
    assert client.calls[0]["params"] is None


async def test_params_valid_escaped_non_diventano_piu():
    client = _RecordingClient()

    await fetch_get_data(
        client=client,
        url="http://ferroehr.test/rest/openehr/v1/query/aql",
        headers={},
        params={"q": "SELECT c WHERE c/uid = 'a+b'", "$name": "Mario Rossi"},
        timeout=30,
    )

    url = client.calls[0]["url"]
    assert "%2B" in url
    assert "%24name=Mario%20Rossi" in url


async def test_post_e_put_spostano_i_params_sull_url():
    client = _RecordingClient()

    await fetch_post_data(
        client=client,
        url="http://ferroehr.test/rest/extensions/v1/admin/report",
        headers={},
        data="{}",
        params={"a_service": "audit log"},
        timeout=30,
    )
    await fetch_put_data(
        client=client,
        url="http://ferroehr.test/rest/openehr/v1/definition/query/x?dry_run=true",
        headers={},
        data="{}",
        params={"other": "a b"},
        timeout=30,
    )

    assert client.calls[0]["url"].endswith("?a_service=audit%20log")
    assert client.calls[0]["params"] is None
    assert client.calls[1]["url"].endswith("?dry_run=true&other=a%20b")
    assert client.calls[1]["params"] is None


class _UnreachableClient:
    """Client che fallisce prima di arrivare al server (DNS o porta chiusa)."""

    async def get(self, url, headers=None, params=None, timeout=None):
        raise httpx.ConnectError(
            "[Errno -2] Name or service not known", request=httpx.Request("GET", url)
        )


async def test_gli_helper_ferroehr_traducono_un_host_irraggiungibile_in_400():
    """Il wrapper FerroEHR eredita il comportamento degli helper condivisi."""
    with pytest.raises(HTTPException) as exc:
        await fetch_get_data(
            client=_UnreachableClient(),
            url="http://locahost:8080/rest/openehr/v1/definition/template/adl2",
            headers={},
        )

    assert exc.value.status_code == 400
    assert "locahost" in exc.value.detail
    assert "cannot be resolved" in exc.value.detail
