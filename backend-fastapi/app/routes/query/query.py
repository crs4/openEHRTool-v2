from fastapi import APIRouter, HTTPException, Request, Depends, Query
from uuid import UUID
from app.utils import get_logger
from app.utils import insertlogline
from app.utils import get_exception_status_code
from app.utils import select_backend
from app.utils import is_ferroehr
from fastapi.responses import JSONResponse

from app.backend_ehrbase.query.query import (
    get_queries_ehrbase,
    get_query_ehrbase,
    put_query_ehrbase,
    runstored_query_get_ehrbase,
    runstored_query_post_ehrbase,
    run_query_get_ehrbase,
    run_query_post_ehrbase,
)
from app.backend_ferroehr.query.query import (
    get_queries_ferroehr,
    get_query_ferroehr,
    put_query_ferroehr,
    runstored_query_get_ferroehr,
    runstored_query_post_ferroehr,
    run_query_get_ferroehr,
    run_query_post_ferroehr,
    post_cohort_ferroehr,
)
import redis
from app.dependencies.redis_dependency import get_redis_client
from app.dependencies.session_dependency import require_session as get_session_dep
from typing import Optional
import json
from app.models.query.query import AQLVersion, check_cohort_body, check_query_name

from datetime import datetime
from lxml import etree

router = APIRouter()


@router.get("/query")
async def get_queries(
    request: Request,
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_queries")
    try:
        url_base = session["url_base"]
        response = await select_backend(
            session, get_queries_ehrbase, get_queries_ferroehr
        )(request, auth, url_base)
        return JSONResponse(content={"query": response["query"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during get_queries: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            return JSONResponse(
                content={"query": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during get_queries: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_queries"
            )


@router.get("/")
async def get_query(
    request: Request,
    queryname: str = Query(...),
    version: Optional[str] = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_query")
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
        url_base = session["url_base"]
        response = await select_backend(
            session, get_query_ehrbase, get_query_ferroehr
        )(request, auth, url_base, queryname, version)
        if version:
            insertlogline(
                redis_client,
                f"Get query: query {queryname} version {version} retrieved successfully",
            )
        else:
            insertlogline(
                redis_client,
                f"Get query: query versions for {queryname}  retrieved successfully",
            )
        return JSONResponse(content={"query": response["query"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during get_query: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            if version:
                insertlogline(
                    redis_client,
                    f"Get query: query {queryname} version {version} could not be retrieved",
                )
            else:
                insertlogline(
                    redis_client,
                    f"Get query: query versions for {queryname} could not be retrieved",
                )
            return JSONResponse(
                content={"query": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during get_query: {e}")
            raise HTTPException(status_code=500, detail="Server error during get_query")


@router.put("/")
async def put_query(
    request: Request,
    q: str = Query(...),
    queryname: str = Query(...),
    version: str = Query(...),
    qtype: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside put_query")
    try:
        if version != None and version != "":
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
        url_base = session["url_base"]
        q = q.translate({ord(c): " " for c in "\n\r"})
        response = await select_backend(
            session, put_query_ehrbase, put_query_ferroehr
        )(request, auth, url_base, q, queryname, version, qtype)
        if not version:
            version = response["query"]["version"]
        insertlogline(
            redis_client,
            f"Put query: query {queryname} version {version} inserted successfully",
        )
        # update redis query list
        # new_element = (
        #     response["query"]["name"]
        #     + " "
        #     + response["query"]["version"]
        #     + " "
        #     + response["query"]["saved"]
        # )
        new_element = {
            "name": response["query"]["name"],
            "version": response["query"]["version"],
            "saved": response["query"]["saved"],
        }
        # redis_client.rpush("key_queries", new_element)
        redis_client.rpush("key_queries", json.dumps(new_element))
        return JSONResponse(content={"query": response["query"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during put_query: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            if version:
                insertlogline(
                    redis_client,
                    f"Put query: query {queryname} version {version} could not be inserted",
                )
            else:
                insertlogline(
                    redis_client,
                    f"Get query: query{queryname} could not be inserted",
                )
            return JSONResponse(
                content={"query": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during put_query: {e}")
            raise HTTPException(status_code=500, detail="Server error during put_query")


@router.get("/runstored")
async def runstored_query_get(
    request: Request,
    queryname: str = Query(...),
    version: AQLVersion = Query(...),
    fetch: Optional[int] = Query(None),
    offset: Optional[int] = Query(None),
    queryparams: Optional[str] = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside runstored_query_get")

    try:
        version = version.root
        if queryparams:
            queryparams = queryparams.replace("%3D", "=").replace("%2C", ",")
        url_base = session["url_base"]
        response = await select_backend(
            session, runstored_query_get_ehrbase, runstored_query_get_ferroehr
        )(request, auth, url_base, queryname, version, fetch, offset, queryparams)
        insertlogline(
            redis_client,
            f"Run (Get) query stored: ran query {queryname} version {version}  successfully",
        )
        return JSONResponse(content={"query": response["query"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during runstored_query_get: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Run (Get) query stored: query {queryname} version {version} ran unsuccessfully",
            )
            return JSONResponse(
                content={"query": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during runstored_query_get: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during runstored_query_get"
            )


@router.post("/runstored")
async def runstored_query_post(
    request: Request,
    queryname: str = Query(...),
    version: AQLVersion = Query(...),
    fetch: Optional[int] = Query(None),
    offset: Optional[int] = Query(None),
    queryparams: Optional[str] = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside runstored_query_post")

    try:
        version = version.root
        if queryparams:
            queryparams = queryparams.replace("%3D", "=").replace("%2C", ",")
        url_base = session["url_base"]
        response = await select_backend(
            session, runstored_query_post_ehrbase, runstored_query_post_ferroehr
        )(request, auth, url_base, queryname, version, fetch, offset, queryparams)
        insertlogline(
            redis_client,
            f"Run (Post) query stored: ran query {queryname} version {version}  successfully",
        )
        return JSONResponse(content={"query": response["query"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during runstored_query_post: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Run (Post) query stored: query {queryname} version {version} ran unsuccessfully",
            )
            return JSONResponse(
                content={"query": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during runstored_query_post: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during runstored_query_post"
            )


@router.get("/run")
async def run_query_get(
    request: Request,
    q: str = Query(...),
    fetch: Optional[int] = Query(None),
    offset: Optional[int] = Query(None),
    queryparams: Optional[str] = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside run_query_get")

    try:
        if queryparams:
            queryparams = queryparams.replace("%3D", "=").replace("%2C", ",")
        url_base = session["url_base"]
        response = await select_backend(
            session, run_query_get_ehrbase, run_query_get_ferroehr
        )(request, auth, url_base, q, fetch, offset, queryparams)
        insertlogline(
            redis_client,
            f"Run (Get) query: ran query={q} successfully",
        )
        return JSONResponse(content={"query": response["query"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during run_query_get: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Run (Get) query: query {q} ran unsuccessfully",
            )
            return JSONResponse(
                content={"query": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during run_query_get: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during run_query_get"
            )


@router.post("/run")
async def run_query_post(
    request: Request,
    q: str = Query(...),
    fetch: Optional[int] = Query(None),
    offset: Optional[int] = Query(None),
    queryparams: Optional[str] = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside run_query_post")

    try:
        url_base = session["url_base"]
        response = await select_backend(
            session, run_query_post_ehrbase, run_query_post_ferroehr
        )(request, auth, url_base, q, fetch, offset, queryparams)
        insertlogline(
            redis_client,
            f"Run (Post) query: ran query={q} successfully",
        )
        return JSONResponse(content={"query": response["query"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during run_query_post: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Run (Post) query: query {q} ran unsuccessfully",
            )
            return JSONResponse(
                content={"query": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during run_query_post: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during run_query_post"
            )


# ---------------------------------------------------------------------------
# Cohort AQL: FerroEHR-only (extensions query/cohort), EHRbase has no equivalent
# ---------------------------------------------------------------------------
@router.post("/cohort")
async def post_cohort(
    request: Request,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_cohort")
    if not is_ferroehr(session):
        raise HTTPException(
            status_code=400,
            detail="Cohort queries are only supported on FerroEHR",
        )
    cohort = (data or {}).get("cohort", "")
    if not cohort:
        raise HTTPException(status_code=400, detail="cohort body is required")
    cohort = check_cohort_body(cohort)

    try:
        # The cohort surface is a FerroEHR extension, not part of the openEHR
        # API group: it lives under the extensions base.
        url_base_ext = session["url_base_ext"]
        response = await post_cohort_ferroehr(request, auth, url_base_ext, cohort)
        insertlogline(
            redis_client,
            "Run cohort query: cohort query ran successfully",
        )
        return JSONResponse(content={"query": response["query"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during post_cohort: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                "Run cohort query: cohort query ran unsuccessfully",
            )
            return JSONResponse(
                content={"query": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during post_cohort: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during post_cohort"
            )
