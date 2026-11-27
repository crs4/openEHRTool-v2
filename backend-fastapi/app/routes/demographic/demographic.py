from fastapi import APIRouter, HTTPException, Request, Depends, Query
from uuid import UUID
from fastapi.responses import JSONResponse
import redis
from app.dependencies.redis_dependency import get_redis_client
from app.dependencies.session_dependency import require_session as get_session_dep
from app.utils import get_logger, insertlogline, get_exception_status_code, is_ferroehr
from app.backend_ferroehr.demographic.demographic import (
    create_party_ferroehr,
    get_party_ferroehr,
    put_party_ferroehr,
    delete_party_ferroehr,
    get_party_tags_ferroehr,
    put_party_tags_ferroehr,
    delete_party_tag_ferroehr,
    get_versioned_party_ferroehr,
)
from app.models.demographic.demographic import get_party_type_enum_value
from datetime import datetime

router = APIRouter()


def _require_ferroehr(session: dict):
    """The demographic domain is FerroEHR only: EHRbase exposes no such API."""
    if not is_ferroehr(session):
        raise HTTPException(
            status_code=400,
            detail="The demographic domain is only supported on FerroEHR",
        )


@router.get("/versioned_party/{partyid}")
async def get_versioned_party(
    request: Request,
    partyid: UUID,
    data: str = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_versioned_party")
    _require_ferroehr(session)
    partyid = str(partyid)

    # same option codes as the versioned composition route
    option = 0
    try:
        if data == "":
            option = 5
        elif data == "versionedinfo":
            option = 1
        elif data == "versionedhistory":
            option = 2
        elif "::" in data:
            try:
                UUID(data.split("::")[0])
                option = 4
            except ValueError:
                pass
        else:
            try:
                datetime.fromisoformat(data)
                option = 3
            except ValueError:
                pass
        if option == 0:
            raise HTTPException(status_code=400)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid data")

    try:
        url_base = session["url_base"]
        response = await get_versioned_party_ferroehr(
            request, auth, url_base, partyid, option, data
        )
        insertlogline(
            redis_client,
            f"Get versioned party: versioned party {partyid} retrieved successfully",
        )
        return {"party": response["party"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_versioned_party: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Get versioned party: versioned party {partyid} could not be retrieved",
            )
            return JSONResponse(
                content={"party": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during get_versioned_party: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_versioned_party"
            )


@router.post("/{partytype}")
async def create_party(
    request: Request,
    partytype: str,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside create_party")
    _require_ferroehr(session)
    partytype = get_party_type_enum_value(partytype)
    party = (data or {}).get("party", "")
    if not party:
        raise HTTPException(status_code=400, detail="party body is required")

    try:
        url_base = session["url_base"]
        response = await create_party_ferroehr(
            request, auth, url_base, partytype, party
        )
        insertlogline(
            redis_client,
            f"Create party: {partytype} created successfully in demographic domain",
        )
        return {"party": response["party"], "partyid": response.get("partyid", "")}
    except Exception as e:
        logger.error(f"An exception occurred during create_party: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Create party: {partytype} could not be created in demographic domain",
            )
            return JSONResponse(
                content={"party": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during create_party: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during create_party"
            )


@router.get("/{partytype}/{partyid}")
async def get_party(
    request: Request,
    partytype: str,
    partyid: UUID,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_party")
    _require_ferroehr(session)
    partytype = get_party_type_enum_value(partytype)
    partyid = str(partyid)

    try:
        url_base = session["url_base"]
        response = await get_party_ferroehr(request, auth, url_base, partytype, partyid)
        insertlogline(
            redis_client,
            f"Get party: {partytype} {partyid} retrieved successfully from demographic domain",
        )
        return {"party": response["party"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_party: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Get party: {partytype} {partyid} could not be retrieved from demographic domain",
            )
            return JSONResponse(
                content={"party": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during get_party: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_party"
            )


@router.put("/{partytype}/{partyid}")
async def put_party(
    request: Request,
    partytype: str,
    partyid: UUID,
    data: dict = None,
    version: str = Query(""),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside put_party")
    _require_ferroehr(session)
    partytype = get_party_type_enum_value(partytype)
    partyid = str(partyid)
    party = (data or {}).get("party", "")
    if not party:
        raise HTTPException(status_code=400, detail="party body is required")

    try:
        url_base = session["url_base"]
        response = await put_party_ferroehr(
            request, auth, url_base, partytype, partyid, party, version
        )
        insertlogline(
            redis_client,
            f"Update party: {partytype} {partyid} updated successfully in demographic domain",
        )
        return {"party": response["party"], "partyid": response.get("partyid", "")}
    except Exception as e:
        logger.error(f"An exception occurred during put_party: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Update party: {partytype} {partyid} could not be updated in demographic domain",
            )
            return JSONResponse(
                content={"party": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during put_party: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during put_party"
            )


@router.delete("/{partytype}/{partyid}")
async def delete_party(
    request: Request,
    partytype: str,
    partyid: UUID,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside delete_party")
    _require_ferroehr(session)
    partytype = get_party_type_enum_value(partytype)
    partyid = str(partyid)

    try:
        url_base = session["url_base"]
        response = await delete_party_ferroehr(
            request, auth, url_base, partytype, partyid
        )
        insertlogline(
            redis_client,
            f"Delete party: {partytype} {partyid} deleted successfully from demographic domain",
        )
        return {"party": response.get("party", {"status": "success"})}
    except Exception as e:
        logger.error(f"An exception occurred during delete_party: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Delete party: {partytype} {partyid} could not be deleted from demographic domain",
            )
            return JSONResponse(
                content={"party": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during delete_party: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during delete_party"
            )


@router.get("/{partytype}/{partyid}/tags")
async def get_party_tags(
    request: Request,
    partytype: str,
    partyid: UUID,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_party_tags")
    _require_ferroehr(session)
    partytype = get_party_type_enum_value(partytype)
    partyid = str(partyid)

    try:
        url_base = session["url_base"]
        response = await get_party_tags_ferroehr(
            request, auth, url_base, partytype, partyid
        )
        insertlogline(
            redis_client,
            f"Get party tags: tags of {partytype} {partyid} retrieved successfully",
        )
        return {"tags": response["tags"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_party_tags: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Get party tags: tags of {partytype} {partyid} could not be retrieved",
            )
            return JSONResponse(
                content={"tags": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during get_party_tags: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_party_tags"
            )


@router.put("/{partytype}/{partyid}/tags")
async def put_party_tags(
    request: Request,
    partytype: str,
    partyid: UUID,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside put_party_tags")
    _require_ferroehr(session)
    partytype = get_party_type_enum_value(partytype)
    partyid = str(partyid)
    tags = (data or {}).get("tags", "")
    if not tags:
        raise HTTPException(status_code=400, detail="tags body is required")

    try:
        url_base = session["url_base"]
        response = await put_party_tags_ferroehr(
            request, auth, url_base, partytype, partyid, tags
        )
        insertlogline(
            redis_client,
            f"Update party tags: tags of {partytype} {partyid} replaced successfully",
        )
        return {"tags": response["tags"]}
    except Exception as e:
        logger.error(f"An exception occurred during put_party_tags: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Update party tags: tags of {partytype} {partyid} could not be replaced",
            )
            return JSONResponse(
                content={"tags": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during put_party_tags: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during put_party_tags"
            )


@router.delete("/{partytype}/{partyid}/tags/{tagkey}")
async def delete_party_tag(
    request: Request,
    partytype: str,
    partyid: UUID,
    tagkey: str,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside delete_party_tag")
    _require_ferroehr(session)
    partytype = get_party_type_enum_value(partytype)
    partyid = str(partyid)

    try:
        url_base = session["url_base"]
        response = await delete_party_tag_ferroehr(
            request, auth, url_base, partytype, partyid, tagkey
        )
        insertlogline(
            redis_client,
            f"Delete party tag: key {tagkey} of {partytype} {partyid} deleted successfully",
        )
        return {"tags": response.get("tags", {"status": "success"})}
    except Exception as e:
        logger.error(f"An exception occurred during delete_party_tag: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Delete party tag: key {tagkey} of {partytype} {partyid} could not be deleted",
            )
            return JSONResponse(
                content={"tags": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during delete_party_tag: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during delete_party_tag"
            )
