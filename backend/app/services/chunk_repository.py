"""Persistence helpers for document_chunks (pgvector)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from app.db.require_db import require_supabase_client


def delete_chunks_for_document(document_id: UUID) -> int:
    client = require_supabase_client()
    existing = (
        client.table("document_chunks")
        .select("id")
        .eq("document_id", str(document_id))
        .execute()
        .data
        or []
    )
    if not existing:
        return 0
    client.table("document_chunks").delete().eq(
        "document_id",
        str(document_id),
    ).execute()
    return len(existing)


def insert_chunks(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not rows:
        return []
    client = require_supabase_client()
    # pgvector accepts float arrays via PostgREST in most setups.
    created = client.table("document_chunks").insert(rows).execute()
    return created.data or []


def match_semantic(
    *,
    query_embedding: list[float],
    project_id: UUID,
    owner_id: UUID,
    match_count: int = 20,
    document_id: UUID | None = None,
    current_only: bool = True,
) -> list[dict[str, Any]]:
    client = require_supabase_client()
    params: dict[str, Any] = {
        "query_embedding": query_embedding,
        "match_project_id": str(project_id),
        "match_owner_id": str(owner_id),
        "match_count": match_count,
        "filter_document_id": str(document_id) if document_id else None,
        "current_only": current_only,
    }
    result = client.rpc("match_document_chunks", params).execute()
    return result.data or []


def match_keyword(
    *,
    query_text: str,
    project_id: UUID,
    owner_id: UUID,
    match_count: int = 20,
    document_id: UUID | None = None,
    current_only: bool = True,
) -> list[dict[str, Any]]:
    client = require_supabase_client()
    params: dict[str, Any] = {
        "query_text": query_text,
        "match_project_id": str(project_id),
        "match_owner_id": str(owner_id),
        "match_count": match_count,
        "filter_document_id": str(document_id) if document_id else None,
        "current_only": current_only,
    }
    result = client.rpc("keyword_document_chunks", params).execute()
    return result.data or []


def count_chunks_for_document(document_id: UUID) -> int:
    client = require_supabase_client()
    rows = (
        client.table("document_chunks")
        .select("id")
        .eq("document_id", str(document_id))
        .execute()
        .data
        or []
    )
    return len(rows)
