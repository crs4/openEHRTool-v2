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


def http_error_detail(response) -> str:
    """Readable message for a 4xx answer from the EHR server.

    FerroEHR reports a rejected artefact as a problem document: ``detail``
    only says how many paths failed, while the ``errors`` array names each
    path and its violation (it is only filled in when the request asked for
    ``Prefer: return=representation``). Joining both is what tells the user
    *what* to fix in the file they uploaded.
    """
    try:
        body = response.json()
    except ValueError:
        return response.text or "No content in response"
    if isinstance(body, dict):
        parts = []
        for key in ("detail", "title"):
            value = body.get(key)
            if isinstance(value, str) and value:
                parts.append(value)
                break
        errors = body.get("errors")
        if isinstance(errors, list):
            for error in errors:
                if isinstance(error, dict):
                    path = str(error.get("path", "")).strip()
                    reason = str(error.get("detail", "")).strip()
                    parts.append(f"{path}: {reason}" if path else reason)
                elif error:
                    parts.append(str(error))
        if parts:
            return "; ".join(part for part in parts if part)
    return str(body)


def unreachable_server_detail(url: str, exc: httpx.RequestError) -> str:
    """Readable reason for a request that never reached the EHR server.

    A DNS failure (``[Errno -2] Name or service not known``) almost always
    means the host typed in the login form is misspelled (``locahost``), and
    a refused connection means the server is not running. Both are worth
    showing to the user instead of a generic "Server error".

    It is reported as a 4xx because the route error ladders propagate
    ``400 <= status < 500`` as-is, and the address that failed always comes
    from the login form.
    """
    try:
        host = httpx.URL(url).host or url
    except ValueError:
        host = url
    if isinstance(exc, httpx.TimeoutException):
        reason = "the request timed out"
    elif isinstance(exc, httpx.ConnectError):
        text = str(exc).lower()
        if "name or service not known" in text or "nodename" in text or "gaierror" in text:
            reason = f"the host '{host}' cannot be resolved (check the URL for a typo)"
        else:
            reason = f"the connection to '{host}' was refused"
    else:
        reason = str(exc) or type(exc).__name__
    return f"Cannot reach the EHR server at '{host}': {reason}"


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
            raise HTTPException(
                status_code=e.response.status_code,
                detail=f"HTTP Error: {http_error_detail(e.response)}",
            )
        raise HTTPException(status_code=500, detail=f"Error fetching data: {e}")
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=400, detail=unreachable_server_detail(url, e)
        ) from e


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
            raise HTTPException(
                status_code=e.response.status_code,
                detail=f"HTTP Error: {http_error_detail(e.response)}",
            )
        else:
            raise HTTPException(status_code=500, detail=f"Error posting data: {e}")
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=400, detail=unreachable_server_detail(url, e)
        ) from e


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
            raise HTTPException(
                status_code=e.response.status_code,
                detail=f"HTTP Error: {http_error_detail(e.response)}",
            )
        else:
            raise HTTPException(status_code=500, detail=f"Error putting data: {e}")
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=400, detail=unreachable_server_detail(url, e)
        ) from e


async def fetch_delete_data(
    client: httpx.AsyncClient,
    url: str,
    headers: dict,
    params: dict = None,
    data: str = None,
    timeout: int = None,
):
    try:
        # Use the params in the query string if provided; the EHRbase Item
        # Tag DELETE carries its payload (a list of tag ids) in the body,
        # and httpx.delete() has no data argument, so a body goes through
        # the generic request() call
        if data is None:
            response = await client.delete(
                url, headers=headers, params=params, timeout=timeout
            )
        else:
            response = await client.request(
                "DELETE", url, headers=headers, params=params, data=data, timeout=timeout
            )
        response.raise_for_status()  # Raise an exception for 4xx/5xx responses
        return response
    except httpx.HTTPStatusError as e:
        if 400 <= e.response.status_code < 500:
            raise HTTPException(
                status_code=e.response.status_code,
                detail=f"HTTP Error: {http_error_detail(e.response)}",
            )
        else:
            raise HTTPException(status_code=500, detail=f"Error deleting data: {e}")
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=400, detail=unreachable_server_detail(url, e)
        ) from e
