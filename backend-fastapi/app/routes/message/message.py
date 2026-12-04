from fastapi import APIRouter, HTTPException, Request, Depends, Query
from fastapi.responses import JSONResponse
import redis
from app.dependencies.redis_dependency import get_redis_client
from app.dependencies.session_dependency import require_session as get_session_dep
from app.utils import get_logger, insertlogline, get_exception_status_code, is_ferroehr
from app.backend_ferroehr.message.message import (
    post_export_message_ferroehr,
    get_ehr_export_ferroehr,
    post_import_message_ferroehr,
    post_import_message_ehr_ferroehr,
)

router = APIRouter()


def _require_ferroehr(session: dict):
    """EHR export/import as MESSAGEs is FerroEHR-only, EHRbase has none."""
    if not is_ferroehr(session):
        raise HTTPException(
            status_code=400,
            detail="The messaging domain is only supported on FerroEHR",
        )


@router.post("/export")
async def post_export_message(
    request: Request,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_export_message")
    _require_ferroehr(session)
    message = (data or {}).get("message", "")
    if not message:
        raise HTTPException(status_code=400, detail="message body is required")

    try:
        url_base_ext = session["url_base_ext"]
        response = await post_export_message_ferroehr(
            request, auth, url_base_ext, message
        )
        insertlogline(
            redis_client,
            "Export message: export message processed successfully",
        )
        return {"message": response["message"]}
    except Exception as e:
        logger.error(f"An exception occurred during post_export_message: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                "Export message: export message could not be processed",
            )
            return JSONResponse(
                content={"message": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during post_export_message: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during post_export_message"
            )


@router.get("/export/{ehrid}")
async def get_ehr_export(
    request: Request,
    ehrid: str,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_ehr_export")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await get_ehr_export_ferroehr(request, auth, url_base_ext, ehrid)
        insertlogline(
            redis_client,
            f"Get EHR export: export of EHR {ehrid} retrieved successfully",
        )
        return {"message": response["message"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_ehr_export: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Get EHR export: export of EHR {ehrid} could not be retrieved",
            )
            return JSONResponse(
                content={"message": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during get_ehr_export: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_ehr_export"
            )


@router.post("/import")
async def post_import_message(
    request: Request,
    data: dict = None,
    ehr_id: str = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_import_message")
    _require_ferroehr(session)
    message = (data or {}).get("message", "")
    if not message:
        raise HTTPException(status_code=400, detail="message body is required")

    try:
        url_base_ext = session["url_base_ext"]
        response = await post_import_message_ferroehr(
            request, auth, url_base_ext, message, ehr_id or ""
        )
        insertlogline(
            redis_client,
            "Import message: import message processed successfully",
        )
        return {"message": response["message"]}
    except Exception as e:
        logger.error(f"An exception occurred during post_import_message: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                "Import message: import message could not be processed",
            )
            return JSONResponse(
                content={"message": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during post_import_message: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during post_import_message"
            )


@router.post("/import/{ehrid}")
async def post_import_message_ehr(
    request: Request,
    ehrid: str,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_import_message_ehr")
    _require_ferroehr(session)
    message = (data or {}).get("message", "")
    if not message:
        raise HTTPException(status_code=400, detail="message body is required")

    try:
        url_base_ext = session["url_base_ext"]
        response = await post_import_message_ehr_ferroehr(
            request, auth, url_base_ext, ehrid, message
        )
        insertlogline(
            redis_client,
            f"Import message into EHR: message imported into EHR {ehrid}",
        )
        return {"message": response["message"]}
    except Exception as e:
        logger.error(f"An exception occurred during post_import_message_ehr: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Import message into EHR: message could not be imported into EHR {ehrid}",
            )
            return JSONResponse(
                content={"message": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during post_import_message_ehr: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during post_import_message_ehr"
            )
