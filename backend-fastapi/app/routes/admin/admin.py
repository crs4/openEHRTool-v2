from fastapi import APIRouter, HTTPException, Request, Depends, Query
from uuid import UUID
from app.utils import get_logger
from app.utils import insertlogline
from app.utils import get_exception_status_code
from app.utils import is_ferroehr
from fastapi.responses import JSONResponse
from app.backend_ehrbase.admin.template import (
    put_template_admin_ehrbase,
    delete_template_admin_ehrbase,
    delete_templates_admin_ehrbase,
)
from app.backend_ehrbase.admin.ehr import (
    delete_ehr_admin_ehrbase,
    delete_directory_admin_ehrbase,
    update_ehr_admin_ehrbase,
)
from app.backend_ehrbase.admin.status import (
    get_status_admin_ehrbase,
)
from app.backend_ehrbase.admin.query import (
    delete_query_admin_ehrbase,
)
from app.backend_ehrbase.admin.composition import (
    delete_composition_admin_ehrbase,
)
from app.backend_ehrbase.admin.contribution import (
    put_contribution_admin_ehrbase,
)
from app.backend_ferroehr.admin.template import (
    put_template_admin_ferroehr,
    delete_template_admin_ferroehr,
    delete_templates_admin_ferroehr,
)
from app.backend_ferroehr.admin.ehr import (
    delete_ehr_admin_ferroehr,
    delete_directory_admin_ferroehr,
    update_ehr_admin_ferroehr,
)
from app.backend_ferroehr.admin.status import (
    get_status_admin_ferroehr,
)
from app.backend_ferroehr.admin.query import (
    delete_query_admin_ferroehr,
)
from app.backend_ferroehr.admin.composition import (
    delete_composition_admin_ferroehr,
)
from app.backend_ferroehr.admin.contribution import (
    put_contribution_admin_ferroehr,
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
from app.models.contribution.contribution import (
    get_contribution_enum_value,
    ContributionPost,
)
from datetime import datetime
from lxml import etree
from app.models.query.query import AQLVersion, check_query_name
from app.backend_redis.myredis import remove_item_from_redis_list
from app.models.ehr.ehr import (
    VersionedObjectId,
)

router = APIRouter()


@router.get("/status")
async def get_admin_status(
    request: Request,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_admin_status")

    try:
        if is_ferroehr(session):
            # FerroEHR probes the extensions admin config endpoint
            response = await get_status_admin_ferroehr(
                request, auth, session["url_base_management"]
            )
        else:
            url_base_admin = session["url_base_admin"]
            response = await get_status_admin_ehrbase(request, auth, url_base_admin)
        insertlogline(
            redis_client,
            f"Get admin status: user has admin permissions",
        )
        return JSONResponse(content={"status": response["message"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during get_admin_status: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Get admin status: user does not have admin permissions",
            )
            return JSONResponse(
                content={"status": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during get_admin_status: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_admin_status"
            )


@router.put("/template")
async def put_admin_template(
    request: Request,
    data: TemplatePost,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside put_admin_template")
    template = data.template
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
        if is_ferroehr(session):
            response = await put_template_admin_ferroehr(
                request,
                auth,
                session["url_base"],
                session["url_base_management"],
                templateid,
                template,
            )
        else:
            url_base_admin = session["url_base_admin"]
            response = await put_template_admin_ehrbase(
                request, auth, url_base_admin, templateid, template
            )
        insertlogline(
            redis_client,
            f"Put admin template: template {templateid} updated successfully",
        )
        templatetext = {"template_id": templateid, "status": response["status"]}
        if response.get("note"):
            # FerroEHR replaces a template by delete + upload: worth showing
            templatetext["note"] = response["note"]
        return JSONResponse(content={"template": templatetext}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during put_admin_template: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Put admin template: template {templateid} could not be updated successfully",
            )
            return JSONResponse(
                content={"template": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during put_template: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during put_template"
            )


@router.delete("/template")
async def delete_admin_template(
    request: Request,
    template_name: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside delete_admin_template")

    try:
        if is_ferroehr(session):
            response = await delete_template_admin_ferroehr(
                request, auth, session["url_base_management"], template_name
            )
        else:
            url_base_admin = session["url_base_admin"]
            response = await delete_template_admin_ehrbase(
                request, auth, url_base_admin, template_name
            )
        insertlogline(
            redis_client,
            f"Delete admin template: template {template_name} deleted successfully",
        )
        return JSONResponse(content={"template": response["template"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during delete_template: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Delete admin template: template {template_name} could not be deleted successfully",
            )
            return JSONResponse(
                content={"template": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during delete_admin_template: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during delete_admin_template"
            )


@router.delete("/templates")
async def delete_admin_templates(
    request: Request,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside delete_admin_templates")

    try:
        if is_ferroehr(session):
            response = await delete_templates_admin_ferroehr(
                request, auth, session["url_base_management"]
            )
        else:
            url_base_admin = session["url_base_admin"]
            response = await delete_templates_admin_ehrbase(request, auth, url_base_admin)
        insertlogline(
            redis_client,
            f"Delete admin templates: templates deleted successfully",
        )
        return JSONResponse(
            content={"templates": response["templates"]},
            status_code=200,
        )
    except Exception as e:
        logger.error(f"An exception occurred during delete_admin_templates: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Delete admin templates: templates could not be deleted successfully",
            )
            return JSONResponse(
                content={"template": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during delete_admin_templates: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during delete_admin_templates"
            )


@router.put("/ehr/{ehrid}")
async def put_admin_ehr(
    request: Request,
    ehrid: UUID,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside put_admin_ehr")

    try:
        ehrid = str(ehrid)
        url_base_admin = session["url_base_admin"]
        if is_ferroehr(session):
            response = await update_ehr_admin_ferroehr(request, auth, url_base_admin, ehrid)
        else:
            response = await update_ehr_admin_ehrbase(request, auth, url_base_admin, ehrid)
        insertlogline(
            redis_client,
            f"Update admin ehr: ehr with {ehrid} updated successfully",
        )
        return JSONResponse(content={"ehr": response["ehr"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during put_admin_ehr: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Update admin ehr: ehr with {ehrid} could not be updated",
            )
            return JSONResponse(content={"ehr": e.__dict__}, status_code=get_exception_status_code(e))
        else:
            print(f"An exception occurred during put_admin_ehr: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during put_admin_ehr"
            )


@router.delete("/ehr/{ehrid}")
async def delete_admin_ehr(
    request: Request,
    ehrid: UUID,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside delete_admin_ehr")

    try:
        ehrid = str(ehrid)
        url_base_admin = session["url_base_admin"]
        if is_ferroehr(session):
            response = await delete_ehr_admin_ferroehr(request, auth, url_base_admin, ehrid)
        else:
            response = await delete_ehr_admin_ehrbase(request, auth, url_base_admin, ehrid)
        insertlogline(
            redis_client,
            f"Delete admin ehr: ehr with {ehrid} deleted successfully",
        )
        if redis_client:
            removed = remove_item_from_redis_list(redis_client, "key_ehrs", ehrid)
            if removed:
                logger.debug(f"Removed ehr {ehrid} from Redis")
        return JSONResponse(content={"ehr": response["ehr"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during delete_ehr: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Delete admin ehr: ehr with {ehrid} could not be deleted successfully",
            )
            return JSONResponse(content={"ehr": e.__dict__}, status_code=get_exception_status_code(e))
        else:
            print(f"An exception occurred during delete_admin_ehr: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during delete_admin_ehr"
            )


@router.delete("/query")
async def delete_admin_query(
    request: Request,
    queryname: str = Query(...),
    version: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside delete_admin_query")
    try:
        if version != None:
            AQLVersion(root=version)
    except Exception as e:
        logger.error(f"An exception occurred during checkversion: {e}")
        raise HTTPException(
            status_code=400, detail="Invalid version format. Must be like 1.0.0 "
        )
    try:
        check_query_name(queryname, is_ferroehr(session))
    except HTTPException as e:
        logger.error(f"An exception occurred during checkqueryname: {e.detail}")
        raise
    try:
        if is_ferroehr(session):
            response = await delete_query_admin_ferroehr(
                request, auth, session["url_base_management"], queryname, version
            )
        else:
            url_base_admin = session["url_base_admin"]
            response = await delete_query_admin_ehrbase(
                request, auth, url_base_admin, queryname, version
            )
        insertlogline(
            redis_client,
            f"Delete admin query: query={queryname} version={version} deleted successfully",
        )
        if redis_client:
            removed = remove_item_from_redis_list(
                redis_client, "key_queries", queryname, version
            )
            if removed:
                logger.debug(f"Removed query {queryname} version {version} from Redis")
        return JSONResponse(content={"query": response["query"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during delete_query: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Delete admin query: query={queryname} version={version} could not be deleted successfully",
            )
            return JSONResponse(
                content={"query": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during delete_admin_template: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during delete_admin_query"
            )


@router.delete("/ehr/{ehrid}/directory/{directoryid}")
async def delete_directory_admin(
    request: Request,
    ehrid: UUID,
    directoryid: UUID,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside delete_directory admin")
    try:
        logger.debug(f"data={directoryid}")
        logger.debug(f"ehrid={ehrid}")
        ehrid = str(ehrid)
        directoryid = str(directoryid)
        url_base_admin = session["url_base_admin"]
        if is_ferroehr(session):
            response = await delete_directory_admin_ferroehr(
                request, auth, url_base_admin, ehrid, directoryid
            )
        else:
            response = await delete_directory_admin_ehrbase(
                request, auth, url_base_admin, ehrid, directoryid
            )
        insertlogline(
            redis_client,
            "Delete EHR directory admin: Directory folder for ehrid="
            + ehrid
            + " directoryId="
            + directoryid
            + " deleted successfully",
        )

        return JSONResponse(content={"folder": response["ehr"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during delete_directory_admin: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Delete EHR directory: Directory folder for ehr {ehrid} directoryId {directoryid} could not be deleted",
            )
            return JSONResponse(
                content={"folder": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during delete_directory_admin: {e}")
            raise HTTPException(
                status_code=500,
                detail="Server error during delete_directory_admin",
            )


@router.delete("/ehr/{ehrid}/composition/{compositionid}")
async def delete_admin_composition(
    request: Request,
    ehrid: UUID,
    compositionid: UUID,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside delete_admin_composition")

    try:
        ehrid = str(ehrid)
        compositionid = str(compositionid)
        if is_ferroehr(session):
            # FerroEHR has no admin composition delete: the logical delete
            # goes through the regular composition endpoint (url_base)
            response = await delete_composition_admin_ferroehr(
                request, auth, session["url_base"], ehrid, compositionid
            )
        else:
            url_base_admin = session["url_base_admin"]
            response = await delete_composition_admin_ehrbase(
                request, auth, url_base_admin, ehrid, compositionid
            )
        insertlogline(
            redis_client,
            f"Delete admin composition: composition {compositionid} from ehr {ehrid} deleted successfully",
        )
        if redis_client:
            removed = remove_item_from_redis_list(
                redis_client, "key_compositions", ehrid, compositionid
            )
            if removed:
                logger.debug(
                    f"Removed composition {compositionid} from ehr {ehrid} from Redis"
                )
        return JSONResponse(
            content={"composition": response["composition"]}, status_code=200
        )
    except Exception as e:
        logger.error(f"An exception occurred during delete_composition: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Delete admin composition: composition {compositionid} from ehr {ehrid} could not be deleted successfully",
            )
            return JSONResponse(
                content={"composition": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during delete_admin_composition: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during delete_admin_composition"
            )


@router.put("/contribution/{contributionid}")
async def put_admin_contribution(
    request: Request,
    contributionid: str,
    data: ContributionPost,
    ehrid: UUID = Query(...),
    format: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside put_admin_contribution")
    contribution = data.contribution
    format = get_contribution_enum_value(format)
    if format == "xml":
        try:
            xml_bytes = contribution.encode("utf-8")
            root = etree.fromstring(xml_bytes)
            contribution = etree.tostring(root)
        except Exception as e:
            logger.error(f"unable to read contribution: {e}")
            raise HTTPException(status_code=400, detail="Unable to read contribution")
    else:
        try:
            contributionjson = json.loads(contribution)
            contribution = json.dumps(contributionjson)
        except Exception as e:
            logger.error(f"unable to read contribution: {e}")
            raise HTTPException(status_code=400, detail="Unable to read contribution")

    try:
        contributionid = contributionid.replace("%3A", ":")
        if ":" in contributionid:
            VersionedObjectId(contributionid).replace("%3A", ":")
        else:
            UUID(contributionid)
    except Exception as e:
        logger.error(f"unable to read contributionid: {e}")
        raise HTTPException(
            status_code=400, detail="Unable to read contribution id from contribution"
        )

    try:
        if is_ferroehr(session):
            response = await put_contribution_admin_ferroehr(
                request, auth, session["url_base_admin"], contributionid, ehrid, contribution, format
            )
        else:
            url_base_admin = session["url_base_admin"]
            response = await put_contribution_admin_ehrbase(
                request, auth, url_base_admin, contributionid, ehrid, contribution, format
            )
        insertlogline(
            redis_client,
            f"Put admin contribution: contribution {contributionid} updated successfully",
        )
        contributiontext = {
            "contribution_id": contributionid,
            "status": response["status"],
        }
        return JSONResponse(content={"contribution": contributiontext}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during put_admin_contribution: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Put admin contribution: contribution {contributionid} could not be updated successfully",
            )
            return JSONResponse(
                content={"contribution": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during put_contribution: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during put_contribution"
            )
