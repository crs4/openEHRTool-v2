from fastapi import APIRouter, HTTPException, Request, Depends, Query
from fastapi.responses import JSONResponse
import redis
from app.dependencies.redis_dependency import get_redis_client
from app.dependencies.session_dependency import require_session as get_session_dep
from app.utils import get_logger, insertlogline, get_exception_status_code, is_ferroehr
from app.backend_ferroehr.terminology.terminology import (
    get_terminologies_ferroehr,
    get_terminology_ferroehr,
    get_term_ferroehr,
    get_subsumes_ferroehr,
    get_value_set_ferroehr,
    validate_value_set_ferroehr,
)

router = APIRouter()


def _require_ferroehr(session: dict):
    """Terminology lookup is a FerroEHR extension surface, EHRbase has none."""
    if not is_ferroehr(session):
        raise HTTPException(
            status_code=400,
            detail="The terminology domain is only supported on FerroEHR",
        )


# registered before /{terminologyid}: FastAPI matches in order
@router.get("/list")
async def get_terminologies(
    request: Request,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_terminologies")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await get_terminologies_ferroehr(request, auth, url_base_ext)
        insertlogline(
            redis_client,
            "List terminologies: terminology list retrieved successfully",
        )
        return {"terminologies": response["terminologies"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_terminologies: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                "List terminologies: terminology list could not be retrieved",
            )
            return JSONResponse(
                content={"terminologies": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during get_terminologies: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_terminologies"
            )


@router.get("/{terminologyid}/subsumes")
async def get_subsumes(
    request: Request,
    terminologyid: str,
    ref_code: str = Query(...),
    candidate: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_subsumes")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await get_subsumes_ferroehr(
            request, auth, url_base_ext, terminologyid, ref_code, candidate
        )
        insertlogline(
            redis_client,
            f"Subsumption test: {ref_code} / {candidate} tested in terminology {terminologyid}",
        )
        return {"subsumes": response["subsumes"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_subsumes: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Subsumption test: subsumption test failed in terminology {terminologyid}",
            )
            return JSONResponse(
                content={"subsumes": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during get_subsumes: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_subsumes"
            )


@router.get("/{terminologyid}/term/{code}")
async def get_term(
    request: Request,
    terminologyid: str,
    code: str,
    at_date: str = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_term")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await get_term_ferroehr(
            request, auth, url_base_ext, terminologyid, code, at_date or ""
        )
        insertlogline(
            redis_client,
            f"Retrieve term: term {code} retrieved from terminology {terminologyid}",
        )
        return {"term": response["term"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_term: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Retrieve term: term {code} could not be retrieved from terminology {terminologyid}",
            )
            return JSONResponse(
                content={"term": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during get_term: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_term"
            )


@router.get("/{terminologyid}/value_set/{valuesetid}/validate")
async def validate_value_set(
    request: Request,
    terminologyid: str,
    valuesetid: str,
    candidate_code: str = Query(...),
    at_date: str = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside validate_value_set")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await validate_value_set_ferroehr(
            request,
            auth,
            url_base_ext,
            terminologyid,
            valuesetid,
            candidate_code,
            at_date or "",
        )
        insertlogline(
            redis_client,
            f"Validate value set: code {candidate_code} validated against value set {valuesetid} of terminology {terminologyid}",
        )
        return {"validate": response["validate"]}
    except Exception as e:
        logger.error(f"An exception occurred during validate_value_set: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Validate value set: value set {valuesetid} of terminology {terminologyid} could not be validated",
            )
            return JSONResponse(
                content={"validate": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during validate_value_set: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during validate_value_set"
            )


@router.get("/{terminologyid}/value_set/{valuesetid}")
async def get_value_set(
    request: Request,
    terminologyid: str,
    valuesetid: str,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_value_set")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await get_value_set_ferroehr(
            request, auth, url_base_ext, terminologyid, valuesetid
        )
        insertlogline(
            redis_client,
            f"Retrieve value set: value set {valuesetid} retrieved from terminology {terminologyid}",
        )
        return {"value_set": response["value_set"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_value_set: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Retrieve value set: value set {valuesetid} could not be retrieved from terminology {terminologyid}",
            )
            return JSONResponse(
                content={"value_set": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during get_value_set: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_value_set"
            )


@router.get("/{terminologyid}")
async def get_terminology(
    request: Request,
    terminologyid: str,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_terminology")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await get_terminology_ferroehr(
            request, auth, url_base_ext, terminologyid
        )
        insertlogline(
            redis_client,
            f"Retrieve terminology: terminology {terminologyid} retrieved successfully",
        )
        return {"terminology": response["terminology"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_terminology: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Retrieve terminology: terminology {terminologyid} could not be retrieved",
            )
            return JSONResponse(
                content={"terminology": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during get_terminology: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_terminology"
            )
