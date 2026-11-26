from fastapi import APIRouter, HTTPException, Request, Depends, Query
from uuid import UUID
from app.utils import get_logger
from app.utils import insertlogline
from app.utils import get_exception_status_code
from fastapi.responses import JSONResponse
from app.backend_ehrbase.template.template import (
    get_templates_ehrbase,
    get_template_ehrbase,
    post_template_ehrbase,
)
import redis
from app.dependencies.redis_dependency import get_redis_client
from app.dependencies.session_dependency import require_session as get_session_dep
from typing import Optional
import json
from app.models.template.template import (
    get_template_enum_value,
    TemplatePost,
)
from datetime import datetime
from lxml import etree

router = APIRouter()


@router.get("/templates")
async def get_templates(
    request: Request,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_templates")
    try:
        url_base = session["url_base"]
        response = await get_templates_ehrbase(request, auth, url_base)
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


@router.get("/")
async def get_template(
    request: Request,
    templateid: str = Query(...),
    format: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_template")
    try:
        format = get_template_enum_value(format)
        logger.debug(f"format: {format}")
        url_base = session["url_base"]
        url_base_ecis = session["url_base_ecis"]
        ehrbase_version = session["ehrbase_version"]
        response = await get_template_ehrbase(
            request, auth, url_base, url_base_ecis, templateid, format, ehrbase_version
        )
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
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_template")
    template = data.template
    logger.debug(f"template: {template}")
    try:
        xml_bytes = template.encode("utf-8")
        root = etree.fromstring(xml_bytes)
        namespaces = {"ns": "http://schemas.openehr.org/v1"}
        templateid = root.xpath(
            "//ns:template_id/ns:value/text()", namespaces=namespaces
        )[0]
        template = etree.tostring(root)
    except Exception as e:
        logger.error(f"unable to read templateid: {e}")
        raise HTTPException(
            status_code=400, detail="Unable to read template id from template"
        )

    try:
        url_base = session["url_base"]
        response = await post_template_ehrbase(request, auth, url_base, template)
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
