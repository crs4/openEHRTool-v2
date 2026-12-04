from fastapi import APIRouter, HTTPException, Request, Depends, Query
from uuid import UUID
from app.utils import get_logger
from app.utils import insertlogline
from app.utils import get_exception_status_code
from app.utils import select_backend
from app.utils import is_ferroehr
from fastapi.responses import JSONResponse
from app.backend_ehrbase.template.template import (
    get_templates_ehrbase,
    get_template_ehrbase,
    post_template_ehrbase,
)
from app.backend_ferroehr.template.template import (
    get_templates_ferroehr,
    get_template_ferroehr,
    post_template_ferroehr,
    get_templates_adl2_ferroehr,
    get_template_adl2_ferroehr,
    post_template_adl2_ferroehr,
    convert_template_adl2_ferroehr,
)
from app.backend_ferroehr.sidebar.rsidebar.rsidebar import (
    KEY_ARCHETYPES_ADL2,
    KEY_TEMPLATES_ADL2,
)
from app.backend_redis.myredis import forget_redis_list
import redis
from app.dependencies.redis_dependency import get_redis_client
from app.dependencies.session_dependency import require_session as get_session_dep
from typing import Optional
import json
import re
from app.models.template.template import (
    get_template_enum_value,
    get_adl_enum_value,
    TemplatePost,
)
from datetime import datetime
from lxml import etree

router = APIRouter()


@router.get("/templates")
async def get_templates(
    request: Request,
    adl: str = Query("adl1.4"),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_templates")
    try:
        adl = get_adl_enum_value(adl)
        url_base = session["url_base"]
        if adl == "adl2":
            if not is_ferroehr(session):
                raise HTTPException(
                    status_code=400,
                    detail="ADL2.0 templates are only supported on FerroEHR",
                )
            response = await get_templates_adl2_ferroehr(request, auth, url_base)
        else:
            response = await select_backend(
                session, get_templates_ehrbase, get_templates_ferroehr
            )(request, auth, url_base)
        insertlogline(redis_client, "Get templates: templates retrieved successfully")
        return JSONResponse(content={"template": response["template"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during get_templates: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client, "Get templates: templates could not be retrieved"
            )
            return JSONResponse(
                content={"template": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during get_templates: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_templates"
            )


# ---------------------------------------------------------------------------
# Convert a stored ADL 1.4 template to its ADL 2 (AOM2) JSON form:
# FerroEHR-only, registered before the "/" routes
# ---------------------------------------------------------------------------
@router.get("/adl14/{templateid}/adl2")
async def convert_template_adl2(
    request: Request,
    templateid: str,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside convert_template_adl2")
    if not is_ferroehr(session):
        raise HTTPException(
            status_code=400,
            detail="ADL2.0 template conversion is only supported on FerroEHR",
        )

    try:
        url_base_ext = session["url_base_ext"]
        response = await convert_template_adl2_ferroehr(
            request, auth, url_base_ext, templateid
        )
        insertlogline(
            redis_client,
            f"Convert template ADL1.4 to ADL2: template {templateid} converted successfully",
        )
        return JSONResponse(content={"template": response["template"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during convert_template_adl2: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Convert template ADL1.4 to ADL2: template {templateid} could not be converted",
            )
            return JSONResponse(
                content={"template": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during convert_template_adl2: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during convert_template_adl2"
            )


@router.get("/")
async def get_template(
    request: Request,
    templateid: str = Query(...),
    format: str = Query(...),
    adl: str = Query("adl1.4"),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_template")
    try:
        format = get_template_enum_value(format)
        adl = get_adl_enum_value(adl)
        logger.debug(f"format: {format}")
        url_base = session["url_base"]
        url_base_ecis = session["url_base_ecis"]
        ehrbase_version = session["ehrbase_version"]
        if adl == "adl2":
            if not is_ferroehr(session):
                raise HTTPException(
                    status_code=400,
                    detail="ADL2.0 templates are only supported on FerroEHR",
                )
            response = await get_template_adl2_ferroehr(
                request, auth, url_base, url_base_ecis, templateid, format, ehrbase_version
            )
        else:
            if format in ("adl2source", "adl2optjson"):
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid template enum value for ADL1.4: {format}",
                )
            response = await select_backend(
                session, get_template_ehrbase, get_template_ferroehr
            )(request, auth, url_base, url_base_ecis, templateid, format, ehrbase_version)
        insertlogline(
            redis_client, f"Get template: template {templateid} retrieved successfully"
        )
        return JSONResponse(content={"template": response["template"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during get_template: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Get template: template {templateid} could not be retrieved",
            )
            return JSONResponse(
                content={"template": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during get_template: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_template"
            )


@router.post("/")
async def post_template(
    request: Request,
    data: TemplatePost,
    adl: str = Query("adl1.4"),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_template")
    template = data.template
    logger.debug(f"template: {template}")
    try:
        adl = get_adl_enum_value(adl)
        if adl == "adl2":
            if not is_ferroehr(session):
                raise HTTPException(
                    status_code=400,
                    detail="ADL2.0 templates are only supported on FerroEHR",
                )
            # ADL 2 artefacts are text source, not OPT XML. FerroEHR's adl2
            # upload takes any ADL 2 artefact (a template, an archetype or an
            # operational template), which matters here because the ADL 1.4 ->
            # ADL 2 conversion answers archetype sources, not a template. The
            # id is the artefact's own header: the keyword line, then the
            # identifier on the next line (`template (adl_version=…)\n\t<id>`).
            artefact = re.search(
                r"^(operational_template|template|archetype)\b"
                r"\s*(?:\([^)]*\))?\s*\n?\s*(\S+)",
                template,
                re.MULTILINE,
            )
            if not artefact:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Unable to read artefact id: an ADL 2 source must "
                        "start with a `template`, `archetype` or "
                        "`operational_template` header line"
                    ),
                )
            templateid = artefact.group(2)
        else:
            xml_bytes = template.encode("utf-8")
            root = etree.fromstring(xml_bytes)
            namespaces = {"ns": "http://schemas.openehr.org/v1"}
            templateid = root.xpath(
                "//ns:template_id/ns:value/text()", namespaces=namespaces
            )[0]
            template = etree.tostring(root)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"unable to read templateid: {e}")
        raise HTTPException(
            status_code=400, detail="Unable to read template id from template"
        )

    try:
        url_base = session["url_base"]
        if adl == "adl2":
            response = await post_template_adl2_ferroehr(request, auth, url_base, template)
            # the ADL 2 upload takes any artefact - a template, an archetype or
            # an OPT - so both ADL 2 sidebar lists are dropped
            forget_redis_list(redis_client, KEY_TEMPLATES_ADL2, KEY_ARCHETYPES_ADL2)
        else:
            response = await select_backend(
                session, post_template_ehrbase, post_template_ferroehr
            )(request, auth, url_base, template)
            # the sidebar template list is a copy of what the server holds
            forget_redis_list(redis_client, "key_templates")
        insertlogline(
            redis_client,
            f"Post template: template {templateid} posted successfully",
        )
        templatetext = {"template_id": templateid, "status": response["status"]}
        return JSONResponse(content={"template": templatetext}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during post_template: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Post template: template {templateid} could not be inserted successfully",
            )
            return JSONResponse(
                content={"template": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during post_template: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during post_template"
            )
