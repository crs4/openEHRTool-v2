"""Unit test per gli helper HTTP verso EHRBase (app/backend_ehrbase/__init__.py)."""

from __future__ import annotations

import httpx
import pytest
from fastapi import HTTPException

from app.backend_ehrbase import (
    fetch_delete_data,
    fetch_get_data,
    fetch_post_data,
    fetch_put_data,
    http_error_detail,
)


def make_client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_fetch_get_data_successo_e_parametri():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["method"] = request.method
        seen["url"] = str(request.url)
        seen["format"] = request.url.params.get("format")
        return httpx.Response(200, json={"ok": True})

    async with make_client(handler) as client:
        response = await fetch_get_data(
            client,
            "http://ehrbase.test/rest/openehr/v1/definition/template/adl1.4",
            {"Authorization": "Basic x"},
            params={"format": "json"},
        )

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert seen == {
        "method": "GET",
        "url": (
            "http://ehrbase.test/rest/openehr/v1/definition/template/adl1.4"
            "?format=json"
        ),
        "format": "json",
    }


async def test_fetch_post_put_delete_successo():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.content.decode()))
        return httpx.Response(200, json={"method": request.method})

    async with make_client(handler) as client:
        post = await fetch_post_data(
            client, "http://ehrbase.test/post", {}, data="corpo"
        )
        put = await fetch_put_data(
            client, "http://ehrbase.test/put", {}, data="corpo"
        )
        delete = await fetch_delete_data(
            client, "http://ehrbase.test/delete", {}, params={"x": "1"}
        )

    assert post.json() == {"method": "POST"}
    assert put.json() == {"method": "PUT"}
    assert delete.status_code == 200
    assert calls == [("POST", "corpo"), ("PUT", "corpo"), ("DELETE", "")]


async def test_fetch_delete_data_con_body_usa_request():
    """L'Item Tag DELETE di EHRbase porta gli id nel body."""
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.content.decode()))
        return httpx.Response(204)

    async with make_client(handler) as client:
        response = await fetch_delete_data(
            client, "http://ehrbase.test/tags", {}, data='["id-1"]'
        )

    assert response.status_code == 204
    assert calls == [("DELETE", '["id-1"]')]


@pytest.mark.parametrize(
    "fetch",
    [fetch_get_data, fetch_post_data, fetch_put_data, fetch_delete_data],
)
async def test_fetch_4xx_json_diventa_http_exception(fetch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "not found"})

    async with make_client(handler) as client:
        with pytest.raises(HTTPException) as exc:
            await fetch(client, "http://ehrbase.test/x", {})

    assert exc.value.status_code == 404
    assert "HTTP Error" in exc.value.detail


async def test_fetch_4xx_testuale_diventa_http_exception():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, text="bad request")

    async with make_client(handler) as client:
        with pytest.raises(HTTPException) as exc:
            await fetch_post_data(client, "http://ehrbase.test/x", {})

    assert exc.value.status_code == 400
    assert "bad request" in exc.value.detail


@pytest.mark.parametrize(
    "fetch",
    [fetch_get_data, fetch_post_data, fetch_put_data, fetch_delete_data],
)
async def test_fetch_5xx_diventa_500(fetch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="boom")

    async with make_client(handler) as client:
        with pytest.raises(HTTPException) as exc:
            await fetch(client, "http://ehrbase.test/x", {})

    assert exc.value.status_code == 500


@pytest.mark.parametrize(
    "fetch",
    [fetch_get_data, fetch_post_data, fetch_put_data, fetch_delete_data],
)
async def test_fetch_errore_di_rete_diventa_400_leggibile(fetch):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    async with make_client(handler) as client:
        with pytest.raises(HTTPException) as exc:
            await fetch(client, "http://ehrbase.test:8080/x", {})

    assert exc.value.status_code == 400
    assert exc.value.detail == (
        "Cannot reach the EHR server at 'ehrbase.test': "
        "the connection to 'ehrbase.test' was refused"
    )


async def test_fetch_host_non_risolvibile_indica_il_typo():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(
            "[Errno -2] Name or service not known", request=request
        )

    async with make_client(handler) as client:
        with pytest.raises(HTTPException) as exc:
            await fetch_get_data(client, "http://locahost:8080/rest/status", {})

    assert exc.value.status_code == 400
    assert "locahost" in exc.value.detail
    assert "cannot be resolved" in exc.value.detail


async def test_fetch_timeout_diventa_400():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    async with make_client(handler) as client:
        with pytest.raises(HTTPException) as exc:
            await fetch_get_data(client, "http://ehrbase.test/x", {})

    assert exc.value.status_code == 400
    assert exc.value.detail == (
        "Cannot reach the EHR server at 'ehrbase.test': the request timed out"
    )


# ---------------------------------------------------------------------------
# http_error_detail: il problema di validazione di FerroEHR deve dire cosa
# correggere nel file, non solo quanti path sono falliti
# ---------------------------------------------------------------------------
def _response(payload) -> httpx.Response:
    request = httpx.Request("POST", "http://ferroehr.test/x")
    return httpx.Response(400, json=payload, request=request)


def test_http_error_detail_elenca_i_path_falliti():
    detail = http_error_detail(
        _response(
            {
                "type": "about:blank",
                "title": "Bad Request",
                "status": 400,
                "detail": "the content fails validation at 1 path(s)",
                "instance": "urn:uuid:b5aa79af",
                "errors": [
                    {
                        "path": "RESOURCE_DESCRIPTION.Original_author_valid",
                        "detail": "the description's original_author is empty",
                    }
                ],
            }
        )
    )

    assert detail == (
        "the content fails validation at 1 path(s); "
        "RESOURCE_DESCRIPTION.Original_author_valid: "
        "the description's original_author is empty"
    )


def test_http_error_detail_senza_errors_usa_il_detail():
    assert http_error_detail(
        _response({"title": "Bad Request", "detail": "unknown archetype"})
    ) == "unknown archetype"


def test_http_error_detail_corpo_non_json():
    request = httpx.Request("GET", "http://ehrbase.test/x")
    assert http_error_detail(httpx.Response(400, text="boom", request=request)) == "boom"
    assert http_error_detail(httpx.Response(400, request=request)) == "No content in response"


async def test_fetch_400_con_errors_diventa_leggibile():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400,
            json={
                "title": "Bad Request",
                "detail": "the content fails validation at 1 path(s)",
                "errors": [
                    {
                        "path": "RESOURCE_DESCRIPTION.Original_author_valid",
                        "detail": "the description's original_author is empty",
                    }
                ],
            },
            request=request,
        )

    async with make_client(handler) as client:
        with pytest.raises(HTTPException) as exc:
            await fetch_post_data(client, "http://ferroehr.test/x", {}, data="x")

    assert exc.value.status_code == 400
    assert "RESOURCE_DESCRIPTION.Original_author_valid" in exc.value.detail
    assert "original_author is empty" in exc.value.detail
