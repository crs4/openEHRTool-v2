"""FerroEHR backend routines.

The HTTP plumbing (shared client, fetch helpers, response parsing) is the
same for every openEHR platform, so it is imported from
``app.backend_ehrbase`` instead of being duplicated here. What lives in this
package is the FerroEHR-specific mapping of routes, headers and status codes
(see the FerroEHR docs: base ``rest/openehr/v1``, extensions
``rest/extensions/v1``, format selection through content negotiation only —
no ``?format=`` query parameter).
"""

from urllib.parse import quote, urlencode

from app.backend_ehrbase import (  # noqa: F401
    DEFAULT_HTTP_TIMEOUT_SECONDS,
    get_http_timeout,
    parse_json_response,
    header_after,
    header_value,
    etag_id,
    shared_http_client,
    fetch_post_data as _fetch_post_data,
    fetch_put_data as _fetch_put_data,
    fetch_delete_data as _fetch_delete_data,
    fetch_get_data as _fetch_get_data,
)


def _url_with_params(url: str, params: dict) -> tuple:
    """Move ``params`` into ``url``, percent-encoding them (RFC 3986).

    httpx encodes a space in ``params`` as ``+``. That is form-encoding, not
    what RFC 3986 says about a query string, and FerroEHR reads the query
    string literally: an AQL statement sent as ``SELECT+e+FROM+EHR`` is
    refused as ``invalid AQL: unexpected token "+"``. Percent-encoding the
    values here (``%20`` for a space) is what the server expects, so the
    helpers below build the query string themselves and hand httpx none.
    """
    if not params:
        return url, None
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}{urlencode(params, quote_via=quote)}", None


async def fetch_get_data(client, url, headers, params=None, timeout=None):
    url, params = _url_with_params(url, params)
    return await _fetch_get_data(
        client=client, url=url, headers=headers, params=params, timeout=timeout
    )


async def fetch_post_data(client, url, headers, data=None, params=None, timeout=None):
    url, params = _url_with_params(url, params)
    return await _fetch_post_data(
        client=client,
        url=url,
        headers=headers,
        data=data,
        params=params,
        timeout=timeout,
    )


async def fetch_put_data(client, url, headers, data=None, params=None, timeout=None):
    url, params = _url_with_params(url, params)
    return await _fetch_put_data(
        client=client,
        url=url,
        headers=headers,
        data=data,
        params=params,
        timeout=timeout,
    )


async def fetch_delete_data(client, url, headers, params=None, timeout=None):
    url, params = _url_with_params(url, params)
    return await _fetch_delete_data(
        client=client, url=url, headers=headers, params=params, timeout=timeout
    )
