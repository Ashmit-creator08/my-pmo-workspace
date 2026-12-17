from datetime import UTC, datetime
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.main import app
from app.models.documents import (
    CandidateEntityType,
    CandidateStatus,
    DocumentCategory,
    DocumentOut,
    ExtractionCandidateOut,
    ExtractionCandidateUpdate,
    ManualUpdateCreate,
    ManualUpdateOut,
    ProcessingStatus,
    SourceKind,
    UploadResult,
)
from app.models.project import ProjectOut, ProjectStatus
from app.models.task_raid import MilestoneOut, RaidOut, TaskOut
from app.pipelines.candidates import propose_candidates
from app.pipelines.extractors import extract_text
from app.services import (
    document_service,
    extraction_service,
    milestone_service,
    project_service,
    raid_service,
    task_service,
)
from app.services.file_validation import validate_upload

client = TestClient(app)
TEST_SECRET = "phase6-test-jwt-secret"


@pytest.fixture(autouse=True)
def configure_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_JWT_SECRET", TEST_SECRET)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _auth(user_id: UUID | None = None) -> dict[str, str]:
    uid = user_id or uuid4()
    now = datetime.now(UTC)
    return {
        "Authorization": (
            "Bearer "
            + jwt.encode(
                {
                    "sub": str(uid),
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


@pytest.fixture
def memory_store(monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    projects: dict[str, ProjectOut] = {}
    documents: dict[str, DocumentOut] = {}
    manuals: dict[str, ManualUpdateOut] = {}
    candidates: dict[str, ExtractionCandidateOut] = {}
    blobs: dict[str, bytes] = {}
    tasks: dict[str, TaskOut] = {}

    def list_projects(
        user: AuthenticatedUser,
        *,
        query: str | None = None,
        status: str | None = None,
        health: str | None = None,
        include_archived: bool = False,
    ) -> list[ProjectOut]:
        items = [p for p in projects.values() if p.owner_id == user.id]
        if not include_archived:
            items = [p for p in items if p.archived_at is None]
        return items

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
        pending = sum(
            1
            for c in candidates.values()
            if c.document_id == document_id and c.status == CandidateStatus.PENDING
        )
        return doc.model_copy(update={"pending_candidates": pending})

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
        if status:
            items = [d for d in items if d.processing_status.value == status]
        if category:
            items = [d for d in items if d.category.value == category]
        return [get_document(user, d.id) for d in items]

    def upload_files(
        user: AuthenticatedUser,
        *,
        project_id: UUID,
        category: DocumentCategory,
        description: str | None,
        files: list[tuple[str, str | None, bytes]],
    ) -> UploadResult:
        assert_project_owned(user, project_id)
        items: list[DocumentOut] = []
        errors: list[dict[str, str]] = []
        for filename, content_type, data in files:
            try:
                validated = validate_upload(
                    filename=filename,
                    content_type=content_type,
                    data=data,
                )
                doc_id = uuid4()
                path = f"{user.id}/{project_id}/{doc_id}/{validated.filename}"
                blobs[path] = validated.data
                doc = DocumentOut(
                    id=doc_id,
                    owner_id=user.id,
                    project_id=project_id,
                    category=category,
                    description=description,
                    original_filename=validated.filename,
                    content_type=validated.content_type,
                    file_extension=validated.extension,
                    byte_size=validated.size,
                    storage_bucket="project-documents",
                    storage_path=path,
                    source_kind=SourceKind.UPLOAD,
                    processing_status=ProcessingStatus.PENDING,
                    created_at=datetime.now(UTC),
                    updated_at=datetime.now(UTC),
                )
                documents[str(doc_id)] = doc
                _process(user, doc_id)
                items.append(get_document(user, doc_id))
            except AppError as exc:
                errors.append(
                    {
                        "filename": filename,
                        "code": exc.code,
                        "message": exc.message,
                    },
                )
        return UploadResult(items=items, errors=errors)

    def create_manual_update(
        user: AuthenticatedUser,
        payload: ManualUpdateCreate,
    ) -> tuple[ManualUpdateOut, DocumentOut]:
        assert_project_owned(user, payload.project_id)
        doc_id = uuid4()
        path = f"{user.id}/{payload.project_id}/{doc_id}/manual-update.txt"
        body = payload.body.encode("utf-8")
        blobs[path] = body
        doc = DocumentOut(
            id=doc_id,
            owner_id=user.id,
            project_id=payload.project_id,
            category=payload.category,
            description=payload.description or payload.title,
            original_filename="manual-update.txt",
            content_type="text/plain",
            file_extension="txt",
            byte_size=len(body),
            storage_bucket="project-documents",
            storage_path=path,
            source_kind=SourceKind.MANUAL,
            processing_status=ProcessingStatus.PENDING,
            extracted_text=payload.body,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        documents[str(doc_id)] = doc
        manual = ManualUpdateOut(
            id=uuid4(),
            owner_id=user.id,
            project_id=payload.project_id,
            document_id=doc_id,
            category=payload.category,
            title=payload.title,
            body=payload.body,
            processing_status=ProcessingStatus.PENDING,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        manuals[str(manual.id)] = manual
        _process(user, doc_id)
        doc = get_document(user, doc_id)
        manual = manual.model_copy(
            update={"processing_status": doc.processing_status},
        )
        manuals[str(manual.id)] = manual
        return manual, doc

    def list_manual_updates(
        user: AuthenticatedUser,
        *,
        project_id: UUID | None = None,
    ) -> list[ManualUpdateOut]:
        items = [m for m in manuals.values() if m.owner_id == user.id]
        if project_id is not None:
            assert_project_owned(user, project_id)
            items = [m for m in items if m.project_id == project_id]
        return items

    def create_signed_url(
        user: AuthenticatedUser,
        document_id: UUID,
        *,
        expires_in: int = 3600,
    ) -> str:
        doc = get_document(user, document_id)
        return f"https://signed.example/{doc.storage_path}?exp={expires_in}"

    def download_bytes(user: AuthenticatedUser, document_id: UUID) -> bytes:
        doc = get_document(user, document_id)
        data = blobs.get(doc.storage_path)
        if data is None:
            raise AppError("storage_download_failed", "Missing blob", status_code=502)
        return data

    def mark_processing(user: AuthenticatedUser, document_id: UUID) -> DocumentOut:
        doc = get_document(user, document_id)
        updated = doc.model_copy(
            update={
                "processing_status": ProcessingStatus.PROCESSING,
                "error_code": None,
                "error_message": None,
            },
        )
        documents[str(document_id)] = updated
        return updated

    def mark_ready_or_failed(
        user: AuthenticatedUser,
        document_id: UUID,
        *,
        status: ProcessingStatus,
        extracted_text: str | None,
        unsupported_reason: str | None,
        processing_message: str | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> DocumentOut:
        doc = get_document(user, document_id)
        updated = doc.model_copy(
            update={
                "processing_status": status,
                "extracted_text": extracted_text,
                "extraction_unsupported_reason": unsupported_reason,
                "processing_message": processing_message,
                "error_code": error_code,
                "error_message": error_message,
                "processed_at": datetime.now(UTC),
            },
        )
        documents[str(document_id)] = updated
        return updated

    def increment_retry(user: AuthenticatedUser, document_id: UUID) -> DocumentOut:
        doc = get_document(user, document_id)
        updated = doc.model_copy(
            update={
                "retry_count": doc.retry_count + 1,
                "processing_status": ProcessingStatus.PENDING,
            },
        )
        documents[str(document_id)] = updated
        return updated

    def create_candidate(
        user: AuthenticatedUser,
        *,
        document_id: UUID,
        project_id: UUID,
        entity_type: str,
        title: str,
        payload: dict,
        source_locator: str | None,
        confidence: str | None,
    ) -> ExtractionCandidateOut:
        item = ExtractionCandidateOut(
            id=uuid4(),
            document_id=document_id,
            project_id=project_id,
            owner_id=user.id,
            entity_type=CandidateEntityType(entity_type),
            title=title,
            payload=payload,
            source_locator=source_locator,
            confidence=confidence,
            content_hash=payload.get("content_hash"),
            status=CandidateStatus.PENDING,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        candidates[str(item.id)] = item
        return item

    def delete_pending_for_document(
        user: AuthenticatedUser,
        document_id: UUID,
    ) -> None:
        get_document(user, document_id)
        for key, item in list(candidates.items()):
            if (
                item.document_id == document_id
                and item.status == CandidateStatus.PENDING
            ):
                del candidates[key]

    def list_candidates(
        user: AuthenticatedUser,
        *,
        project_id: UUID | None = None,
        document_id: UUID | None = None,
        status: str | None = "pending",
    ) -> list[ExtractionCandidateOut]:
        items = [c for c in candidates.values() if c.owner_id == user.id]
        if project_id is not None:
            assert_project_owned(user, project_id)
            items = [c for c in items if c.project_id == project_id]
        if document_id is not None:
            get_document(user, document_id)
            items = [c for c in items if c.document_id == document_id]
        if status:
            items = [c for c in items if c.status.value == status]
        return items

    def get_candidate(
        user: AuthenticatedUser,
        candidate_id: UUID,
    ) -> ExtractionCandidateOut:
        item = candidates.get(str(candidate_id))
        if item is None or item.owner_id != user.id:
            raise AppError(
                "candidate_not_found",
                "Extraction candidate not found",
                status_code=404,
            )
        return item

    def update_candidate(
        user: AuthenticatedUser,
        candidate_id: UUID,
        payload: ExtractionCandidateUpdate,
    ) -> ExtractionCandidateOut:
        current = get_candidate(user, candidate_id)
        data = current.model_dump()
        data.update(payload.model_dump(exclude_unset=True))
        data["status"] = CandidateStatus.EDITED
        updated = ExtractionCandidateOut.model_validate(data)
        candidates[str(candidate_id)] = updated
        return updated

    def reject_candidate(
        user: AuthenticatedUser,
        candidate_id: UUID,
        *,
        review_notes: str | None = None,
    ) -> ExtractionCandidateOut:
        current = get_candidate(user, candidate_id)
        updated = current.model_copy(
            update={
                "status": CandidateStatus.REJECTED,
                "review_notes": review_notes,
                "reviewed_at": datetime.now(UTC),
            },
        )
        candidates[str(candidate_id)] = updated
        return updated

    def approve_candidate(
        user: AuthenticatedUser,
        candidate_id: UUID,
        *,
        request=None,
        edits: ExtractionCandidateUpdate | None = None,
    ) -> ExtractionCandidateOut:
        from app.models.documents import ApproveCandidateRequest

        req = request or ApproveCandidateRequest(edits=edits)
        current = get_candidate(user, candidate_id)
        if req.edits is not None:
            current = update_candidate(user, candidate_id, req.edits)
        doc = get_document(user, current.document_id)
        source = f"Source document: {doc.original_filename} ({doc.id})"
        if current.source_locator:
            source = f"{source} | Locator: {current.source_locator}"
        if req.link_existing_id is not None:
            approved_id = req.link_existing_id
            approved_table = req.link_existing_table or "tasks"
        else:
            task = TaskOut(
                id=uuid4(),
                project_id=current.project_id,
                title=current.title,
                notes=source,
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
            tasks[str(task.id)] = task
            approved_id = task.id
            approved_table = "tasks"
        updated = current.model_copy(
            update={
                "status": CandidateStatus.APPROVED,
                "approved_entity_id": approved_id,
                "approved_entity_table": approved_table,
                "reviewed_at": datetime.now(UTC),
            },
        )
        candidates[str(candidate_id)] = updated
        return updated

    def list_approved_hashes(
        user: AuthenticatedUser,
        *,
        project_id: UUID,
    ) -> set[str]:
        return {
            c.content_hash
            for c in candidates.values()
            if c.project_id == project_id
            and c.status == CandidateStatus.APPROVED
            and c.content_hash
        }

    def _process(user: AuthenticatedUser, document_id: UUID) -> None:
        doc = get_document(user, document_id)
        mark_processing(user, document_id)
        delete_pending_for_document(user, document_id)
        if doc.source_kind == SourceKind.MANUAL:
            text = doc.extracted_text or ""
            result = extract_text("txt", text.encode("utf-8"))
            result.text = text
            result.unsupported_reason = None
            result.partial = False
        else:
            data = download_bytes(user, document_id)
            result = extract_text(doc.file_extension, data)
        proposals = propose_candidates(
            result.text,
            default_locator=result.locators[0] if result.locators else None,
        )
        for proposal in proposals:
            create_candidate(
                user,
                document_id=document_id,
                project_id=doc.project_id,
                entity_type=proposal.entity_type,
                title=proposal.title,
                payload=proposal.payload,
                source_locator=proposal.source_locator,
                confidence=proposal.confidence,
            )
        if result.unsupported_reason and not result.text:
            mark_ready_or_failed(
                user,
                document_id,
                status=ProcessingStatus.FAILED,
                extracted_text=None,
                unsupported_reason=result.unsupported_reason,
                processing_message=result.unsupported_reason,
                error_code="extraction_unsupported",
                error_message=result.unsupported_reason,
            )
            return
        if result.partial or result.unsupported_reason:
            mark_ready_or_failed(
                user,
                document_id,
                status=ProcessingStatus.READY_PARTIAL,
                extracted_text=result.text or None,
                unsupported_reason=result.unsupported_reason,
                processing_message=result.unsupported_reason,
            )
            return
        mark_ready_or_failed(
            user,
            document_id,
            status=ProcessingStatus.READY,
            extracted_text=result.text,
            unsupported_reason=None,
            processing_message=f"{len(proposals)} candidates",
        )

    def retry_document_fn(user: AuthenticatedUser, document_id: UUID) -> None:
        doc = get_document(user, document_id)
        if doc.processing_status not in {
            ProcessingStatus.FAILED,
            ProcessingStatus.READY_PARTIAL,
            ProcessingStatus.PENDING,
        }:
            raise AppError(
                "retry_not_allowed",
                "Only failed, partial, or pending documents can be retried",
                status_code=409,
            )
        increment_retry(user, document_id)
        _process(user, document_id)

    def delete_document(user: AuthenticatedUser, document_id: UUID) -> None:
        doc = get_document(user, document_id)
        blobs.pop(doc.storage_path, None)
        for cand_id, cand in list(candidates.items()):
            if cand.document_id == document_id:
                del candidates[cand_id]
        del documents[str(document_id)]

    monkeypatch.setattr(project_service, "list_projects", list_projects)
    monkeypatch.setattr(project_service, "assert_project_owned", assert_project_owned)
    monkeypatch.setattr(document_service, "list_documents", list_documents)
    monkeypatch.setattr(document_service, "get_document", get_document)
    monkeypatch.setattr(document_service, "delete_document", delete_document)
    monkeypatch.setattr(document_service, "upload_files", upload_files)
    monkeypatch.setattr(document_service, "create_manual_update", create_manual_update)
    monkeypatch.setattr(document_service, "list_manual_updates", list_manual_updates)
    monkeypatch.setattr(document_service, "create_signed_url", create_signed_url)
    monkeypatch.setattr(document_service, "download_bytes", download_bytes)
    monkeypatch.setattr(document_service, "mark_processing", mark_processing)
    monkeypatch.setattr(document_service, "mark_ready_or_failed", mark_ready_or_failed)
    monkeypatch.setattr(document_service, "increment_retry", increment_retry)
    monkeypatch.setattr(document_service, "recent_documents", lambda *a, **k: [])
    monkeypatch.setattr(document_service, "count_processing_alerts", lambda *a, **k: 0)
    monkeypatch.setattr(extraction_service, "create_candidate", create_candidate)
    monkeypatch.setattr(
        extraction_service,
        "delete_pending_for_document",
        delete_pending_for_document,
    )
    monkeypatch.setattr(extraction_service, "list_candidates", list_candidates)
    monkeypatch.setattr(extraction_service, "get_candidate", get_candidate)
    monkeypatch.setattr(extraction_service, "update_candidate", update_candidate)
    monkeypatch.setattr(extraction_service, "reject_candidate", reject_candidate)
    monkeypatch.setattr(extraction_service, "approve_candidate", approve_candidate)
    monkeypatch.setattr(
        extraction_service,
        "list_approved_hashes",
        list_approved_hashes,
    )
    monkeypatch.setattr(
        "app.pipelines.ingestion.retry_document",
        retry_document_fn,
    )
    monkeypatch.setattr(
        "app.api.documents.retry_document",
        retry_document_fn,
    )
    monkeypatch.setattr(
        task_service,
        "create_task",
        lambda user, payload: TaskOut(
            id=uuid4(),
            **payload.model_dump(),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        ),
    )
    monkeypatch.setattr(
        raid_service,
        "create_raid_item",
        lambda user, payload: RaidOut(
            id=uuid4(),
            **payload.model_dump(),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        ),
    )
    monkeypatch.setattr(
        milestone_service,
        "create_milestone",
        lambda user, payload: MilestoneOut(
            id=uuid4(),
            **payload.model_dump(),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        ),
    )

    return {
        "projects": projects,
        "documents": documents,
        "candidates": candidates,
        "tasks": tasks,
    }


def _seed_project(store: dict[str, object], owner: UUID) -> ProjectOut:
    project = ProjectOut(
        id=uuid4(),
        owner_id=owner,
        name="Alpha",
        status=ProjectStatus.ACTIVE,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    store["projects"][str(project.id)] = project  # type: ignore[index]
    return project


def test_upload_txt_manual_reject_and_approve(
    memory_store: dict[str, object],
) -> None:
    owner = uuid4()
    headers = _auth(owner)
    project = _seed_project(memory_store, owner)

    upload = client.post(
        "/api/documents/upload",
        headers=headers,
        data={
            "project_id": str(project.id),
            "category": "sow_contract",
            "description": "SOW sample",
        },
        files=[
            (
                "files",
                (
                    "sow.txt",
                    b"Action: Confirm go-live checklist\nRisk: Late vendor kit\n",
                    "text/plain",
                ),
            ),
        ],
    )
    assert upload.status_code == 201
    body = upload.json()
    assert body["items"]
    assert body["items"][0]["processing_status"] in {"ready", "ready_partial"}

    bad = client.post(
        "/api/documents/upload",
        headers=headers,
        data={
            "project_id": str(project.id),
            "category": "other",
        },
        files=[("files", ("bad.exe", b"MZ123", "application/octet-stream"))],
    )
    assert bad.status_code == 201
    assert bad.json()["items"] == []
    assert bad.json()["errors"][0]["code"] == "unsupported_file_type"

    manual = client.post(
        "/api/documents/manual",
        headers=headers,
        json={
            "project_id": str(project.id),
            "category": "meeting_minutes",
            "title": "Standup",
            "body": "Action: Send weekly status pack\nDecision: Keep Friday cadence",
        },
    )
    assert manual.status_code == 201

    candidates = client.get(
        f"/api/extractions/candidates?project_id={project.id}&status=pending",
        headers=headers,
    )
    assert candidates.status_code == 200
    assert candidates.json()["total"] >= 1


def test_review_approve_reject_and_signed_url(
    memory_store: dict[str, object],
) -> None:
    owner = uuid4()
    other = uuid4()
    headers = _auth(owner)
    project = _seed_project(memory_store, owner)

    upload = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"project_id": str(project.id), "category": "other"},
        files=[
            (
                "files",
                (
                    "notes.txt",
                    b"Action: Book steering committee\n",
                    "text/plain",
                ),
            ),
        ],
    )
    assert upload.status_code == 201
    doc_id = upload.json()["items"][0]["id"]

    listed = client.get(
        f"/api/extractions/candidates?document_id={doc_id}&status=pending",
        headers=headers,
    )
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1
    candidate_id = listed.json()["items"][0]["id"]

    rejected = client.post(
        f"/api/extractions/candidates/{candidate_id}/reject",
        headers=headers,
        json={"review_notes": "Not relevant"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    # New candidate via re-upload of actionable text
    client.post(
        "/api/documents/upload",
        headers=headers,
        data={"project_id": str(project.id), "category": "project_status"},
        files=[
            (
                "files",
                ("status.txt", b"Action: Close RAID item R-12\n", "text/plain"),
            ),
        ],
    )
    cand = client.get(
        f"/api/extractions/candidates?project_id={project.id}&status=pending",
        headers=headers,
    ).json()["items"][0]
    approved = client.post(
        f"/api/extractions/candidates/{cand['id']}/approve",
        headers=headers,
        json={"edits": {"title": "Close RAID item R-12 (edited)"}},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["approved_entity_table"] == "tasks"
    assert approved.json()["approved_entity_id"]

    signed = client.get(f"/api/documents/{doc_id}/download-url", headers=headers)
    assert signed.status_code == 200
    assert "signed.example" in signed.json()["url"]

    foreign = client.get(
        f"/api/documents/{doc_id}/download-url",
        headers=_auth(other),
    )
    assert foreign.status_code == 404


def test_delete_document_removes_upload(memory_store: dict[str, object]) -> None:
    owner = uuid4()
    other = uuid4()
    headers = _auth(owner)
    project = _seed_project(memory_store, owner)

    upload = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"project_id": str(project.id), "category": "other"},
        files=[
            (
                "files",
                ("delete-me.txt", b"Action: Temporary note\n", "text/plain"),
            ),
        ],
    )
    assert upload.status_code == 201
    doc_id = upload.json()["items"][0]["id"]

    forbidden = client.delete(
        f"/api/documents/{doc_id}",
        headers=_auth(other),
    )
    assert forbidden.status_code == 404

    deleted = client.delete(f"/api/documents/{doc_id}", headers=headers)
    assert deleted.status_code == 204

    missing = client.get(f"/api/documents/{doc_id}", headers=headers)
    assert missing.status_code == 404

    listed = client.get(
        f"/api/documents?project_id={project.id}",
        headers=headers,
    )
    assert listed.status_code == 200
    assert all(item["id"] != doc_id for item in listed.json()["items"])
