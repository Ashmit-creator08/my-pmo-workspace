"""Phase 8 Knowledge Hub / RAG tests (in-memory chunk store; no live Supabase)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.main import app
from app.models.documents import (
    DocumentCategory,
    DocumentOut,
    ProcessingStatus,
    SourceKind,
)
from app.models.knowledge import IndexingStatus, KnowledgeSearchRequest
from app.models.project import ProjectHealth, ProjectOut, ProjectStatus
from app.pipelines.chunking import chunk_text
from app.pipelines.embed import mock_embedding
from app.services import (
    chunk_repository,
    document_service,
    indexing_service,
    project_service,
    rag_service,
)

client = TestClient(app)
TEST_SECRET = "phase8-test-jwt-secret"
SAMPLES = Path(__file__).parent / "fixtures" / "samples"
ALPHA_SECRET = "ALPHA-ONLY-SECRET-PHRASE-ZX9"


@pytest.fixture(autouse=True)
def configure_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_JWT_SECRET", TEST_SECRET)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _auth(user_id: UUID) -> dict[str, str]:
    now = datetime.now(UTC)
    return {
        "Authorization": (
            "Bearer "
            + jwt.encode(
                {
                    "sub": str(user_id),
                    "email": "owner@example.com",
                    "role": "authenticated",
                    "aud": "authenticated",
                    "iat": now,
                    "exp": now.timestamp() + 3600,
                },
                TEST_SECRET,
                algorithm="HS256",
            )
        )
    }


def _user(user_id: UUID, email: str = "a@example.com") -> AuthenticatedUser:
    return AuthenticatedUser(
        id=user_id,
        email=email,
        role="authenticated",
        raw_claims={"sub": str(user_id)},
    )


@pytest.fixture
def rag_store(monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    projects: dict[str, ProjectOut] = {}
    documents: dict[str, DocumentOut] = {}
    chunks: list[dict] = []

    def list_projects(
        user: AuthenticatedUser,
        *,
        query: str | None = None,
        status: str | None = None,
        health: str | None = None,
        include_archived: bool = False,
    ) -> list[ProjectOut]:
        return [p for p in projects.values() if p.owner_id == user.id]

    def assert_project_owned(
        user: AuthenticatedUser,
        project_id: UUID,
    ) -> ProjectOut:
        project = projects.get(str(project_id))
        if project is None or project.owner_id != user.id:
            raise AppError("project_not_found", "Project not found", status_code=404)
        return project

    def get_document(user: AuthenticatedUser, document_id: UUID) -> DocumentOut:
        doc = documents.get(str(document_id))
        if doc is None or doc.owner_id != user.id:
            raise AppError("document_not_found", "Document not found", status_code=404)
        assert_project_owned(user, doc.project_id)
        return doc

    def list_documents(
        user: AuthenticatedUser,
        *,
        project_id: UUID | None = None,
        status: str | None = None,
        category: str | None = None,
    ) -> list[DocumentOut]:
        items = [d for d in documents.values() if d.owner_id == user.id]
        if project_id is not None:
            assert_project_owned(user, project_id)
            items = [d for d in items if d.project_id == project_id]
        return items

    def set_indexing_state(
        user: AuthenticatedUser,
        document_id: UUID,
        *,
        indexing_status: str,
        indexing_error: str | None = None,
        indexed_chunk_count: int | None = None,
        set_indexed_at: bool = False,
    ) -> DocumentOut:
        doc = get_document(user, document_id)
        patch: dict = {
            "indexing_status": indexing_status,
            "indexing_error": indexing_error,
        }
        if indexed_chunk_count is not None:
            patch["indexed_chunk_count"] = indexed_chunk_count
        if set_indexed_at:
            patch["indexed_at"] = datetime.now(UTC)
        updated = doc.model_copy(update=patch)
        documents[str(document_id)] = updated
        return updated

    def mark_document_not_current(
        user: AuthenticatedUser,
        document_id: UUID,
    ) -> DocumentOut:
        doc = get_document(user, document_id)
        updated = doc.model_copy(update={"is_current": False})
        documents[str(document_id)] = updated
        # Keep chunks but mark not current for retrieval filter
        for row in chunks:
            if row["document_id"] == str(document_id):
                row["is_current"] = False
        return updated

    def set_supersedes(
        user: AuthenticatedUser,
        document_id: UUID,
        *,
        supersedes_id: UUID,
    ) -> DocumentOut:
        doc = get_document(user, document_id)
        updated = doc.model_copy(
            update={"supersedes_id": supersedes_id, "is_current": True},
        )
        documents[str(document_id)] = updated
        return updated

    def delete_chunks_for_document(document_id: UUID) -> int:
        before = len(chunks)
        chunks[:] = [c for c in chunks if c["document_id"] != str(document_id)]
        return before - len(chunks)

    def insert_chunks(rows: list[dict]) -> list[dict]:
        for row in rows:
            doc = documents.get(str(row["document_id"]))
            enriched = {
                **row,
                "original_filename": doc.original_filename if doc else "doc.txt",
                "is_current": doc.is_current if doc else True,
            }
            chunks.append(enriched)
        return rows

    def match_semantic(
        *,
        query_embedding: list[float],
        project_id: UUID,
        owner_id: UUID,
        match_count: int = 20,
        document_id: UUID | None = None,
        current_only: bool = True,
    ) -> list[dict]:
        return rag_service.memory_match_semantic(
            chunks,
            query_embedding=query_embedding,
            project_id=project_id,
            owner_id=owner_id,
            match_count=match_count,
            document_id=document_id,
            current_only=current_only,
        )

    def match_keyword(
        *,
        query_text: str,
        project_id: UUID,
        owner_id: UUID,
        match_count: int = 20,
        document_id: UUID | None = None,
        current_only: bool = True,
    ) -> list[dict]:
        return rag_service.memory_match_keyword(
            chunks,
            query_text=query_text,
            project_id=project_id,
            owner_id=owner_id,
            match_count=match_count,
            document_id=document_id,
            current_only=current_only,
        )

    monkeypatch.setattr(project_service, "list_projects", list_projects)
    monkeypatch.setattr(project_service, "assert_project_owned", assert_project_owned)
    monkeypatch.setattr(document_service, "get_document", get_document)
    monkeypatch.setattr(document_service, "list_documents", list_documents)
    monkeypatch.setattr(document_service, "set_indexing_state", set_indexing_state)
    monkeypatch.setattr(
        document_service,
        "mark_document_not_current",
        mark_document_not_current,
    )
    monkeypatch.setattr(document_service, "set_supersedes", set_supersedes)
    monkeypatch.setattr(
        chunk_repository,
        "delete_chunks_for_document",
        delete_chunks_for_document,
    )
    monkeypatch.setattr(chunk_repository, "insert_chunks", insert_chunks)
    monkeypatch.setattr(chunk_repository, "match_semantic", match_semantic)
    monkeypatch.setattr(chunk_repository, "match_keyword", match_keyword)

    store = {
        "projects": projects,
        "documents": documents,
        "chunks": chunks,
    }
    return store


def _add_project(
    store: dict,
    user_id: UUID,
    name: str,
) -> ProjectOut:
    project = ProjectOut(
        id=uuid4(),
        owner_id=user_id,
        name=name,
        client="Client",
        status=ProjectStatus.ACTIVE,
        health=ProjectHealth.GREEN,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    store["projects"][str(project.id)] = project  # type: ignore[index]
    return project


def _add_document(
    store: dict,
    *,
    user_id: UUID,
    project_id: UUID,
    filename: str,
    text: str,
    category: DocumentCategory = DocumentCategory.SOW_CONTRACT,
    is_current: bool = True,
) -> DocumentOut:
    doc = DocumentOut(
        id=uuid4(),
        owner_id=user_id,
        project_id=project_id,
        category=category,
        original_filename=filename,
        content_type="text/plain",
        file_extension="txt",
        byte_size=len(text.encode("utf-8")),
        storage_bucket="project-documents",
        storage_path=f"{user_id}/{project_id}/{filename}",
        source_kind=SourceKind.UPLOAD,
        processing_status=ProcessingStatus.READY,
        extracted_text=text,
        is_current=is_current,
        indexing_status=IndexingStatus.NOT_STARTED.value,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    store["documents"][str(doc.id)] = doc  # type: ignore[index]
    return doc


def test_index_and_search_go_live_rag01(rag_store: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(rag_store, user_id, "Alpha")
    text = (SAMPLES / "sow_alpha.txt").read_text(encoding="utf-8")
    doc = _add_document(
        rag_store,
        user_id=user_id,
        project_id=project.id,
        filename="sow_alpha.txt",
        text=text,
    )

    result = indexing_service.index_document(
        user,
        doc.id,
        allow_mock_embeddings=True,
    )
    assert result.indexing_status == IndexingStatus.INDEXED
    assert result.chunk_count >= 1
    assert len(rag_store["chunks"]) == result.chunk_count  # type: ignore[arg-type]

    response = rag_service.retrieve(
        user,
        KnowledgeSearchRequest(
            project_id=project.id,
            query="What is the contractual go-live date?",
            k=5,
        ),
        allow_mock_embeddings=True,
    )
    assert response.evidence_found
    joined = " ".join(h.content_preview for h in response.hits)
    assert "2026-09-15" in joined
    assert all(h.citation.locator for h in response.hits)
    assert all(h.citation.filename for h in response.hits)
    assert all(h.project_id == project.id for h in response.hits)


def test_keyword_po_rag03(rag_store: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(rag_store, user_id, "Alpha")
    text = (SAMPLES / "multi_section_alpha.txt").read_text(encoding="utf-8")
    doc = _add_document(
        rag_store,
        user_id=user_id,
        project_id=project.id,
        filename="multi_section_alpha.txt",
        text=text,
    )
    indexing_service.index_document(user, doc.id, allow_mock_embeddings=True)

    response = rag_service.retrieve(
        user,
        KnowledgeSearchRequest(
            project_id=project.id,
            query="PO-ALPHA-100",
            k=5,
        ),
        allow_mock_embeddings=True,
    )
    assert response.evidence_found
    assert any("PO-ALPHA-100" in h.content_preview for h in response.hits)
    assert any(h.match_type in {"keyword", "hybrid"} for h in response.hits)


def test_penalty_clause_rag02(rag_store: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(rag_store, user_id, "Alpha")
    text = (SAMPLES / "multi_section_alpha.txt").read_text(encoding="utf-8")
    doc = _add_document(
        rag_store,
        user_id=user_id,
        project_id=project.id,
        filename="multi_section_alpha.txt",
        text=text,
    )
    indexing_service.index_document(user, doc.id, allow_mock_embeddings=True)
    response = rag_service.retrieve(
        user,
        KnowledgeSearchRequest(
            project_id=project.id,
            query="What penalty rate is defined for delay?",
            k=5,
        ),
        allow_mock_embeddings=True,
    )
    joined = " ".join(h.content_preview for h in response.hits)
    assert "2% per week" in joined


def test_minutes_decision_rag04(rag_store: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(rag_store, user_id, "Alpha")
    text = (SAMPLES / "minutes_alpha.txt").read_text(encoding="utf-8")
    doc = _add_document(
        rag_store,
        user_id=user_id,
        project_id=project.id,
        filename="minutes_alpha.txt",
        text=text,
        category=DocumentCategory.MEETING_MINUTES,
    )
    indexing_service.index_document(user, doc.id, allow_mock_embeddings=True)
    response = rag_service.retrieve(
        user,
        KnowledgeSearchRequest(
            project_id=project.id,
            query="What decision was made about CRM cutover?",
            k=5,
        ),
        allow_mock_embeddings=True,
    )
    joined = " ".join(h.content_preview for h in response.hits)
    assert "Defer CRM cutover" in joined


def test_project_filter_rag05_p8r01(rag_store: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    alpha = _add_project(rag_store, user_id, "Alpha")
    beta = _add_project(rag_store, user_id, "Beta")
    alpha_text = f"Go-live 2026-09-15\n{ALPHA_SECRET}\n"
    beta_text = "Beta status notes without Alpha secrets\n"
    a_doc = _add_document(
        rag_store,
        user_id=user_id,
        project_id=alpha.id,
        filename="alpha.txt",
        text=alpha_text,
    )
    b_doc = _add_document(
        rag_store,
        user_id=user_id,
        project_id=beta.id,
        filename="beta.txt",
        text=beta_text,
    )
    indexing_service.index_document(user, a_doc.id, allow_mock_embeddings=True)
    indexing_service.index_document(user, b_doc.id, allow_mock_embeddings=True)

    beta_hits = rag_service.retrieve(
        user,
        KnowledgeSearchRequest(
            project_id=beta.id,
            query="go-live date secret phrase",
            k=5,
        ),
        allow_mock_embeddings=True,
    )
    joined = " ".join(h.content_preview for h in beta_hits.hits)
    assert ALPHA_SECRET not in joined
    assert "2026-09-15" not in joined


def test_owner_isolation_p8r04(rag_store: dict) -> None:
    owner_a = uuid4()
    owner_b = uuid4()
    user_a = _user(owner_a)
    user_b = _user(owner_b, email="b@example.com")
    project_a = _add_project(rag_store, owner_a, "Alpha")
    project_b = _add_project(rag_store, owner_b, "Other")
    doc = _add_document(
        rag_store,
        user_id=owner_a,
        project_id=project_a.id,
        filename="sow.txt",
        text="Go-live 2026-09-15 confidential",
    )
    indexing_service.index_document(user_a, doc.id, allow_mock_embeddings=True)

    # User B cannot assert ownership of Alpha
    with pytest.raises(AppError):
        rag_service.retrieve(
            user_b,
            KnowledgeSearchRequest(
                project_id=project_a.id,
                query="go-live",
                k=5,
            ),
            allow_mock_embeddings=True,
        )

    # User B searching own empty project gets no Alpha content
    empty = rag_service.retrieve(
        user_b,
        KnowledgeSearchRequest(
            project_id=project_b.id,
            query="go-live 2026-09-15",
            k=5,
        ),
        allow_mock_embeddings=True,
    )
    assert empty.evidence_found is False


def test_reindex_replaces_chunks_p804(rag_store: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(rag_store, user_id, "Alpha")
    doc = _add_document(
        rag_store,
        user_id=user_id,
        project_id=project.id,
        filename="sow.txt",
        text="Version one go-live 2026-09-15",
    )
    first = indexing_service.index_document(user, doc.id, allow_mock_embeddings=True)
    assert first.chunk_count >= 1
    count_after_first = len(rag_store["chunks"])  # type: ignore[arg-type]

    # Update text and reindex
    updated = doc.model_copy(
        update={"extracted_text": "Version two go-live 2026-10-01"},
    )
    rag_store["documents"][str(doc.id)] = updated  # type: ignore[index]
    second = indexing_service.reindex_document(
        user,
        doc.id,
        allow_mock_embeddings=True,
    )
    assert second.indexing_status == IndexingStatus.INDEXED
    assert len(rag_store["chunks"]) == second.chunk_count  # type: ignore[arg-type]
    # No duplicate active set growth beyond current version chunk count
    assert len(rag_store["chunks"]) <= max(count_after_first, second.chunk_count)  # type: ignore[arg-type]
    joined = " ".join(c["content"] for c in rag_store["chunks"])  # type: ignore[index]
    assert "2026-10-01" in joined
    assert "Version one" not in joined


def test_supersede_excludes_old_from_default_search_p805(rag_store: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(rag_store, user_id, "Alpha")
    old = _add_document(
        rag_store,
        user_id=user_id,
        project_id=project.id,
        filename="sow_v1.txt",
        text="Go-live OLD-DATE-1111",
    )
    new = _add_document(
        rag_store,
        user_id=user_id,
        project_id=project.id,
        filename="sow_v2.txt",
        text="Go-live NEW-DATE-2222",
    )
    indexing_service.index_document(user, old.id, allow_mock_embeddings=True)
    indexing_service.index_document(user, new.id, allow_mock_embeddings=True)
    indexing_service.supersede_document(
        user,
        older_document_id=old.id,
        newer_document_id=new.id,
    )

    response = rag_service.retrieve(
        user,
        KnowledgeSearchRequest(
            project_id=project.id,
            query="Go-live",
            k=5,
            current_only=True,
        ),
        allow_mock_embeddings=True,
    )
    joined = " ".join(h.content_preview for h in response.hits)
    assert "NEW-DATE-2222" in joined
    assert "OLD-DATE-1111" not in joined


def test_failed_embedding_marks_retryable_p803(
    rag_store: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(rag_store, user_id, "Alpha")
    doc = _add_document(
        rag_store,
        user_id=user_id,
        project_id=project.id,
        filename="sow.txt",
        text="Go-live 2026-09-15",
    )

    def boom(*_a, **_k):
        raise RuntimeError("OpenAI 500")

    monkeypatch.setattr("app.services.indexing_service.embed_texts", boom)
    result = indexing_service.index_document(
        user,
        doc.id,
        allow_mock_embeddings=True,
    )
    assert result.indexing_status == IndexingStatus.FAILED
    assert len(rag_store["chunks"]) == 0  # type: ignore[arg-type]
    stored = rag_store["documents"][str(doc.id)]  # type: ignore[index]
    assert stored.indexing_status == IndexingStatus.FAILED.value
    assert stored.processing_status == ProcessingStatus.READY


def test_search_api_requires_auth(rag_store: dict) -> None:
    response = client.post(
        "/api/knowledge/search",
        json={"project_id": str(uuid4()), "query": "go-live"},
    )
    assert response.status_code == 401


def test_search_api_without_openai_does_not_500(
    rag_store: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ISS-004: missing embed provider must not yield an unhandled 500."""
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()
    monkeypatch.setattr(
        "app.services.rag_service.embeddings_available",
        lambda: False,
    )
    user_id = uuid4()
    project = _add_project(rag_store, user_id, "Alpha")
    response = client.post(
        "/api/knowledge/search",
        headers=_auth(user_id),
        json={
            "project_id": str(project.id),
            "query": "go-live",
            "k": 3,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["evidence_found"] is False
    assert body["hits"] == []
    assert "embedding provider" in (body.get("message") or "").lower()


def test_search_api_with_memory(
    rag_store: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()
    monkeypatch.setattr(
        "app.services.rag_service.embeddings_available",
        lambda: False,
    )
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(rag_store, user_id, "Alpha")
    text = (SAMPLES / "sow_alpha.txt").read_text(encoding="utf-8")
    doc = _add_document(
        rag_store,
        user_id=user_id,
        project_id=project.id,
        filename="sow_alpha.txt",
        text=text,
    )
    indexing_service.index_document(user, doc.id, allow_mock_embeddings=True)

    # Keyword-only path still finds passages when embeds are unavailable (ISS-004).
    response = client.post(
        "/api/knowledge/search",
        headers=_auth(user_id),
        json={
            "project_id": str(project.id),
            "query": "go-live date",
            "k": 5,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["evidence_found"] is True
    assert any("2026-09-15" in h["content_preview"] for h in body["hits"])
    assert body["hits"][0]["citation"]["locator"]
    assert body["hits"][0]["citation"]["filename"]
    assert body["hits"][0]["match_type"] == "keyword"


def test_chunk_locators_from_multi_section() -> None:
    text = (SAMPLES / "multi_section_alpha.txt").read_text(encoding="utf-8")
    chunks = chunk_text(text)
    locators = {c.locator for c in chunks}
    assert "page:1" in locators
    assert "page:2" in locators
    vector = mock_embedding(chunks[0].content)
    from app.pipelines.embed import EMBEDDING_DIMENSIONS

    assert len(vector) == EMBEDDING_DIMENSIONS
