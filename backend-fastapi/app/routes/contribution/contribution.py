from fastapi import APIRouter, HTTPException, Request, Depends, Query
from uuid import UUID
from app.utils import get_logger
from app.utils import insertlogline
from app.utils import get_exception_status_code
from app.utils import select_backend
from app.utils import is_ferroehr
from fastapi.responses import JSONResponse

from app.backend_ehrbase.contribution.contribution import (
    get_contribution_ehrbase,
    post_contribution_ehrbase,
)
from app.backend_ferroehr.contribution.contribution import (
    get_contribution_ferroehr,
    get_contributions_ferroehr,
    post_contribution_ferroehr,
)
import redis
from app.dependencies.redis_dependency import get_redis_client
from app.dependencies.session_dependency import require_session as get_session_dep
from typing import Optional
import json
from app.models.contribution.contribution import (
    get_contribution_enum_value,
    ContributionPost,
)

from app.models import VersionedObjectId
from datetime import datetime
from lxml import etree

router = APIRouter()


@router.post("/")
async def post_contribution(
    request: Request,
    data: ContributionPost,
    ehrid: UUID = Query(...),
    format: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_contribution")
    contribution = data.contribution
    logger.debug(f"contribution: {contribution}")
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
        url_base = session["url_base"]
        ehrid = str(ehrid)
        response = await select_backend(
            session, post_contribution_ehrbase, post_contribution_ferroehr
        )(
            request,
            auth,
            url_base,
            ehrid,
            contribution,
            format,
        )
        contributionid = response["contributionid"]
        insertlogline(
            redis_client,
            f"Post contribution: contribution= {contributionid},for ehrid={ehrid}, posted successfully",
        )

        return JSONResponse(
            content={"contribution": response["contribution"]}, status_code=200
        )
    except Exception as e:
        logger.error(f"An exception occurred during post_contribution: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Post contribution: contribution, for ehrid={ehrid}, could not be inserted successfully",
            )
            return JSONResponse(
                content={"contribution": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during post_contribution: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during post_contribution"
            )


@router.get("/list")
async def get_contributions(
    request: Request,
    ehrid: UUID = Query(...),
    offset: int = Query(None),
    fetch: int = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_contributions")
    # EHRbase exposes no contribution listing at all
    if not is_ferroehr(session):
        raise HTTPException(
            status_code=400,
            detail="Contribution listing is only supported on FerroEHR",
        )
    ehrid = str(ehrid)

    try:
        url_base_ext = session["url_base_ext"]
        response = await get_contributions_ferroehr(
            request, auth, url_base_ext, ehrid, offset, fetch
        )
        insertlogline(
            redis_client,
            f"List contributions: contributions of EHR {ehrid} retrieved successfully",
        )
        return {"contributions": response["contributions"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_contributions: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"List contributions: contributions of EHR {ehrid} could not be retrieved",
            )
            return JSONResponse(
                content={"contributions": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during get_contributions: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_contributions"
            )


@router.get("/{contributionid}")
async def get_contribution(
    request: Request,
    contributionid: str,
    ehrid: UUID = Query(...),
    format: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_contribution")
    try:
        contributionid = contributionid.replace("%3A", ":")
        if ":" in contributionid:
            VersionedObjectId(contributionid)
        else:
            UUID(contributionid)
    except Exception as e:
        logger.error(f"Invalid contributionid: {contributionid}")
        raise HTTPException(status_code=400, detail="Invalid contributionid")

    try:
        ehrid = str(ehrid)
        url_base = session["url_base"]
        format = get_contribution_enum_value(format)
        response = await select_backend(
            session, get_contribution_ehrbase, get_contribution_ferroehr
        )(
            request,
            auth,
            url_base,
            contributionid,
            ehrid,
            format,
        )
        insertlogline(
            redis_client,
            f"Get contribution: contributionid={contributionid} ehrid={ehrid} and format={format} retrieved successfully",
        )
        return JSONResponse(
            content={"contribution": response["contribution"]}, status_code=200
        )
    except Exception as e:
        logger.error(f"An exception occurred during get_contribution: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Get contribution: contributionid={contributionid} ehrid={ehrid} and format={format} could not be retrieved",
            )
            return JSONResponse(
                content={"contribution": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during get_contribution: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_contribution"
            )
