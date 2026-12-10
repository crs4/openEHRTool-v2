"""Forms on FerroEHR: the field tree comes from FerroEHR's WebTemplate.

The form document, its flat keys and the files under ``forms/`` are
platform-neutral and live in ``app.formdoc``: one file serves the same
template on FerroEHR and on EHRbase. What is FerroEHR-specific is only where
the WebTemplate is read from.
"""

from __future__ import annotations

from fastapi import Request

from app.utils import get_logger
from app.backend_ferroehr.template.template import get_template_ferroehr
from app.formdoc import form_document


async def generate_form_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    url_base_ecis: str,
    template_id: str,
    ehrbase_version: str,
) -> dict:
    """Build the field tree of a form from the template's WebTemplate.

    Only ADL 1.4 templates have a WebTemplate: FerroEHR answers
    ``Accept: application/openehr.wt+json`` on the adl2 route with a 406, so
    an ADL 2 template has no labels, types or candidate lists to build a
    form from.
    """
    logger = get_logger(request)
    logger.debug("inside generate_form_ferroehr")
    response = await get_template_ferroehr(
        request, auth, url_base, url_base_ecis, template_id, "webtemplate", ehrbase_version
    )
    return {"status": "success", "form": form_document(template_id, response.get("template"))}
