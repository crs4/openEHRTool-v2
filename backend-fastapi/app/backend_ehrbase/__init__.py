import contextlib
import datetime
import json
import httpx
from url_normalize import url_normalize
from app.backend_redis.myredis import get_redis_status
from fastapi import HTTPException

DEFAULT_HTTP_TIMEOUT_SECONDS = 20

# Shared client so that connections to EHRBase are pooled and reused
# instead of opening a new TLS/TCP connection for every request.
_shared_client: httpx.AsyncClient | None = None


def init_http_client(timeout: int = DEFAULT_HTTP_TIMEOUT_SECONDS) -> httpx.AsyncClient:
    """Create the shared AsyncClient (called once from the app lifespan)."""
    global _shared_client
    if _shared_client is None or _shared_client.is_closed:
        _shared_client = httpx.AsyncClient(timeout=timeout)
    return _shared_client


async def close_http_client() -> None:
    """Close the shared AsyncClient (called on app shutdown)."""
    global _shared_client
    if _shared_client is not None and not _shared_client.is_closed:
        await _shared_client.aclose()
    _shared_client = None


def get_http_client(request) -> httpx.AsyncClient:
    """Return the shared AsyncClient, creating it lazily if needed."""
    client = getattr(getattr(request, "app", None), "state", None)
    client = getattr(client, "httpx_client", None) if client is not None else None
    if isinstance(client, httpx.AsyncClient) and not client.is_closed:
        return client
    return init_http_client()


@contextlib.asynccontextmanager
async def shared_http_client(request):
    """Drop-in replacement for ``async with httpx.AsyncClient() as client``
    that reuses the shared client instead of opening a new one and never
    closes it (it is closed once, on app shutdown)."""
    yield get_http_client(request)


def get_http_timeout(request) -> int:
    """Per-request timeout (seconds) for EHRBase calls, from app state/config."""
    state = getattr(getattr(request, "app", None), "state", None)
    value = getattr(state, "http_timeout_seconds", None)
    if isinstance(value, int) and value > 0:
        return value
    return DEFAULT_HTTP_TIMEOUT_SECONDS


def header_after(response, header: str, marker: str) -> str:
    """Extract the part of ``header`` that follows ``marker``.

    Raises a clean 500 instead of crashing with KeyError/IndexError when a
    non-standard upstream reply is missing the header or its shape differs.
    """
    value = response.headers.get(header)
    if value is None or marker not in value:
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected response from server: missing or malformed {header} header",
        )
    return value.split(marker)[1]


def header_value(response, header: str) -> str:
    """Read a mandatory response header, with a clean 500 when absent."""
    value = response.headers.get(header)
    if value is None:
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected response from server: missing {header} header",
        )
    return value


def etag_id(response) -> str:
    """Read the ETag header as a bare id.

    An ETag may carry the weak-validator prefix (RFC 9110 section 8.8.3.2),
    and FerroEHR does: ``W/"01a23242-..."``. Stripping only the quotes would
    leave ``W/01a23242-...`` behind as the id, so the ``W/`` prefix is
    dropped as well; strong tags are returned unchanged.
    """
    value = header_value(response, "ETag").strip()
    if value[:2].upper() == "W/":
        value = value[2:]
    return value.strip('"')


def parse_json_response(response):
    """Parse a 2xx body as JSON, with a clean 500 instead of a crash when
    the upstream returns an empty or non-JSON body."""
    try:
        return json.loads(response.text)
    except ValueError:
        raise HTTPException(
            status_code=500,
            detail="Unexpected response from server: invalid JSON body",
        )


# Helper function to make GET requests
async def fetch_get_data(
    client: httpx.AsyncClient,
    url: str,
    headers: dict,
    params: dict = None,
    timeout: int = None,
):
    try:
        response = await client.get(
            url, headers=headers, params=params, timeout=timeout
        )
        response.raise_for_status()  # Raise an exception for 4xx/5xx responses
        return response
    except httpx.HTTPStatusError as e:
        if 400 <= e.response.status_code < 500:
            try:
                error_details = e.response.json()
            except ValueError:
                error_details = e.response.text or "No content in response"
            raise HTTPException(
                status_code=e.response.status_code,
                detail=f"HTTP Error: {error_details}",
            )
        raise HTTPException(status_code=500, detail=f"Error fetching data: {e}")


# Helper function to make POST requests
async def fetch_post_data(
    client: httpx.AsyncClient,
    url: str,
    headers: dict,
    data: str = None,
    params: dict = None,
    timeout: int = None,
):
    try:
        # Include data in the body and params in the query string if provided
        response = await client.post(
            url, headers=headers, data=data, params=params, timeout=timeout
        )
        response.raise_for_status()  # Raise an exception for 4xx/5xx responses
        return response
    except httpx.HTTPStatusError as e:
        if 400 <= e.response.status_code < 500:
            try:
                error_details = e.response.json()
            except ValueError:
                error_details = e.response.text or "No content in response"
            raise HTTPException(
                status_code=e.response.status_code,
                detail=f"HTTP Error: {error_details}",
            )
        else:
            raise HTTPException(status_code=500, detail=f"Error posting data: {e}")


async def fetch_put_data(
    client: httpx.AsyncClient,
    url: str,
    headers: dict,
    data: str = None,
    params: dict = None,
    timeout: int = None,
):
    try:
        # Include data in the body and params in the query string if provided
        response = await client.put(
            url, headers=headers, data=data, params=params, timeout=timeout
        )
        response.raise_for_status()  # Raise an exception for 4xx/5xx responses
        return response
    except httpx.HTTPStatusError as e:
        if 400 <= e.response.status_code < 500:
            try:
                error_details = e.response.json()
            except ValueError:
                error_details = e.response.text or "No content in response"
            raise HTTPException(
                status_code=e.response.status_code,
                detail=f"HTTP Error: {error_details}",
            )
        else:
            raise HTTPException(status_code=500, detail=f"Error putting data: {e}")


async def fetch_delete_data(
    client: httpx.AsyncClient,
    url: str,
    headers: dict,
    params: dict = None,
    timeout: int = None,
):
    try:
        # Use the params in the query string if provided
        response = await client.delete(
            url, headers=headers, params=params, timeout=timeout
        )
        response.raise_for_status()  # Raise an exception for 4xx/5xx responses
        return response
    except httpx.HTTPStatusError as e:
        if 400 <= e.response.status_code < 500:
            try:
                error_details = e.response.json()
            except ValueError:
                error_details = e.response.text or "No content in response"
            raise HTTPException(
                status_code=e.response.status_code,
                detail=f"HTTP Error: {error_details}",
            )
        else:
            raise HTTPException(status_code=500, detail=f"Error deleting data: {e}")
