from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.db.supabase import check_database_connectivity, supabase_is_configured
from app.pipelines.chat_llm import chat_provider_status
from app.pipelines.embed import openai_configured

router = APIRouter(tags=["health"])


def _health_payload() -> dict[str, object]:
    settings = get_settings()
    db = check_database_connectivity()
    configured = supabase_is_configured(settings)
    reachable = bool(db.get("reachable"))
    if configured and not reachable:
        status = "degraded"
    else:
        status = "ok"

    return {
        "status": status,
        "service": settings.app_name,
        "environment": settings.app_env,
        "supabase": {
            "configured": configured,
            # Asymmetric (ES256) JWTs need project URL/JWKS; legacy HS256 needs secret.
            "jwt_configured": bool(
                settings.supabase_url or settings.supabase_jwt_secret
            ),
            "database": db,
        },
        "llm": {
            "chat": chat_provider_status(),
            "embeddings": {
                "openai_configured": openai_configured(),
            },
        },
        "cors_origins_configured": len(settings.cors_origin_list) > 0,
        "api_docs_enabled": settings.api_docs_enabled,
    }


@router.get("/health")
def health_check() -> dict[str, object]:
    """Liveness: process is up. Always HTTP 200 for Render probes."""
    return _health_payload()


@router.get("/health/ready")
def readiness_check() -> JSONResponse:
    """Readiness: required dependencies available."""
    payload = _health_payload()
    settings = get_settings()
    db = payload["supabase"]["database"]  # type: ignore[index]
    configured = bool(payload["supabase"]["configured"])  # type: ignore[index]
    reachable = bool(db.get("reachable"))  # type: ignore[union-attr]
    cors_ok = bool(payload["cors_origins_configured"]) or settings.is_dev_environment

    ready = True
    reasons: list[str] = []
    if configured and not reachable:
        ready = False
        reasons.append("database_unreachable")
    if not cors_ok:
        ready = False
        reasons.append("cors_origins_empty")

    payload = {
        **payload,
        "ready": ready,
        "reasons": reasons,
    }
    return JSONResponse(
        status_code=200 if ready else 503,
        content=payload,
    )
