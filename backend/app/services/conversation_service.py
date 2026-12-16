"""Persist Copilot conversations (Supabase)."""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.db.require_db import require_supabase_client
from app.models.copilot import (
    CopilotConversationOut,
    CopilotMessageOut,
    CopilotSource,
    CreateConversationRequest,
    ProposedAction,
)
from app.services import project_service
from app.services.serialization import now_iso, serialize_payload

CONV_COLUMNS = (
    "id, owner_id, project_id, title, scope, created_at, updated_at"
)
MSG_COLUMNS = (
    "id, conversation_id, owner_id, role, content, intent, sources, "
    "missing_information, proposed_actions, created_at"
)


def _to_conversation(row: dict[str, Any]) -> CopilotConversationOut:
    return CopilotConversationOut.model_validate(row)


def _to_message(row: dict[str, Any]) -> CopilotMessageOut:
    return CopilotMessageOut.model_validate(row)


def create_conversation(
    user: AuthenticatedUser,
    payload: CreateConversationRequest,
) -> CopilotConversationOut:
    if payload.project_id is not None:
        project_service.assert_project_owned(user, payload.project_id)

    client = require_supabase_client()
    now = now_iso()
    row = {
        "id": str(uuid4()),
        "owner_id": str(user.id),
        "project_id": str(payload.project_id) if payload.project_id else None,
        "title": payload.title or "New conversation",
        "scope": payload.scope.value,
        "created_at": now,
        "updated_at": now,
    }
    created = client.table("copilot_conversations").insert(row).execute()
    if not created.data:
        raise AppError(
            "conversation_create_failed",
            "Failed to create conversation",
            status_code=500,
        )
    return _to_conversation(created.data[0])


def list_conversations(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
) -> list[CopilotConversationOut]:
    client = require_supabase_client()
    builder = (
        client.table("copilot_conversations")
        .select(CONV_COLUMNS)
        .eq("owner_id", str(user.id))
        .order("updated_at", desc=True)
    )
    if project_id is not None:
        project_service.assert_project_owned(user, project_id)
        builder = builder.eq("project_id", str(project_id))
    rows = builder.execute().data or []
    return [_to_conversation(row) for row in rows]


def get_conversation(
    user: AuthenticatedUser,
    conversation_id: UUID,
) -> CopilotConversationOut:
    client = require_supabase_client()
    rows = (
        client.table("copilot_conversations")
        .select(CONV_COLUMNS)
        .eq("id", str(conversation_id))
        .eq("owner_id", str(user.id))
        .limit(1)
        .execute()
        .data
        or []
    )
    if not rows:
        raise AppError(
            "conversation_not_found",
            "Conversation not found",
            status_code=404,
        )
    return _to_conversation(rows[0])


def list_messages(
    user: AuthenticatedUser,
    conversation_id: UUID,
) -> list[CopilotMessageOut]:
    get_conversation(user, conversation_id)
    client = require_supabase_client()
    rows = (
        client.table("copilot_messages")
        .select(MSG_COLUMNS)
        .eq("conversation_id", str(conversation_id))
        .eq("owner_id", str(user.id))
        .order("created_at", desc=False)
        .execute()
        .data
        or []
    )
    return [_to_message(row) for row in rows]


def add_message(
    user: AuthenticatedUser,
    *,
    conversation_id: UUID,
    role: str,
    content: str,
    intent: str | None = None,
    sources: list[CopilotSource] | None = None,
    missing_information: list[str] | None = None,
    proposed_actions: list[ProposedAction] | None = None,
) -> CopilotMessageOut:
    get_conversation(user, conversation_id)
    client = require_supabase_client()
    row = serialize_payload(
        {
            "id": str(uuid4()),
            "conversation_id": str(conversation_id),
            "owner_id": str(user.id),
            "role": role,
            "content": content,
            "intent": intent,
            "sources": [s.model_dump(mode="json") for s in (sources or [])],
            "missing_information": missing_information or [],
            "proposed_actions": [
                a.model_dump(mode="json") for a in (proposed_actions or [])
            ],
            "created_at": now_iso(),
        },
    )
    created = client.table("copilot_messages").insert(row).execute()
    if not created.data:
        raise AppError(
            "message_create_failed",
            "Failed to store message",
            status_code=500,
        )
    client.table("copilot_conversations").update(
        {"updated_at": now_iso()},
    ).eq("id", str(conversation_id)).execute()
    return _to_message(created.data[0])
