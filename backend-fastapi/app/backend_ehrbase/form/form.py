"""Forms on EHRbase: the field tree comes from EHRbase's WebTemplate.

The form document, its flat keys and the files under ``forms/`` are
platform-neutral and live in ``app.formdoc``: one file serves the same
template on EHRbase and on FerroEHR. What is EHRbase-specific is only where
the WebTemplate is read from.
"""

from __future__ import annotations

from fastapi import Request

from app.utils import get_logger
from app.backend_ehrbase.template.template import get_template_ehrbase
from app.formdoc import form_document


async def generate_form_ehrbase(
    request: Request,
    auth: str,
    url_base: str,
    url_base_ecis: str,
    template_id: str,
    ehrbase_version: str,
) -> dict:
    """Build the field tree of a form from the template's WebTemplate.

    EHRbase serves the WebTemplate of an ADL 1.4 template on the adl1.4
    route with ``Accept: application/openehr.wt+json`` from 2.5.0 on; older
    versions answer the same on the ECIS endpoint, which is what
    ``get_template_ehrbase`` picks from the version. An ADL 2 template has
    no WebTemplate at all: the adl2 route is a stub answering 501, so there
    are no labels, types or candidate lists to build a form from.
    """
    logger = get_logger(request)
    logger.debug("inside generate_form_ehrbase")
    response = await get_template_ehrbase(
        request, auth, url_base, url_base_ecis, template_id, "webtemplate", ehrbase_version
    )
    return {"status": "success", "form": form_document(template_id, response.get("template"))}
