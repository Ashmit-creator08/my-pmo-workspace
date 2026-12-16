"""Phase 9 Copilot routing, grounding, and isolation tests."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.main import app
from app.models.commercial import InvoiceOut, PurchaseOrderOut
from app.models.copilot import (
    CopilotAskRequest,
    CopilotConversationOut,
    CopilotIntent,
    CopilotMessageOut,
    CopilotScope,
    CreateConversationRequest,
)
from app.models.documents import (
    DocumentCategory,
    DocumentOut,
    ProcessingStatus,
    SourceKind,
)
from app.models.knowledge import IndexingStatus
from app.models.project import ProjectHealth, ProjectOut, ProjectStatus
from app.models.task_raid import (
    RaidOut,
    RaidStatus,
    RaidType,
    Severity,
    TaskOut,
    TaskPriority,
    TaskStatus,
)
from app.pipelines.copilot_intent import classify_intent
from app.services import (
    chunk_repository,
    conversation_service,
    copilot_orchestrator,
    document_service,
    indexing_service,
    project_service,
    rag_service,
    structured_query_service,
)

client = TestClient(app)
TEST_SECRET = "phase9-copilot-jwt"
SAMPLES = Path(__file__).parent / "fixtures" / "samples"


@pytest.fixture(autouse=True)
def configure_jwt(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_JWT_SECRET", TEST_SECRET)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _user(uid: UUID) -> AuthenticatedUser:
    return AuthenticatedUser(
        id=uid,
        email="a@example.com",
        role="authenticated",
        raw_claims={"sub": str(uid)},
    )


def _auth(uid: UUID) -> dict[str, str]:
    now = datetime.now(UTC)
    return {
        "Authorization": (
            "Bearer "
            + jwt.encode(
                {
                    "sub": str(uid),
                    "email": "a@example.com",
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


@pytest.fixture
def copilot_env(monkeypatch: pytest.MonkeyPatch) -> dict:
    projects: dict[str, ProjectOut] = {}
    documents: dict[str, DocumentOut] = {}
    chunks: list[dict] = []
    conversations: dict[str, CopilotConversationOut] = {}
    messages: dict[str, list[CopilotMessageOut]] = {}
    tasks: list[TaskOut] = []
    raid: list[RaidOut] = []
    pos: list[PurchaseOrderOut] = []
    invoices: list[InvoiceOut] = []

    def list_projects(user, **_k):
        return [p for p in projects.values() if p.owner_id == user.id]

    def assert_project_owned(user, project_id: UUID):
        project = projects.get(str(project_id))
        if project is None or project.owner_id != user.id:
            raise AppError("project_not_found", "Project not found", status_code=404)
        return project

    def get_document(user, document_id: UUID):
        doc = documents.get(str(document_id))
        if doc is None or doc.owner_id != user.id:
            raise AppError("document_not_found", "Not found", status_code=404)
        return doc

    def set_indexing_state(user, document_id, **kwargs):
        doc = get_document(user, document_id)
        patch = {
            "indexing_status": kwargs.get("indexing_status"),
            "indexing_error": kwargs.get("indexing_error"),
        }
        if kwargs.get("indexed_chunk_count") is not None:
            patch["indexed_chunk_count"] = kwargs["indexed_chunk_count"]
        if kwargs.get("set_indexed_at"):
            patch["indexed_at"] = datetime.now(UTC)
        updated = doc.model_copy(update=patch)
        documents[str(document_id)] = updated
        return updated

    def delete_chunks_for_document(document_id: UUID) -> int:
        before = len(chunks)
        chunks[:] = [c for c in chunks if c["document_id"] != str(document_id)]
        return before - len(chunks)

    def insert_chunks(rows: list[dict]) -> list[dict]:
        for row in rows:
            doc = documents.get(str(row["document_id"]))
            chunks.append(
                {
                    **row,
                    "original_filename": doc.original_filename if doc else "doc.txt",
                    "is_current": True,
                },
            )
        return rows

    def match_semantic(**kwargs):
        return rag_service.memory_match_semantic(chunks, **kwargs)

    def match_keyword(**kwargs):
        return rag_service.memory_match_keyword(chunks, **kwargs)

    def create_conversation(user, payload: CreateConversationRequest):
        if payload.project_id:
            assert_project_owned(user, payload.project_id)
        conv = CopilotConversationOut(
            id=uuid4(),
            owner_id=user.id,
            project_id=payload.project_id,
            title=payload.title or "New conversation",
            scope=payload.scope,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        conversations[str(conv.id)] = conv
        messages[str(conv.id)] = []
        return conv

    def get_conversation(user, conversation_id: UUID):
        conv = conversations.get(str(conversation_id))
        if conv is None or conv.owner_id != user.id:
            raise AppError("conversation_not_found", "Not found", status_code=404)
        return conv

    def list_conversations(user, *, project_id=None):
        items = [c for c in conversations.values() if c.owner_id == user.id]
        if project_id:
            items = [c for c in items if c.project_id == project_id]
        return items

    def list_messages(user, conversation_id: UUID):
        get_conversation(user, conversation_id)
        return list(messages.get(str(conversation_id), []))

    def add_message(user, *, conversation_id, role, content, intent=None,
                    sources=None, missing_information=None, proposed_actions=None):
        get_conversation(user, conversation_id)
        msg = CopilotMessageOut(
            id=uuid4(),
            conversation_id=conversation_id,
            role=role,
            content=content,
            intent=intent,
            sources=sources or [],
            missing_information=missing_information or [],
            proposed_actions=proposed_actions or [],
            created_at=datetime.now(UTC),
        )
        messages.setdefault(str(conversation_id), []).append(msg)
        return msg

    def project_health_snapshot(user, *, project_id=None):
        owned = list_projects(user)
        if project_id:
            owned = [p for p in owned if p.id == project_id]
        return {
            "source": "structured_db",
            "projects": [
                {
                    "project_id": str(p.id),
                    "name": p.name,
                    "status": p.status.value,
                    "health": p.health.value,
                    "client": p.client,
                }
                for p in owned
            ],
        }

    def open_and_overdue_tasks(user, *, project_id=None):
        owned_ids = {p.id for p in list_projects(user)}
        items = [t for t in tasks if t.project_id in owned_ids]
        if project_id:
            items = [t for t in items if t.project_id == project_id]
        open_tasks = [t for t in items if t.status != TaskStatus.DONE]
        overdue = [t for t in open_tasks if t.is_overdue]
        return {
            "source": "structured_db",
            "open_tasks": [
                {
                    "id": str(t.id),
                    "project_id": str(t.project_id),
                    "title": t.title,
                    "status": t.status.value,
                    "due_date": t.due_date.isoformat() if t.due_date else None,
                    "is_overdue": t.is_overdue,
                }
                for t in open_tasks
            ],
            "overdue_tasks": [
                {
                    "id": str(t.id),
                    "project_id": str(t.project_id),
                    "title": t.title,
                    "due_date": t.due_date.isoformat() if t.due_date else None,
                }
                for t in overdue
            ],
            "open_count": len(open_tasks),
            "overdue_count": len(overdue),
        }

    def critical_raid_fn(user, *, project_id=None):
        owned_ids = {p.id for p in list_projects(user)}
        items = [r for r in raid if r.project_id in owned_ids]
        if project_id:
            items = [r for r in items if r.project_id == project_id]
        critical = [r for r in items if r.is_critical]
        return {
            "source": "structured_db",
            "critical_open": [
                {
                    "id": str(r.id),
                    "project_id": str(r.project_id),
                    "raid_type": r.raid_type.value,
                    "title": r.title,
                    "severity": r.severity.value,
                    "status": r.status.value,
                }
                for r in critical
            ],
            "critical_count": len(critical),
            "total_raid_items": len(items),
        }

    def commercial_snapshot(user, *, project_id=None):
        owned_ids = {p.id for p in list_projects(user)}
        po_items = [p for p in pos if p.project_id in owned_ids]
        inv_items = [i for i in invoices if i.project_id in owned_ids]
        if project_id:
            po_items = [p for p in po_items if p.project_id == project_id]
            inv_items = [i for i in inv_items if i.project_id == project_id]
        return {
            "source": "structured_db",
            "summary": {},
            "purchase_orders": [
                {
                    "id": str(p.id),
                    "project_id": str(p.project_id),
                    "po_number": p.po_number,
                    "value": str(p.value),
                    "currency": p.currency,
                    "status": p.status if isinstance(p.status, str) else p.status.value,
                }
                for p in po_items
            ],
            "invoices": [
                {
                    "id": str(i.id),
                    "project_id": str(i.project_id),
                    "invoice_number": i.invoice_number,
                    "amount": str(i.amount),
                    "currency": i.currency,
                    "status": i.status.value,
                    "outstanding_amount": str(i.outstanding_amount),
                    "pending_reason_display": i.pending_reason_display,
                    "is_pending": i.is_pending,
                    "is_overdue": i.is_overdue,
                }
                for i in inv_items
            ],
        }

    def gather_structured(user, *, project_id, needs):
        payload: dict = {"project_id": str(project_id) if project_id else None}
        if "health" in needs or "projects" in needs:
            payload["health"] = project_health_snapshot(user, project_id=project_id)
        if "tasks" in needs:
            payload["tasks"] = open_and_overdue_tasks(user, project_id=project_id)
        if "raid" in needs:
            payload["raid"] = critical_raid_fn(user, project_id=project_id)
        if "commercial" in needs:
            payload["commercial"] = commercial_snapshot(user, project_id=project_id)
        return payload

    monkeypatch.setattr(project_service, "list_projects", list_projects)
    monkeypatch.setattr(project_service, "assert_project_owned", assert_project_owned)
    monkeypatch.setattr(document_service, "get_document", get_document)
    monkeypatch.setattr(document_service, "set_indexing_state", set_indexing_state)
    monkeypatch.setattr(chunk_repository, "delete_chunks_for_document", delete_chunks_for_document)
    monkeypatch.setattr(chunk_repository, "insert_chunks", insert_chunks)
    monkeypatch.setattr(chunk_repository, "match_semantic", match_semantic)
    monkeypatch.setattr(chunk_repository, "match_keyword", match_keyword)
    monkeypatch.setattr(conversation_service, "create_conversation", create_conversation)
    monkeypatch.setattr(conversation_service, "get_conversation", get_conversation)
    monkeypatch.setattr(conversation_service, "list_conversations", list_conversations)
    monkeypatch.setattr(conversation_service, "list_messages", list_messages)
    monkeypatch.setattr(conversation_service, "add_message", add_message)
    monkeypatch.setattr(structured_query_service, "gather_structured", gather_structured)

    return {
        "projects": projects,
        "documents": documents,
        "chunks": chunks,
        "conversations": conversations,
        "messages": messages,
        "tasks": tasks,
        "raid": raid,
        "pos": pos,
        "invoices": invoices,
    }


def _add_project(store, user_id: UUID, name: str, health=ProjectHealth.AMBER) -> ProjectOut:
    project = ProjectOut(
        id=uuid4(),
        owner_id=user_id,
        name=name,
        client="Client",
        status=ProjectStatus.ACTIVE,
        health=health,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    store["projects"][str(project.id)] = project
    return project


def _index_text(store, user: AuthenticatedUser, project_id: UUID, filename: str, text: str):
    doc = DocumentOut(
        id=uuid4(),
        owner_id=user.id,
        project_id=project_id,
        category=DocumentCategory.SOW_CONTRACT
        if "sow" in filename or "multi" in filename
        else DocumentCategory.MEETING_MINUTES,
        original_filename=filename,
        content_type="text/plain",
        file_extension="txt",
        byte_size=len(text.encode()),
        storage_bucket="project-documents",
        storage_path=f"{user.id}/{project_id}/{filename}",
        source_kind=SourceKind.UPLOAD,
        processing_status=ProcessingStatus.READY,
        extracted_text=text,
        indexing_status=IndexingStatus.NOT_STARTED.value,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    store["documents"][str(doc.id)] = doc
    indexing_service.index_document(user, doc.id, allow_mock_embeddings=True)
    return doc


def test_intent_routing_rules() -> None:
    assert classify_intent("What is project health?", has_project_scope=True).intent == CopilotIntent.STRUCTURED
    assert classify_intent("What does the SOW say about go-live?", has_project_scope=True).intent == CopilotIntent.DOCUMENT
    decision = classify_intent(
        "Summarise open tasks and SOW go-live",
        has_project_scope=True,
    )
    assert decision.intent == CopilotIntent.MIXED
    assert classify_intent("Mark all invoices paid", has_project_scope=True).intent == CopilotIntent.MUTATION_PROPOSAL
    assert classify_intent("Give me medical advice", has_project_scope=True).intent == CopilotIntent.OUT_OF_SCOPE


def test_health_uses_structured_db(copilot_env: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(copilot_env, user_id, "Beta", health=ProjectHealth.AMBER)
    result = copilot_orchestrator.ask(
        user,
        CopilotAskRequest(
            message="What is the current project health?",
            project_id=project.id,
            scope=CopilotScope.PROJECT,
        ),
        allow_mock_embeddings=True,
    )
    assert result.intent == CopilotIntent.STRUCTURED
    assert result.used_structured is True
    assert "amber" in result.assistant_message.content.lower()
    assert any(s.kind == "structured" for s in result.assistant_message.sources)


def test_open_tasks_question(copilot_env: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(copilot_env, user_id, "Alpha")
    copilot_env["tasks"].append(
        TaskOut(
            id=uuid4(),
            project_id=project.id,
            title="Prepare UAT checklist",
            priority=TaskPriority.HIGH,
            status=TaskStatus.TODO,
            due_date=date(2020, 1, 1),
            is_overdue=True,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        ),
    )
    result = copilot_orchestrator.ask(
        user,
        CopilotAskRequest(
            message="Which tasks are open or overdue?",
            project_id=project.id,
            scope=CopilotScope.PROJECT,
        ),
        allow_mock_embeddings=True,
    )
    assert "Prepare UAT checklist" in result.assistant_message.content


def test_critical_raid_question(copilot_env: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(copilot_env, user_id, "Alpha")
    copilot_env["raid"].append(
        RaidOut(
            id=uuid4(),
            project_id=project.id,
            raid_type=RaidType.RISK,
            title="Vendor delay on hardware",
            severity=Severity.CRITICAL,
            status=RaidStatus.OPEN,
            is_critical=True,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        ),
    )
    result = copilot_orchestrator.ask(
        user,
        CopilotAskRequest(
            message="What critical RAID items are open?",
            project_id=project.id,
            scope=CopilotScope.PROJECT,
        ),
        allow_mock_embeddings=True,
    )
    assert "Vendor delay on hardware" in result.assistant_message.content


def test_meeting_decision_uses_rag(copilot_env: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(copilot_env, user_id, "Alpha")
    text = (SAMPLES / "minutes_alpha.txt").read_text(encoding="utf-8")
    _index_text(copilot_env, user, project.id, "minutes_alpha.txt", text)
    result = copilot_orchestrator.ask(
        user,
        CopilotAskRequest(
            message="What decisions were recorded in the meeting minutes?",
            project_id=project.id,
            scope=CopilotScope.PROJECT,
        ),
        allow_mock_embeddings=True,
    )
    assert result.used_rag is True
    assert "Defer CRM cutover" in result.assistant_message.content
    assert any(s.kind == "document" for s in result.assistant_message.sources)


def test_sow_commitment_uses_rag(copilot_env: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(copilot_env, user_id, "Alpha")
    text = (SAMPLES / "sow_alpha.txt").read_text(encoding="utf-8")
    _index_text(copilot_env, user, project.id, "sow_alpha.txt", text)
    result = copilot_orchestrator.ask(
        user,
        CopilotAskRequest(
            message="What go-live date is in the SOW?",
            project_id=project.id,
            scope=CopilotScope.PROJECT,
        ),
        allow_mock_embeddings=True,
    )
    assert "2026-09-15" in result.assistant_message.content


def test_po_invoice_structured(copilot_env: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(copilot_env, user_id, "Alpha")
    from app.models.commercial import POStatus

    copilot_env["pos"].append(
        PurchaseOrderOut(
            id=uuid4(),
            project_id=project.id,
            po_number="PO-ALPHA-100",
            value=Decimal("25000"),
            currency="USD",
            status=POStatus.ISSUED,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        ),
    )
    result = copilot_orchestrator.ask(
        user,
        CopilotAskRequest(
            message="Summarise outstanding POs and invoices",
            project_id=project.id,
            scope=CopilotScope.PROJECT,
        ),
        allow_mock_embeddings=True,
    )
    assert "PO-ALPHA-100" in result.assistant_message.content


def test_cross_project_summary(copilot_env: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    _add_project(copilot_env, user_id, "Alpha", health=ProjectHealth.GREEN)
    _add_project(copilot_env, user_id, "Beta", health=ProjectHealth.AMBER)
    result = copilot_orchestrator.ask(
        user,
        CopilotAskRequest(
            message="Summarise health across all my projects",
            scope=CopilotScope.ALL_PROJECTS,
        ),
        allow_mock_embeddings=True,
    )
    content = result.assistant_message.content
    assert "Alpha" in content and "Beta" in content


def test_missing_evidence(copilot_env: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(copilot_env, user_id, "Empty")
    result = copilot_orchestrator.ask(
        user,
        CopilotAskRequest(
            message="What SLA credits are in the master services agreement document?",
            project_id=project.id,
            scope=CopilotScope.PROJECT,
        ),
        allow_mock_embeddings=True,
    )
    assert result.assistant_message.missing_information or "no matching" in result.assistant_message.content.lower() or "missing" in result.assistant_message.content.lower()


def test_ambiguous_project_reference(copilot_env: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    result = copilot_orchestrator.ask(
        user,
        CopilotAskRequest(
            message="What is the health of this project?",
            scope=CopilotScope.PROJECT,
            project_id=None,
        ),
        allow_mock_embeddings=True,
    )
    assert result.intent == CopilotIntent.AMBIGUOUS


def test_cannot_retrieve_other_project_docs(copilot_env: dict) -> None:
    owner_a = uuid4()
    owner_b = uuid4()
    user_a = _user(owner_a)
    user_b = _user(owner_b)
    project_a = _add_project(copilot_env, owner_a, "Alpha")
    project_b = _add_project(copilot_env, owner_b, "Other")
    _index_text(
        copilot_env,
        user_a,
        project_a.id,
        "sow_alpha.txt",
        "SECRET-ALPHA-GO-LIVE 2026-09-15",
    )
    with pytest.raises(AppError):
        copilot_orchestrator.ask(
            user_b,
            CopilotAskRequest(
                message="What go-live date is in the SOW?",
                project_id=project_a.id,
                scope=CopilotScope.PROJECT,
            ),
            allow_mock_embeddings=True,
        )
    result = copilot_orchestrator.ask(
        user_b,
        CopilotAskRequest(
            message="What go-live date is in the SOW?",
            project_id=project_b.id,
            scope=CopilotScope.PROJECT,
        ),
        allow_mock_embeddings=True,
    )
    assert "SECRET-ALPHA" not in result.assistant_message.content


def test_mutation_not_applied(copilot_env: dict) -> None:
    user_id = uuid4()
    user = _user(user_id)
    project = _add_project(copilot_env, user_id, "Alpha")
    result = copilot_orchestrator.ask(
        user,
        CopilotAskRequest(
            message="Mark all invoices paid",
            project_id=project.id,
            scope=CopilotScope.PROJECT,
        ),
        allow_mock_embeddings=True,
    )
    assert result.intent == CopilotIntent.MUTATION_PROPOSAL
    assert result.assistant_message.proposed_actions
    assert result.assistant_message.proposed_actions[0].requires_confirmation is True
    assert "not modified" in result.assistant_message.content.lower() or "have not modified" in result.assistant_message.content.lower()


def test_ask_api_auth_required(copilot_env: dict) -> None:
    response = client.post("/api/copilot/ask", json={"message": "hi", "scope": "all_projects"})
    assert response.status_code == 401
