"""Project-scoped hybrid retrieval with citations."""

from __future__ import annotations

import math
import re
from uuid import UUID

from app.core.security import AuthenticatedUser
from app.models.knowledge import (
    Citation,
    KnowledgeHit,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
)
from app.pipelines.embed import embed_text, embeddings_available
from app.services import chunk_repository, project_service

_PREVIEW_LIMIT = 280


def _preview(text: str) -> str:
    flat = " ".join((text or "").split())
    if len(flat) <= _PREVIEW_LIMIT:
        return flat
    return flat[: _PREVIEW_LIMIT - 1] + "…"


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def _rrf_fuse(
    semantic: list[dict],
    keyword: list[dict],
    *,
    k_const: int = 60,
) -> list[tuple[dict, float, str]]:
    scores: dict[str, float] = {}
    rows: dict[str, dict] = {}
    types: dict[str, set[str]] = {}

    for rank, row in enumerate(semantic):
        cid = str(row["id"])
        rows[cid] = row
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k_const + rank + 1)
        types.setdefault(cid, set()).add("semantic")

    for rank, row in enumerate(keyword):
        cid = str(row["id"])
        rows[cid] = row
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k_const + rank + 1)
        types.setdefault(cid, set()).add("keyword")

    fused: list[tuple[dict, float, str]] = []
    for cid, score in scores.items():
        kinds = types.get(cid, set())
        if "semantic" in kinds and "keyword" in kinds:
            match_type = "hybrid"
        elif "keyword" in kinds:
            match_type = "keyword"
        else:
            match_type = "semantic"
        fused.append((rows[cid], score, match_type))
    fused.sort(key=lambda item: item[1], reverse=True)
    return fused


def retrieve(
    user: AuthenticatedUser,
    request: KnowledgeSearchRequest,
    *,
    allow_mock_embeddings: bool = False,
    pool: int = 20,
) -> KnowledgeSearchResponse:
    """
    Hybrid semantic + keyword retrieval.
    Always filters by project_id and owner_id. Default: current documents only.
    """
    project_service.assert_project_owned(user, request.project_id)
    query = request.query.strip()
    if not query:
        return KnowledgeSearchResponse(
            project_id=request.project_id,
            query=request.query,
            hits=[],
            total=0,
            evidence_found=False,
            message="Query is empty",
        )

    # Without a live embedder (and without explicit mock), skip semantic embed
    # so search does not 500 — keyword retrieval still runs (ISS-004 / IMP-003).
    can_embed = allow_mock_embeddings or embeddings_available()
    semantic_rows: list[dict] = []
    if can_embed:
        embedding = embed_text(
            query,
            allow_mock=allow_mock_embeddings,
            is_query=True,
        )
        semantic_rows = chunk_repository.match_semantic(
            query_embedding=embedding.vector,
            project_id=request.project_id,
            owner_id=user.id,
            match_count=pool,
            document_id=request.document_id,
            current_only=request.current_only,
        )
    keyword_rows = chunk_repository.match_keyword(
        query_text=query,
        project_id=request.project_id,
        owner_id=user.id,
        match_count=pool,
        document_id=request.document_id,
        current_only=request.current_only,
    )

    fused = _rrf_fuse(semantic_rows, keyword_rows)[: request.k]
    hits: list[KnowledgeHit] = []
    for row, score, match_type in fused:
        # Hard isolation guard — never trust RPC alone.
        if str(row.get("project_id")) != str(request.project_id):
            continue
        if str(row.get("owner_id")) != str(user.id):
            continue
        doc_id = UUID(str(row["document_id"]))
        chunk_id = UUID(str(row["id"]))
        filename = row.get("original_filename") or "document"
        locator = row.get("locator") or "section:unknown"
        citation = Citation(
            document_id=doc_id,
            filename=filename,
            category=row.get("category"),
            locator=locator,
            chunk_id=chunk_id,
            chunk_index=int(row.get("chunk_index") or 0),
            project_id=UUID(str(row["project_id"])),
        )
        hits.append(
            KnowledgeHit(
                chunk_id=chunk_id,
                document_id=doc_id,
                project_id=UUID(str(row["project_id"])),
                chunk_index=int(row.get("chunk_index") or 0),
                content_preview=_preview(str(row.get("content") or "")),
                score=round(float(score), 6),
                match_type=match_type,
                citation=citation,
            ),
        )

    evidence = len(hits) > 0
    if evidence:
        message = None
    elif not can_embed:
        message = (
            "No matching passages found. Semantic search is unavailable "
            "because no embedding provider is configured; only keyword "
            "matches are considered."
        )
    else:
        message = (
            "No matching passages found in indexed documents for this project."
        )
    return KnowledgeSearchResponse(
        project_id=request.project_id,
        query=query,
        hits=hits,
        total=len(hits),
        evidence_found=evidence,
        message=message,
    )


def memory_match_semantic(
    chunks: list[dict],
    *,
    query_embedding: list[float],
    project_id: UUID,
    owner_id: UUID,
    match_count: int = 20,
    document_id: UUID | None = None,
    current_only: bool = True,
) -> list[dict]:
    """In-process semantic search used by unit tests (no pgvector required)."""
    scored: list[tuple[float, dict]] = []
    for row in chunks:
        if str(row["project_id"]) != str(project_id):
            continue
        if str(row["owner_id"]) != str(owner_id):
            continue
        if document_id and str(row["document_id"]) != str(document_id):
            continue
        if current_only and not row.get("is_current", True):
            continue
        vector = row.get("embedding") or []
        sim = _cosine(query_embedding, vector)
        scored.append((sim, {**row, "similarity": sim}))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [row for _, row in scored[:match_count]]


def memory_match_keyword(
    chunks: list[dict],
    *,
    query_text: str,
    project_id: UUID,
    owner_id: UUID,
    match_count: int = 20,
    document_id: UUID | None = None,
    current_only: bool = True,
) -> list[dict]:
    """In-process keyword search used by unit tests."""
    tokens = [t for t in re.split(r"\s+", query_text.strip()) if t]
    pattern = re.compile(re.escape(query_text), re.IGNORECASE) if query_text else None
    scored: list[tuple[float, dict]] = []
    for row in chunks:
        if str(row["project_id"]) != str(project_id):
            continue
        if str(row["owner_id"]) != str(owner_id):
            continue
        if document_id and str(row["document_id"]) != str(document_id):
            continue
        if current_only and not row.get("is_current", True):
            continue
        content = str(row.get("content") or "")
        rank = 0.0
        if pattern and pattern.search(content):
            rank += 2.0
        for token in tokens:
            if re.search(re.escape(token), content, re.IGNORECASE):
                rank += 1.0
        if rank > 0:
            scored.append((rank, {**row, "rank": rank}))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [row for _, row in scored[:match_count]]
