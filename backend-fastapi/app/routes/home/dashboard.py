from fastapi import APIRouter, HTTPException, Request, Depends
from app.dependencies.session_dependency import require_session as get_session_dep
from app.backend_ehrbase.dashboard.dashboard import get_dashboard_data_ehrbase
from app.backend_ferroehr.dashboard.dashboard import get_dashboard_data_ferroehr
from datetime import datetime, timezone
import re
from app.utils import get_logger, select_backend

router = APIRouter()

# EHRbase and FerroEHR answer /rest/status with different keys, so the
# dashboard reads the ones it knows through these labels: the server panel
# then shows the same rows on both platforms. Unknown keys are listed after.
_SERVER_INFO_FIELDS = (
    ("status", "Status"),
    ("server_version", "Server version"),
    ("ehrbase_version", "Server version"),
    ("app_version", "Server version"),
    ("app", "Application"),
    ("restapi_specs_version", "REST API spec"),
    ("openehr_rest_api_version", "REST API spec"),
    ("rest_version", "REST API spec"),
    ("conformance_profile", "Conformance"),
    ("deployment.profile", "Deployment profile"),
    ("service", "Service"),
    ("timestamp", "Last response"),
    ("encoding", "Encoding"),
)


def _flatten(payload, prefix=""):
    """{deployment: {profile: sandbox}} becomes {deployment.profile: sandbox}."""
    flat = {}
    if isinstance(payload, dict):
        for key, value in payload.items():
            name = f"{prefix}{key}" if not prefix else f"{prefix}.{key}"
            if isinstance(value, dict):
                flat.update(_flatten(value, name))
            else:
                flat[name] = value
    return flat


def _readable(value):
    """One printable line for any status value, never raw JSON."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    if isinstance(value, dict):
        return ", ".join(f"{key}: {item}" for key, item in value.items())
    return str(value)


def _label_of(key):
    return key.replace("_", " ").replace(".", " ").capitalize()


# ISO timestamps come back with nanoseconds and a Z: the panel shows them the
# way the log page does, without the noise
_TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")


def _format(key, value):
    text = _readable(value)
    if _TIMESTAMP_RE.match(text):
        text = re.sub(r"\.\d+", "", text.replace("T", " "))
        text = text.replace("Z", " UTC").strip()
    return text


# the two platforms the tool knows, written the way their own docs do
_PLATFORM_LABELS = {"ehrbase": "EHRbase", "ferroehr": "FerroEHR"}


def build_server_info(info, session):
    """Label/value rows for the dashboard server panel, same on both platforms."""
    if not isinstance(info, dict):
        return [], []
    flat = _flatten(info)
    # the login already told us the platform and the openEHR specification
    flat["platform"] = session.get("platform", "ehrbase")
    specs = session.get("restapi_specs_version", "")
    if specs:
        flat.setdefault("restapi_specs_version", specs)
    profile = session.get("conformance_profile", "")
    if profile:
        flat.setdefault("conformance_profile", profile)
    platform = flat.pop("platform", "ehrbase")
    platform = _PLATFORM_LABELS.get(str(platform), _readable(platform))
    rows = [{"label": "Platform", "value": platform}]
    used_labels = {"Platform"}
    for key, label in _SERVER_INFO_FIELDS:
        if key not in flat or label in used_labels:
            continue
        value = _format(key, flat.pop(key))
        if not value:
            continue
        rows.append({"label": label, "value": value})
        used_labels.add(label)
    details = [
        {"label": _label_of(key), "value": _format(key, value)}
        for key, value in flat.items()
        if _format(key, value)
    ]
    return rows, details


@router.get("")
async def get_dashboard_data(
    request: Request, session: dict = Depends(get_session_dep)
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_dashboard_data")

    try:
        url_base = session["url_base"]
        url_base_status = session["url_base_status"]
        url_base_management = session["url_base_management"]
        url_base_ext = session.get("url_base_ext", "")
        dashboard_data = await select_backend(
            session, get_dashboard_data_ehrbase, get_dashboard_data_ferroehr
        )(
            request,
            auth,
            url_base,
            url_base_status,
            url_base_management,
            url_base_ext,
        )
        # the panel is built from the status payload plus what login recorded
        info = dashboard_data.get("info")
        # fetching /rest/status is the ping itself: EHRbase answers with version
        # numbers only, so a parsed payload means the server is up right now and
        # the tool's own clock becomes the "last response" time
        if isinstance(info, dict) and info and info.get("status") != "Unavailable":
            info.setdefault("status", "UP")
            info.setdefault(
                "timestamp", datetime.now(timezone.utc).isoformat(timespec="seconds")
            )
        rows, details = build_server_info(info, session)
        dashboard_data["serverInfo"] = rows
        dashboard_data["serverDetails"] = details
        return {"dashboard_data": dashboard_data}

    except Exception as e:
        print(f"An exception occurred during get_dashboard_data: {e}")
        raise HTTPException(
            status_code=500, detail="Server error during get_dashboard_data"
        )
