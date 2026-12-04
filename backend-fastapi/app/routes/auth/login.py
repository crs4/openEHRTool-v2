from fastapi import APIRouter, HTTPException, Request, Depends
import httpx
from app.backend_ehrbase import unreachable_server_detail
from app.utils import (
    getauth,
    setEHRbasepaths,
    setFerroEHRpaths,
    insertlogline,
)
from app.security import create_jwt_token, get_token_from_header
from app.dependencies.redis_dependency import get_redis_client
from app.dependencies.session_dependency import (
    create_session,
    delete_session,
    get_user_session,
    require_session,
)
from app.backend_ehrbase.status.status import get_status
from app.backend_ferroehr.status.status import (
    get_status as get_status_ferroehr,
    get_capabilities,
)
from app.models.auth.login import (
    LoginRequest,
    PLATFORM_EHRBASE,
    PLATFORM_FERROEHR,
)
import redis

router = APIRouter()


@router.post("/login")
async def login(request: Request, login_data: LoginRequest,
                redis_client: redis.StrictRedis = Depends(get_redis_client)):
    logger = request.app.state.logger

    username = login_data.username
    password = login_data.password
    input_url = login_data.url
    platform = login_data.platform
    auth = getauth(username, password)

    try:
        if platform == PLATFORM_FERROEHR:
            session_data = await _ferroehr_session_data(
                request, logger, redis_client, username, password, auth,
                str(input_url),
            )
        else:
            session_data = await _ehrbase_session_data(
                request, logger, redis_client, username, auth, str(input_url)
            )
        session_id = create_session(redis_client, session_data)
        logger.debug(f"Successfully logged in with username: {username}")
        insertlogline(redis_client, f"Successfully logged in with username: {username} input_url: {input_url} platform: {platform}")
        token = create_jwt_token(username, secret_key=request.app.state.secret_key, session_id=session_id)
        return {"token": token, "platform": platform}
    except HTTPException:
        raise
    except httpx.RequestError as e:
        # the URL the user typed cannot be reached (typo in the host, server
        # down): a client-side problem, so report the reason instead of a 500
        insertlogline(
            redis_client,
            f"Unsuccessfully logged in with username: {username} input_url: {input_url} ({type(e).__name__})",
        )
        logger.error(f"Cannot reach the EHR server during login: {e}")
        raise HTTPException(
            status_code=400, detail=unreachable_server_detail(str(input_url), e)
        ) from e
    except Exception as e:
        print(f"An exception occurred during login: {e}")
        raise HTTPException(status_code=500, detail="Server error during login") from e


async def _ehrbase_session_data(request, logger, redis_client, username, auth, input_url):
    """Validate credentials against EHRbase and build the session payload."""
    url = input_url + "rest/status"
    response = await get_status(request=request, auth=auth, url_status=url)
    if response.status_code != 200:
        insertlogline(redis_client, f"Unsuccessfully logged in with username: {username} input_url: {input_url}")
        raise HTTPException(status_code=401, detail="Invalid credentials")
    ehrbase_version = response.json()['ehrbase_version']
    url_base, url_base_ecis, url_base_admin, url_base_management, url_base_status, url_base_tags = setEHRbasepaths(input_url)
    return {
        "username": username,
        "platform": PLATFORM_EHRBASE,
        "auth": auth,
        "url_base": url_base,
        "url_base_ecis": url_base_ecis,
        "url_base_admin": url_base_admin,
        "url_base_management": url_base_management,
        "url_base_status": url_base_status,
        "url_base_tags": url_base_tags,
        "ehrbase_version": ehrbase_version,
    }


async def _ferroehr_session_data(request, logger, redis_client, username, password, auth, input_url):
    """Validate credentials against FerroEHR and build the session payload.

    ``GET {url}rest/status`` is served without credentials, so it only
    proves the server is reachable and gives the version; the credential
    check is the authenticated ``OPTIONS {base}`` capability manifest,
    which answers 401 on wrong credentials.
    """
    url = input_url + "rest/status"
    response = await get_status_ferroehr(request=request, auth=auth, url_status=url)
    if response.status_code != 200:
        insertlogline(redis_client, f"Unsuccessfully logged in with username: {username} input_url: {input_url}")
        raise HTTPException(status_code=401, detail="Invalid credentials")
    status_payload = response.json()

    url_base, url_base_ecis, url_base_admin, url_base_management, url_base_status, url_base_ext = setFerroEHRpaths(input_url)
    capabilities = await get_capabilities(request=request, auth=auth, url_base=url_base)
    if capabilities.status_code == 401:
        insertlogline(redis_client, f"Unsuccessfully logged in with username: {username} input_url: {input_url}")
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if capabilities.status_code != 200:
        raise HTTPException(
            status_code=capabilities.status_code,
            detail=f"FerroEHR capability check failed: {capabilities.text}",
        )

    # the OPTIONS manifest is the authoritative source for the version;
    # /rest/status is the fallback
    version = ""
    try:
        manifest = capabilities.json()
    except ValueError:
        manifest = {}
    version = manifest.get("solution_version", "")
    if not version:
        version = status_payload.get("server_version", "")

    return {
        "username": username,
        "platform": PLATFORM_FERROEHR,
        "auth": auth,
        "url_base": url_base,
        "url_base_ecis": url_base_ecis,
        "url_base_admin": url_base_admin,
        "url_base_management": url_base_management,
        "url_base_status": url_base_status,
        "url_base_ext": url_base_ext,
        "ehrbase_version": version,
        # openEHR specification the server declares (e.g. "1.1.0") and its
        # conformance profile, both from the capability manifest
        "restapi_specs_version": manifest.get("restapi_specs_version", ""),
        "conformance_profile": manifest.get("conformance_profile", ""),
    }


@router.get("/session")
async def session_info(
    request: Request,
    session: dict = Depends(require_session),
):
    """Describe the current session.

    The frontend calls this before opening a protected page: a token found in
    localStorage is only a claim, the backend (which owns the Redis session)
    has the final say. Credentials are never returned.
    """
    return {
        "username": session.get("username", ""),
        "platform": session.get("platform", "ehrbase"),
        "ehrbase_version": session.get("ehrbase_version", ""),
        "url_base": session.get("url_base", ""),
        "restapi_specs_version": session.get("restapi_specs_version", ""),
        "conformance_profile": session.get("conformance_profile", ""),
    }


@router.post("/logout")
async def logout(request: Request,
                 redis_client: redis.StrictRedis = Depends(get_redis_client),
                 token: str = Depends(get_token_from_header)):
    session = get_user_session(request, redis_client, token)
    delete_session(redis_client, request.state.session_id)
    insertlogline(redis_client, f"Logged out: username: {session.get('username', '')}")
    return {"status": "success"}
