"""FerroEHR backend routines.

The HTTP plumbing (shared client, fetch helpers, response parsing) is the
same for every openEHR platform, so it is imported from
``app.backend_ehrbase`` instead of being duplicated here. What lives in this
package is the FerroEHR-specific mapping of routes, headers and status codes
(see the FerroEHR docs: base ``rest/openehr/v1``, extensions
``rest/extensions/v1``, format selection through content negotiation only —
no ``?format=`` query parameter).
"""

from app.backend_ehrbase import (  # noqa: F401
    DEFAULT_HTTP_TIMEOUT_SECONDS,
    get_http_timeout,
    parse_json_response,
    header_after,
    header_value,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
    fetch_put_data,
    fetch_delete_data,
)
