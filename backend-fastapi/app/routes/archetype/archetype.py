from fastapi import APIRouter, HTTPException, Request, Depends, Query
from fastapi.responses import JSONResponse
import redis
from app.dependencies.redis_dependency import get_redis_client
from app.dependencies.session_dependency import require_session as get_session_dep
from app.utils import get_logger, insertlogline, get_exception_status_code, is_ferroehr
from app.backend_redis.myredis import forget_redis_list
from app.backend_ferroehr.sidebar.rsidebar.rsidebar import (
    KEY_ARCHETYPES_ADL14,
    KEY_ARCHETYPES_ADL2,
    KEY_TEMPLATES_ADL2,
)
from app.backend_ferroehr.archetype.archetype import (
    get_archetypes_adl14_ferroehr,
    post_archetype_adl14_ferroehr,
    get_archetype_adl14_ferroehr,
    delete_archetype_adl14_ferroehr,
    convert_archetype_adl2_ferroehr,
    get_archetypes_adl2_ferroehr,
    count_archetypes_adl2_ferroehr,
    get_artefacts_adl2_ferroehr,
    count_artefacts_adl2_ferroehr,
    delete_artefact_adl2_ferroehr,
)

router = APIRouter()


def _require_ferroehr(session: dict):
    """Archetype storage is a FerroEHR extension surface, EHRbase has none."""
    if not is_ferroehr(session):
        raise HTTPException(
            status_code=400,
            detail="The archetype domain is only supported on FerroEHR",
        )


# registered before the /{archetypeid} routes: FastAPI matches in order
@router.get("/adl14/list")
async def get_archetypes_adl14(
    request: Request,
    offset: int = Query(None),
    fetch: int = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_archetypes_adl14")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await get_archetypes_adl14_ferroehr(
            request, auth, url_base_ext, offset, fetch
        )
        insertlogline(
            redis_client,
            "List archetypes ADL1.4: archetype list retrieved successfully",
        )
        return {"archetypes": response["archetypes"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_archetypes_adl14: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                "List archetypes ADL1.4: archetype list could not be retrieved",
            )
            return JSONResponse(
                content={"archetypes": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during get_archetypes_adl14: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_archetypes_adl14"
            )


@router.post("/adl14")
async def post_archetype_adl14(
    request: Request,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_archetype_adl14")
    _require_ferroehr(session)
    archetype = (data or {}).get("archetype", "")
    if not archetype:
        raise HTTPException(status_code=400, detail="archetype body is required")

    try:
        url_base_ext = session["url_base_ext"]
        response = await post_archetype_adl14_ferroehr(
            request, auth, url_base_ext, archetype
        )
        # the sidebar archetype list is a copy of what FerroEHR holds: drop it
        # so the popup asks again and shows the new archetype
        forget_redis_list(redis_client, KEY_ARCHETYPES_ADL14)
        insertlogline(
            redis_client,
            f"Store archetype ADL1.4: archetype {response.get('archetypeid', '')} stored successfully",
        )
        return {
            "archetype": response["archetype"],
            "archetypeid": response.get("archetypeid", ""),
        }
    except Exception as e:
        logger.error(f"An exception occurred during post_archetype_adl14: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                "Store archetype ADL1.4: archetype could not be stored",
            )
            return JSONResponse(
                content={"archetype": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during post_archetype_adl14: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during post_archetype_adl14"
            )


@router.get("/adl2/list")
async def get_archetypes_adl2(
    request: Request,
    offset: int = Query(None),
    fetch: int = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_archetypes_adl2")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await get_archetypes_adl2_ferroehr(
            request, auth, url_base_ext, offset, fetch
        )
        insertlogline(
            redis_client,
            "List archetypes ADL2: archetype list retrieved successfully",
        )
        return {"archetypes": response["archetypes"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_archetypes_adl2: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                "List archetypes ADL2: archetype list could not be retrieved",
            )
            return JSONResponse(
                content={"archetypes": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during get_archetypes_adl2: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_archetypes_adl2"
            )


# registered before /adl2/list is irrelevant (different shape), but keep
# the count route ahead of any future /adl2/{id} route
@router.get("/adl2/count")
async def count_archetypes_adl2(
    request: Request,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside count_archetypes_adl2")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await count_archetypes_adl2_ferroehr(
            request, auth, url_base_ext
        )
        insertlogline(
            redis_client,
            "Count archetypes ADL2: archetype count retrieved successfully",
        )
        return {"count": response["count"]}
    except Exception as e:
        logger.error(f"An exception occurred during count_archetypes_adl2: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                "Count archetypes ADL2: archetype count could not be retrieved",
            )
            return JSONResponse(
                content={"count": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during count_archetypes_adl2: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during count_archetypes_adl2"
            )


# ---------------------------------------------------------------------------
# ADL2 artefact store (FerroEHR extension): static paths first
# ---------------------------------------------------------------------------
@router.get("/artefact/adl2")
async def get_artefacts_adl2(
    request: Request,
    offset: int = Query(None),
    fetch: int = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_artefacts_adl2")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await get_artefacts_adl2_ferroehr(
            request, auth, url_base_ext, offset, fetch
        )
        insertlogline(
            redis_client,
            "List artefacts ADL2: artefact list retrieved successfully",
        )
        return {"artefacts": response["artefacts"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_artefacts_adl2: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                "List artefacts ADL2: artefact list could not be retrieved",
            )
            return JSONResponse(
                content={"artefacts": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during get_artefacts_adl2: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_artefacts_adl2"
            )


@router.get("/artefact/adl2/count")
async def count_artefacts_adl2(
    request: Request,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside count_artefacts_adl2")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await count_artefacts_adl2_ferroehr(
            request, auth, url_base_ext
        )
        insertlogline(
            redis_client,
            "Count artefacts ADL2: artefact count retrieved successfully",
        )
        return {"count": response["count"]}
    except Exception as e:
        logger.error(f"An exception occurred during count_artefacts_adl2: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                "Count artefacts ADL2: artefact count could not be retrieved",
            )
            return JSONResponse(
                content={"count": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during count_artefacts_adl2: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during count_artefacts_adl2"
            )


@router.delete("/artefact/adl2/{artefactid}")
async def delete_artefact_adl2(
    request: Request,
    artefactid: str,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside delete_artefact_adl2")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await delete_artefact_adl2_ferroehr(
            request, auth, url_base_ext, artefactid
        )
        # an ADL 2 artefact is a template, an archetype or an OPT: the id does
        # not say which, so both ADL 2 lists are dropped
        forget_redis_list(redis_client, KEY_ARCHETYPES_ADL2, KEY_TEMPLATES_ADL2)
        insertlogline(
            redis_client,
            f"Delete artefact ADL2: artefact {artefactid} deleted successfully",
        )
        return {"artefact": response["artefact"]}
    except Exception as e:
        logger.error(f"An exception occurred during delete_artefact_adl2: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Delete artefact ADL2: artefact {artefactid} could not be deleted",
            )
            return JSONResponse(
                content={"artefact": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during delete_artefact_adl2: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during delete_artefact_adl2"
            )


@router.get("/adl14/{archetypeid}/adl2")
async def convert_archetype_adl2(
    request: Request,
    archetypeid: str,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside convert_archetype_adl2")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await convert_archetype_adl2_ferroehr(
            request, auth, url_base_ext, archetypeid
        )
        insertlogline(
            redis_client,
            f"Convert archetype ADL1.4 to ADL2: archetype {archetypeid} converted successfully",
        )
        return {"archetype": response["archetype"]}
    except Exception as e:
        logger.error(f"An exception occurred during convert_archetype_adl2: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Convert archetype ADL1.4 to ADL2: archetype {archetypeid} could not be converted",
            )
            return JSONResponse(
                content={"archetype": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during convert_archetype_adl2: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during convert_archetype_adl2"
            )


@router.get("/adl14/{archetypeid}")
async def get_archetype_adl14(
    request: Request,
    archetypeid: str,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_archetype_adl14")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await get_archetype_adl14_ferroehr(
            request, auth, url_base_ext, archetypeid
        )
        insertlogline(
            redis_client,
            f"Retrieve archetype ADL1.4: archetype {archetypeid} retrieved successfully",
        )
        return {"archetype": response["archetype"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_archetype_adl14: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Retrieve archetype ADL1.4: archetype {archetypeid} could not be retrieved",
            )
            return JSONResponse(
                content={"archetype": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during get_archetype_adl14: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_archetype_adl14"
            )


@router.delete("/adl14/{archetypeid}")
async def delete_archetype_adl14(
    request: Request,
    archetypeid: str,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside delete_archetype_adl14")
    _require_ferroehr(session)

    try:
        url_base_ext = session["url_base_ext"]
        response = await delete_archetype_adl14_ferroehr(
            request, auth, url_base_ext, archetypeid
        )
        forget_redis_list(redis_client, KEY_ARCHETYPES_ADL14)
        insertlogline(
            redis_client,
            f"Delete archetype ADL1.4: archetype {archetypeid} deleted successfully",
        )
        return {"archetype": response["archetype"]}
    except Exception as e:
        logger.error(f"An exception occurred during delete_archetype_adl14: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Delete archetype ADL1.4: archetype {archetypeid} could not be deleted",
            )
            return JSONResponse(
                content={"archetype": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during delete_archetype_adl14: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during delete_archetype_adl14"
            )
