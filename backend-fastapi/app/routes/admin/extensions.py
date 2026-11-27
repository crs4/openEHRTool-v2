from fastapi import APIRouter, HTTPException, Request, Depends, Query
from fastapi.responses import JSONResponse
import redis
from app.utils import get_logger, insertlogline, get_exception_status_code, is_ferroehr
from app.dependencies.redis_dependency import get_redis_client
from app.dependencies.session_dependency import require_session as get_session_dep
from app.backend_ferroehr.admin.ehr import delete_party_admin_ferroehr
from app.backend_ferroehr.admin.report import (
    get_report_composition_version_count_admin_ferroehr,
    get_report_contribution_admin_ferroehr,
    get_report_contribution_count_admin_ferroehr,
    get_report_versioned_composition_count_admin_ferroehr,
)
from app.backend_ferroehr.admin.marks import (
    get_access_delay_admin_ferroehr,
    post_access_delay_admin_ferroehr,
    post_access_delay_release_admin_ferroehr,
    get_access_opt_out_admin_ferroehr,
    post_access_opt_out_admin_ferroehr,
    post_access_opt_out_reverse_admin_ferroehr,
    get_access_restriction_admin_ferroehr,
    post_access_restriction_admin_ferroehr,
    post_access_restriction_lift_admin_ferroehr,
    get_restriction_admin_ferroehr,
    post_restriction_admin_ferroehr,
    post_restriction_lift_admin_ferroehr,
    get_retention_policy_admin_ferroehr,
    put_retention_policy_admin_ferroehr,
)
from app.backend_ferroehr.admin.dump import (
    post_dump_admin_ferroehr,
    post_load_admin_ferroehr,
)

# FerroEHR admin extensions (swagger "FerroEHR: Admin"): the ADMIN tag
# pieces missing from the shared admin routes (party delete), the
# admin-report counts/report, the admin-marks subset and admin-dump-load.
# Everything here is FerroEHR-only: an EHRbase session gets a 400.

router = APIRouter()


def _require_ferroehr(session: dict):
    if not is_ferroehr(session):
        raise HTTPException(
            status_code=400,
            detail="The admin extensions domain is only supported on FerroEHR",
        )


async def _process(request, redis_client, session, routine, log_label, key, **kwargs):
    """Shared plumbing for the admin extension routes."""
    logger = get_logger(request)
    try:
        response = await routine(request, session["auth"], session["url_base_management"], **kwargs)
        insertlogline(redis_client, f"{log_label}: processed successfully")
        return JSONResponse(content={key: response[key]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during {log_label}: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(redis_client, f"{log_label}: could not be processed")
            return JSONResponse(
                content={key: e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during {log_label}: {e}")
            raise HTTPException(status_code=500, detail=f"Server error during {log_label}")


def _body_of(data: dict) -> str:
    body = (data or {}).get("body", "")
    if not body:
        raise HTTPException(status_code=400, detail="body is required")
    return body


# ---------------------------------------------------------------------------
# ADMIN tag: party hard delete
# ---------------------------------------------------------------------------
@router.delete("/party/{partyid}")
async def delete_party_admin(
    request: Request,
    partyid: str,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside delete_party_admin")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        delete_party_admin_ferroehr, "Delete party (admin)", "party",
        partyid=partyid,
    )


# ---------------------------------------------------------------------------
# admin-report
# ---------------------------------------------------------------------------
@router.get("/report/composition_version/count")
async def get_report_composition_version_count(
    request: Request,
    a_service: str = Query(None),
    time_interval: str = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside get_report_composition_version_count")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        get_report_composition_version_count_admin_ferroehr,
        "Report composition version count", "count",
        a_service=a_service or "", time_interval=time_interval or "",
    )


@router.get("/report/contribution")
async def get_report_contribution(
    request: Request,
    a_service: str = Query(None),
    time_interval: str = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside get_report_contribution")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        get_report_contribution_admin_ferroehr,
        "Report contribution", "report",
        a_service=a_service or "", time_interval=time_interval or "",
    )


@router.get("/report/contribution/count")
async def get_report_contribution_count(
    request: Request,
    a_service: str = Query(None),
    time_interval: str = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside get_report_contribution_count")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        get_report_contribution_count_admin_ferroehr,
        "Report contribution count", "count",
        a_service=a_service or "", time_interval=time_interval or "",
    )


@router.get("/report/versioned_composition/count")
async def get_report_versioned_composition_count(
    request: Request,
    a_service: str = Query(None),
    time_interval: str = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside get_report_versioned_composition_count")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        get_report_versioned_composition_count_admin_ferroehr,
        "Report versioned composition count", "count",
        a_service=a_service or "", time_interval=time_interval or "",
    )


# ---------------------------------------------------------------------------
# admin-marks: access delay
# ---------------------------------------------------------------------------
@router.get("/access-delay")
async def get_access_delay(
    request: Request,
    ehr_id: str = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside get_access_delay")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        get_access_delay_admin_ferroehr, "Get access delay", "mark",
        ehr_id=ehr_id or "",
    )


@router.post("/access-delay")
async def post_access_delay(
    request: Request,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside post_access_delay")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        post_access_delay_admin_ferroehr, "Set access delay", "mark",
        body=_body_of(data),
    )


@router.post("/access-delay/release")
async def post_access_delay_release(
    request: Request,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside post_access_delay_release")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        post_access_delay_release_admin_ferroehr, "Release access delay", "mark",
        body=_body_of(data),
    )


# ---------------------------------------------------------------------------
# admin-marks: access opt-out
# ---------------------------------------------------------------------------
@router.get("/access-opt-out")
async def get_access_opt_out(
    request: Request,
    ehr_id: str = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside get_access_opt_out")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        get_access_opt_out_admin_ferroehr, "Get access opt-out", "mark",
        ehr_id=ehr_id or "",
    )


@router.post("/access-opt-out")
async def post_access_opt_out(
    request: Request,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside post_access_opt_out")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        post_access_opt_out_admin_ferroehr, "Set access opt-out", "mark",
        body=_body_of(data),
    )


@router.post("/access-opt-out/reverse")
async def post_access_opt_out_reverse(
    request: Request,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside post_access_opt_out_reverse")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        post_access_opt_out_reverse_admin_ferroehr, "Reverse access opt-out", "mark",
        body=_body_of(data),
    )


# ---------------------------------------------------------------------------
# admin-marks: access restriction
# ---------------------------------------------------------------------------
@router.get("/access-restriction")
async def get_access_restriction(
    request: Request,
    ehr_id: str = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside get_access_restriction")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        get_access_restriction_admin_ferroehr, "Get access restriction", "mark",
        ehr_id=ehr_id or "",
    )


@router.post("/access-restriction")
async def post_access_restriction(
    request: Request,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside post_access_restriction")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        post_access_restriction_admin_ferroehr, "Set access restriction", "mark",
        body=_body_of(data),
    )


@router.post("/access-restriction/lift")
async def post_access_restriction_lift(
    request: Request,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside post_access_restriction_lift")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        post_access_restriction_lift_admin_ferroehr, "Lift access restriction", "mark",
        body=_body_of(data),
    )


# ---------------------------------------------------------------------------
# admin-marks: restriction
# ---------------------------------------------------------------------------
@router.get("/restriction")
async def get_restriction(
    request: Request,
    ehr_id: str = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside get_restriction")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        get_restriction_admin_ferroehr, "Get restriction", "mark",
        ehr_id=ehr_id or "",
    )


@router.post("/restriction")
async def post_restriction(
    request: Request,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside post_restriction")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        post_restriction_admin_ferroehr, "Set restriction", "mark",
        body=_body_of(data),
    )


@router.post("/restriction/lift")
async def post_restriction_lift(
    request: Request,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside post_restriction_lift")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        post_restriction_lift_admin_ferroehr, "Lift restriction", "mark",
        body=_body_of(data),
    )


# ---------------------------------------------------------------------------
# admin-marks: retention policy
# ---------------------------------------------------------------------------
@router.get("/retention/policy")
async def get_retention_policy(
    request: Request,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside get_retention_policy")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        get_retention_policy_admin_ferroehr, "Get retention policy", "mark",
    )


@router.put("/retention/policy")
async def put_retention_policy(
    request: Request,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside put_retention_policy")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        put_retention_policy_admin_ferroehr, "Set retention policy", "mark",
        body=_body_of(data),
    )


# ---------------------------------------------------------------------------
# admin-dump-load
# ---------------------------------------------------------------------------
@router.post("/dump")
async def post_dump(
    request: Request,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside post_dump")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        post_dump_admin_ferroehr, "Dump EHRs", "dump",
        body=_body_of(data),
    )


@router.post("/load")
async def post_load(
    request: Request,
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    get_logger(request).debug("inside post_load")
    _require_ferroehr(session)
    return await _process(
        request, redis_client, session,
        post_load_admin_ferroehr, "Load EHRs", "load",
        body=_body_of(data),
    )
