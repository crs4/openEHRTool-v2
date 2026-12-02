from fastapi import APIRouter, HTTPException, Request, Depends
from app.dependencies.session_dependency import require_session as get_session_dep
from app.backend_ehrbase.sidebar.rsidebar.rsidebar import get_sidebar_ehrs_ehrbase, get_sidebar_templates_ehrbase, get_sidebar_compositions_ehrbase, get_sidebar_queries_ehrbase
from app.backend_ferroehr.sidebar.rsidebar.rsidebar import get_sidebar_ehrs_ferroehr, get_sidebar_templates_ferroehr, get_sidebar_compositions_ferroehr, get_sidebar_queries_ferroehr, get_sidebar_parties_ferroehr
from app.utils import get_logger, select_backend, is_ferroehr
from fastapi.responses import JSONResponse

router = APIRouter()

@router.get("/ehrs")
async def get_sidebar_ehrs(request: Request, session: dict = Depends(get_session_dep)):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug('inside get_sidebar_ehrs')
    try:
        url_base = session["url_base"]
        redis_client = getattr(request.app.state, "redis_client", None)
        ehrs = await select_backend(
            session, get_sidebar_ehrs_ehrbase, get_sidebar_ehrs_ferroehr
        )(request, auth, url_base, redis_client)
        return JSONResponse(content= {"ehrs": ehrs}, status_code=200)
    except Exception as e:
        print(f"An exception occurred during get_sidebar_ehrs: {e}")
        raise HTTPException(status_code=500, detail="Server error during get_sidebar_ehrs")

@router.get("/templates")
async def get_sidebar_templates(request: Request, session: dict = Depends(get_session_dep)):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug('inside get_sidebar_templates')
    try:
        url_base = session["url_base"]
        redis_client = getattr(request.app.state, "redis_client", None)
        templates = await select_backend(
            session, get_sidebar_templates_ehrbase, get_sidebar_templates_ferroehr
        )(request, auth, url_base, redis_client)
        return JSONResponse(content= {"templates": templates}, status_code=200)
    except Exception as e:
        print(f"An exception occurred during get_sidebar_templates: {e}")
        raise HTTPException(status_code=500, detail="Server error during get_sidebar_templates")

@router.get("/compositions")
async def get_sidebar_compositions(request: Request, session: dict = Depends(get_session_dep)):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug('inside get_sidebar_compositions')
    try:
        url_base = session["url_base"]
        redis_client = getattr(request.app.state, "redis_client", None)
        compositions = await select_backend(
            session, get_sidebar_compositions_ehrbase, get_sidebar_compositions_ferroehr
        )(request, auth, url_base, redis_client)
        return JSONResponse(content= {"compositions": compositions}, status_code=200)
    except Exception as e:
        print(f"An exception occurred during get_sidebar_compositions: {e}")
        raise HTTPException(status_code=500, detail="Server error during get_sidebar_compositions")

@router.get("/queries")
async def get_sidebar_queries(request: Request, session: dict = Depends(get_session_dep)):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug('inside get_sidebar_queries')
    try:
        url_base = session["url_base"]
        redis_client = getattr(request.app.state, "redis_client", None)
        queries = await select_backend(
            session, get_sidebar_queries_ehrbase, get_sidebar_queries_ferroehr
        )(request, auth, url_base, redis_client)
        return JSONResponse(content= {"queries": queries}, status_code=200)
    except Exception as e:
        print(f"An exception occurred during get_sidebar_queries: {e}")
        raise HTTPException(status_code=500, detail="Server error during get_sidebar_queries")

@router.get("/parties")
async def get_sidebar_parties(request: Request, session: dict = Depends(get_session_dep)):
    # the demographic domain is FerroEHR only: EHRbase exposes no party API
    # and no demographic AQL, so there is nothing to list on an EHRbase session
    if not is_ferroehr(session):
        raise HTTPException(
            status_code=400,
            detail="The demographic domain is only supported on FerroEHR",
        )
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug('inside get_sidebar_parties')
    try:
        url_base = session["url_base"]
        redis_client = getattr(request.app.state, "redis_client", None)
        parties = await get_sidebar_parties_ferroehr(request, auth, url_base, redis_client)
        return JSONResponse(content= {"parties": parties}, status_code=200)
    except HTTPException:
        # the reason the demographic AQL came back with (an AQL the server
        # refuses, a server that cannot be reached) is what the popup shows
        raise
    except Exception as e:
        print(f"An exception occurred during get_sidebar_parties: {e}")
        raise HTTPException(status_code=500, detail="Server error during get_sidebar_parties")
