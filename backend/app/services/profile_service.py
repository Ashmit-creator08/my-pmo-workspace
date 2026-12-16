from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.db.supabase import check_database_connectivity, get_supabase_client
from app.models.schemas import (
    MeResponse,
    ProfileOut,
    UserSettingsOut,
    UserSettingsUpdate,
)


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _default_profile(user: AuthenticatedUser) -> ProfileOut:
    return ProfileOut(
        id=user.id,
        email=user.email,
        display_name=user.email.split("@")[0] if user.email else "User",
    )


def _default_settings(user_id: UUID) -> UserSettingsOut:
    return UserSettingsOut(user_id=user_id)


def get_me(user: AuthenticatedUser) -> MeResponse:
    db_status = check_database_connectivity()
    if not db_status["reachable"]:
        return MeResponse(
            user=_default_profile(user),
            settings=_default_settings(user.id),
            database=db_status,
        )

    client = get_supabase_client()
    profile_rows = (
        client.table("profiles")
        .select("id, email, display_name, created_at, updated_at")
        .eq("id", str(user.id))
        .limit(1)
        .execute()
    )
    settings_rows = (
        client.table("user_settings")
        .select("user_id, timezone, currency, date_format, created_at, updated_at")
        .eq("user_id", str(user.id))
        .limit(1)
        .execute()
    )

    profile_data = profile_rows.data[0] if profile_rows.data else None
    if not profile_data:
        profile_data = _ensure_profile(user)

    settings_data = settings_rows.data[0] if settings_rows.data else None
    if not settings_data:
        settings_data = _ensure_settings(user.id)

    return MeResponse(
        user=ProfileOut.model_validate(profile_data),
        settings=UserSettingsOut.model_validate(settings_data),
        database=db_status,
    )


def update_settings(user: AuthenticatedUser, payload: UserSettingsUpdate) -> MeResponse:
    db_status = check_database_connectivity()
    if not db_status["reachable"]:
        raise AppError(
            "supabase_unavailable",
            "Cannot update settings until Supabase is configured and reachable",
            status_code=503,
            details=db_status,
        )

    client = get_supabase_client()
    _ensure_profile(user)
    _ensure_settings(user.id)

    if payload.display_name is not None:
        client.table("profiles").update(
            {
                "display_name": payload.display_name,
                "updated_at": _now_iso(),
            },
        ).eq("id", str(user.id)).execute()

    settings_patch: dict[str, Any] = {"updated_at": _now_iso()}
    if payload.timezone is not None:
        settings_patch["timezone"] = payload.timezone
    if payload.currency is not None:
        settings_patch["currency"] = payload.currency.upper()
    if payload.date_format is not None:
        settings_patch["date_format"] = payload.date_format

    if len(settings_patch) > 1:
        client.table("user_settings").update(settings_patch).eq(
            "user_id",
            str(user.id),
        ).execute()

    return get_me(user)


def _ensure_profile(user: AuthenticatedUser) -> dict[str, Any]:
    client = get_supabase_client()
    existing = (
        client.table("profiles")
        .select("id, email, display_name, created_at, updated_at")
        .eq("id", str(user.id))
        .limit(1)
        .execute()
    )
    if existing.data:
        return existing.data[0]

    row = {
        "id": str(user.id),
        "email": user.email,
        "display_name": user.email.split("@")[0] if user.email else "User",
        "created_at": _now_iso(),
        "updated_at": _now_iso(),
    }
    created = client.table("profiles").insert(row).execute()
    if not created.data:
        raise AppError(
            "profile_create_failed",
            "Failed to create profile row",
            status_code=500,
        )
    return created.data[0]


def _ensure_settings(user_id: UUID) -> dict[str, Any]:
    client = get_supabase_client()
    existing = (
        client.table("user_settings")
        .select("user_id, timezone, currency, date_format, created_at, updated_at")
        .eq("user_id", str(user_id))
        .limit(1)
        .execute()
    )
    if existing.data:
        return existing.data[0]

    row = {
        "user_id": str(user_id),
        "timezone": "UTC",
        "currency": "USD",
        "date_format": "YYYY-MM-DD",
        "created_at": _now_iso(),
        "updated_at": _now_iso(),
    }
    created = client.table("user_settings").insert(row).execute()
    if not created.data:
        raise AppError(
            "settings_create_failed",
            "Failed to create user settings row",
            status_code=500,
        )
    return created.data[0]
