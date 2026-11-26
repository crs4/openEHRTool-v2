from fastapi import APIRouter, HTTPException, Request, Depends
from app.dependencies.session_dependency import require_session as get_session_dep
from app.backend_ehrbase.dashboard.dashboard import get_dashboard_data_ehrbase
import httpx
from app.utils import get_logger

router = APIRouter()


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
        metrics, barData, pieData, info = await get_dashboard_data_ehrbase(
            request, auth, url_base, url_base_status, url_base_management
        )
        return {
            "dashboard_data": {
                "metrics": metrics,
                "barData": barData,
                "pieData": pieData,
                "info": info,
            }
        }

    except Exception as e:
        print(f"An exception occurred during get_dashboard_data: {e}")
        raise HTTPException(
            status_code=500, detail="Server error during get_dashboard_data"
        )
