from fastapi import HTTPException, Request
from app.utils import get_logger


async def put_contribution_admin_ferroehr(
    request: Request,
    auth: str,
    url_base_admin: str,
    contributionid: str,
    ehrid: str,
    contribution: str,
    format: str,
):
    logger = get_logger(request)
    logger.debug("inside put_contribution_admin_ferroehr")
    # FerroEHR contributions are immutable: there is no admin update route
    raise HTTPException(
        status_code=400,
        detail="Contribution update is not supported on FerroEHR",
    )
