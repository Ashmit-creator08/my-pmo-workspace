import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.copilot import router as copilot_router
from app.api.dashboard import router as dashboard_router
from app.api.documents import router as documents_router
from app.api.extractions import router as extractions_router
from app.api.health import router as health_router
from app.api.invoices import router as invoices_router
from app.api.knowledge import router as knowledge_router
from app.api.me import router as me_router
from app.api.milestones import router as milestones_router
from app.api.pos import router as pos_router
from app.api.process import router as process_router
from app.api.projects import router as projects_router
from app.api.raid import router as raid_router
from app.api.reports import router as reports_router
from app.api.tasks import router as tasks_router
from app.core.config import LOCALHOST_ORIGIN_REGEX, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestIdMiddleware

logger = logging.getLogger(__name__)


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    try:
        from app.pipelines.embed import warm_local_embedder

        warm_local_embedder()
    except Exception:  # noqa: BLE001
        logger.exception("local_embedder_warmup_failed")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    docs_url = "/docs" if settings.api_docs_enabled else None
    redoc_url = "/redoc" if settings.api_docs_enabled else None
    openapi_url = "/openapi.json" if settings.api_docs_enabled else None

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
        lifespan=_lifespan,
    )

    register_exception_handlers(app)
    app.add_middleware(RequestIdMiddleware)

    origins = settings.cors_origin_list
    if not settings.is_dev_environment and not origins:
        logger.error(
            "CORS_ORIGINS is empty in %s — browser clients will be blocked. "
            "Set CORS_ORIGINS to your Vercel HTTPS origin(s).",
            settings.app_env,
        )

    cors_kwargs: dict = {
        "allow_origins": origins,
        "allow_credentials": True,
        "allow_methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        "allow_headers": [
            "Authorization",
            "Content-Type",
            "Accept",
            "Origin",
            "X-Request-ID",
            "X-Requested-With",
        ],
    }
    # Development only: accept any localhost/127.0.0.1 port so Vite fallback ports work.
    if settings.is_dev_environment:
        cors_kwargs["allow_origin_regex"] = LOCALHOST_ORIGIN_REGEX

    app.add_middleware(CORSMiddleware, **cors_kwargs)

    app.include_router(health_router, prefix=settings.api_prefix)
    app.include_router(me_router, prefix=settings.api_prefix)
    app.include_router(projects_router, prefix=settings.api_prefix)
    app.include_router(tasks_router, prefix=settings.api_prefix)
    app.include_router(raid_router, prefix=settings.api_prefix)
    app.include_router(milestones_router, prefix=settings.api_prefix)
    app.include_router(process_router, prefix=settings.api_prefix)
    app.include_router(pos_router, prefix=settings.api_prefix)
    app.include_router(invoices_router, prefix=settings.api_prefix)
    app.include_router(documents_router, prefix=settings.api_prefix)
    app.include_router(extractions_router, prefix=settings.api_prefix)
    app.include_router(knowledge_router, prefix=settings.api_prefix)
    app.include_router(copilot_router, prefix=settings.api_prefix)
    app.include_router(reports_router, prefix=settings.api_prefix)
    app.include_router(dashboard_router, prefix=settings.api_prefix)

    @app.get("/")
    def root() -> dict[str, str]:
        payload = {
            "message": "My PMO Workspace API",
            "health": f"{settings.api_prefix}/health",
            "ready": f"{settings.api_prefix}/health/ready",
            "me": f"{settings.api_prefix}/me",
        }
        if settings.api_docs_enabled:
            payload["docs"] = "/docs"
        return payload

    return app


app = create_app()
