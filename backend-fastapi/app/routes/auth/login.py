from fastapi import APIRouter, HTTPException, Request, Depends
from app.utils import getauth, setEHRbasepaths, insertlogline
from app.security import create_jwt_token, get_token_from_header
from app.dependencies.redis_dependency import get_redis_client
from app.dependencies.session_dependency import (
    create_session,
    delete_session,
    get_user_session,
    require_session,
)
from app.backend_ehrbase.status.status import get_status
from app.models.auth.login import LoginRequest
import redis

router = APIRouter()


@router.post("/login")
async def login(request: Request, login_data: LoginRequest,
                redis_client: redis.StrictRedis = Depends(get_redis_client)):
    logger = request.app.state.logger

    username = login_data.username
    password = login_data.password
    input_url = login_data.url
    auth = getauth(username, password)

    try:
        url = str(input_url) + "rest/status"
        response = await get_status(request=request, auth=auth, url_status=url)
        if response.status_code == 200:
            ehrbase_version = response.json()['ehrbase_version']
            url_base, url_base_ecis, url_base_admin, url_base_management, url_base_status = setEHRbasepaths(str(input_url))
            session_data = {
                "username": username,
                "auth": auth,
                "url_base": url_base,
                "url_base_ecis": url_base_ecis,
                "url_base_admin": url_base_admin,
                "url_base_management": url_base_management,
                "url_base_status": url_base_status,
                "ehrbase_version": ehrbase_version,
            }
            session_id = create_session(redis_client, session_data)
            logger.debug(f"Successfully logged in with username: {username}")
            insertlogline(redis_client, f"Successfully logged in with username: {username} input_url: {input_url}")
            token = create_jwt_token(username, secret_key=request.app.state.secret_key, session_id=session_id)
            return {"token": token}
        else:
            insertlogline(redis_client, f"Unsuccessfully logged in with username: {username} input_url: {input_url}")
            raise HTTPException(status_code=401, detail="Invalid credentials")
    except HTTPException:
        raise
    except Exception as e:
        print(f"An exception occurred during login: {e}")
        raise HTTPException(status_code=500, detail="Server error during login") from e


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
        "ehrbase_version": session.get("ehrbase_version", ""),
        "url_base": session.get("url_base", ""),
    }


@router.post("/logout")
async def logout(request: Request,
                 redis_client: redis.StrictRedis = Depends(get_redis_client),
                 token: str = Depends(get_token_from_header)):
    session = get_user_session(request, redis_client, token)
    delete_session(redis_client, request.state.session_id)
    insertlogline(redis_client, f"Logged out: username: {session.get('username', '')}")
    return {"status": "success"}
