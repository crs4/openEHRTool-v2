from fastapi import FastAPI
from app.config import (
    get_config,
    get_cors_origins,
    get_http_timeout_seconds,
    get_secret_key,
)
from app.backend_ehrbase import close_http_client, init_http_client
from app.backend_redis.myredis import create_redis_client
from fastapi.middleware.cors import CORSMiddleware
import logging
import os
from app.routes.auth.login import router as auth_router
from app.routes.home.dashboard import router as dashboard_router
from app.routes.sidebar.rsidebar.info import router as rsidebar_router
from app.routes.ehr.ehr import router as ehr_router
from app.routes.template.template import router as template_router
from app.routes.composition.composition import router as composition_router
from app.routes.contribution.contribution import router as contribution_router
from app.routes.query.query import router as query_router
from app.routes.demographic.demographic import router as demographic_router
from app.routes.archetype.archetype import router as archetype_router
from app.routes.form.form import router as form_router
from app.routes.terminology.terminology import router as terminology_router
from app.routes.message.message import router as message_router
from app.routes.admin.admin import router as admin_router
from app.routes.admin.extensions import router as admin_extensions_router
from app.routes.log.log import router as log_router


async def lifespan(app: FastAPI):
    # Initialize the shared HTTP client (connection pooling for all EHRBase calls)
    client = init_http_client(timeout=get_http_timeout_seconds())
    app.state.httpx_client = client

    yield  # This keeps the app running until shutdown

    # Properly close the HTTP client on shutdown
    await close_http_client()


def create_app():
    # Initialize FastAPI app
    app = FastAPI(lifespan=lifespan)

    # Enable CORS for the configured frontend origins
    cors_origins = get_cors_origins()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],  # Allow all methods
        allow_headers=["*"],  # Allow all headers
    )

    # Configure logging
    logging.basicConfig(level=logging.DEBUG)
    logger = logging.getLogger("my_logger")
    app.state.logger = logger
    logger.debug("created app and added logger")
    # A frontend origin missing here shows up in the browser as an unreachable
    # backend, so make the effective list easy to find in the logs.
    logger.info(f"CORS allowed origins: {', '.join(cors_origins)}")

    # Add configuration to FastAPI's state
    # nodename, hostname, port, redishostname, redisport = get_config()
    nodename, redishostname, redisport = get_config()
    app.state.nodename = nodename
    # app.state.hostname = hostname
    # app.state.port = port
    app.state.redishostname = redishostname
    app.state.redisport = redisport
    app.state.http_timeout_seconds = get_http_timeout_seconds()

    # Add Redis client to FastAPI's state
    app.state.secret_key = get_secret_key()
    app.state.redis_client = create_redis_client(
        app.state.redishostname, app.state.redisport
    )

    # Load routes
    app.include_router(auth_router, prefix="/auth", tags=["auth"])
    app.include_router(dashboard_router, prefix="/dashboard", tags=["dashboard"])
    app.include_router(rsidebar_router, prefix="/rsidebar", tags=["rsidebar"])
    app.include_router(ehr_router, prefix="/ehr", tags=["ehr"])
    app.include_router(template_router, prefix="/template", tags=["template"])
    app.include_router(composition_router, prefix="/composition", tags=["composition"])
    app.include_router(
        contribution_router, prefix="/contribution", tags=["contribution"]
    )
    app.include_router(query_router, prefix="/query", tags=["query"])
    app.include_router(
        demographic_router, prefix="/demographic", tags=["demographic"]
    )
    app.include_router(archetype_router, prefix="/archetype", tags=["archetype"])
    app.include_router(form_router, prefix="/form", tags=["form"])
    app.include_router(
        terminology_router, prefix="/terminology", tags=["terminology"]
    )
    app.include_router(message_router, prefix="/message", tags=["message"])
    app.include_router(admin_router, prefix="/admin", tags=["admin"])
    app.include_router(
        admin_extensions_router, prefix="/admin", tags=["admin-extensions"]
    )
    app.include_router(log_router, prefix="/log", tags=["log"])

    return app
