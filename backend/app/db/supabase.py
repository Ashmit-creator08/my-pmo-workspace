from functools import lru_cache
from typing import Any

from supabase import Client, create_client

from app.core.config import Settings, get_settings
from app.core.errors import AppError


def supabase_is_configured(settings: Settings | None = None) -> bool:
    cfg = settings or get_settings()
    return bool(cfg.supabase_url and cfg.supabase_service_role_key)


@lru_cache
def get_supabase_client() -> Client:
    settings = get_settings()
    if not supabase_is_configured(settings):
        raise AppError(
            "supabase_not_configured",
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set",
            status_code=503,
        )
    return create_client(settings.supabase_url, settings.supabase_service_role_key)


def check_database_connectivity() -> dict[str, Any]:
    """Best-effort connectivity probe against profiles (service role)."""
    settings = get_settings()
    if not supabase_is_configured(settings):
        return {
            "configured": False,
            "reachable": False,
            "message": "Supabase service credentials are not configured",
        }

    try:
        client = get_supabase_client()
        client.table("profiles").select("id").limit(1).execute()
        return {
            "configured": True,
            "reachable": True,
            "message": "Supabase database reachable",
        }
    except Exception as exc:  # noqa: BLE001 - surface connectivity status
        return {
            "configured": True,
            "reachable": False,
            "message": f"Supabase connectivity check failed: {exc}",
        }
