from datetime import UTC, datetime
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.main import app
from app.models.process import (
    ProcessRecordCreate,
    ProcessRecordOut,
    ProcessRecordType,
    ProcessRecordUpdate,
)
from app.models.project import ProjectOut, ProjectStatus
from app.models.task_raid import RaidOut, RaidStatus, RaidType, Severity
from app.services import process_service, project_service, raid_service

client = TestClient(app)
TEST_SECRET = "phase4-test-jwt-secret"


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
    records: dict[str, ProcessRecordOut] = {}
    raid_items: dict[str, RaidOut] = {}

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

    def get_raid_item(user: AuthenticatedUser, raid_id: UUID) -> RaidOut:
        item = raid_items.get(str(raid_id))
        if item is None:
            raise AppError("raid_not_found", "RAID item not found", status_code=404)
        assert_project_owned(user, item.project_id)
        return item

    def list_process_records(
        user: AuthenticatedUser,
        *,
        project_id: UUID | None = None,
        query: str | None = None,
        record_type: str | None = None,
        status: str | None = None,
        priority: str | None = None,
    ) -> list[ProcessRecordOut]:
        owned = {p.id for p in list_projects(user, include_archived=True)}
        items = [r for r in records.values() if r.project_id in owned]
        if project_id is not None:
            assert_project_owned(user, project_id)
            items = [r for r in items if r.project_id == project_id]
        if record_type:
            items = [r for r in items if r.record_type.value == record_type]
        if status:
            items = [r for r in items if r.status.value == status]
        if priority:
            items = [r for r in items if r.priority.value == priority]
        if query:
            needle = query.lower()
            items = [r for r in items if needle in r.title.lower()]
        return items

    def create_process_record(
        user: AuthenticatedUser,
        payload: ProcessRecordCreate,
    ) -> ProcessRecordOut:
        assert_project_owned(user, payload.project_id)
        if payload.linked_raid_id is not None:
            issue = get_raid_item(user, payload.linked_raid_id)
            if issue.raid_type != RaidType.ISSUE:
                raise AppError(
                    "linked_issue_type_invalid",
                    "Linked RAID item must be an issue",
                    status_code=422,
                )
            if issue.project_id != payload.project_id:
                raise AppError(
                    "linked_issue_project_mismatch",
                    "Linked issue must belong to the same project",
                    status_code=422,
                )
            if payload.record_type not in {
                ProcessRecordType.GAP,
                ProcessRecordType.RCA,
            }:
                raise AppError(
                    "invalid_linked_issue",
                    "Only process gaps and RCA records can link to an issue",
                    status_code=422,
                )
        record = ProcessRecordOut(
            id=uuid4(),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
            **payload.model_dump(),
        )
        records[str(record.id)] = record
        return record

    def get_process_record(
        user: AuthenticatedUser,
        record_id: UUID,
    ) -> ProcessRecordOut:
        record = records.get(str(record_id))
        if record is None:
            raise AppError(
                "process_not_found",
                "Process record not found",
                status_code=404,
            )
        assert_project_owned(user, record.project_id)
        return record

    def update_process_record(
        user: AuthenticatedUser,
        record_id: UUID,
        payload: ProcessRecordUpdate,
    ) -> ProcessRecordOut:
        current = get_process_record(user, record_id)
        updated = current.model_copy(
            update={
                **payload.model_dump(exclude_unset=True),
                "updated_at": datetime.now(UTC),
            },
        )
        records[str(record_id)] = updated
        return updated

    def delete_process_record(user: AuthenticatedUser, record_id: UUID) -> None:
        get_process_record(user, record_id)
        records.pop(str(record_id), None)

    monkeypatch.setattr(project_service, "list_projects", list_projects)
    monkeypatch.setattr(project_service, "assert_project_owned", assert_project_owned)
    monkeypatch.setattr(raid_service, "get_raid_item", get_raid_item)
    monkeypatch.setattr(process_service, "list_process_records", list_process_records)
    monkeypatch.setattr(process_service, "create_process_record", create_process_record)
    monkeypatch.setattr(process_service, "get_process_record", get_process_record)
    monkeypatch.setattr(process_service, "update_process_record", update_process_record)
    monkeypatch.setattr(process_service, "delete_process_record", delete_process_record)

    return {"projects": projects, "records": records, "raid": raid_items}


def _seed_project(store: dict[str, object], owner: UUID) -> ProjectOut:
    project = ProjectOut(
        id=uuid4(),
        owner_id=owner,
        name="Ops",
        status=ProjectStatus.ACTIVE,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    projects = store["projects"]
    assert isinstance(projects, dict)
    projects[str(project.id)] = project
    return project


def test_process_crud_and_type_filters(memory_store: dict[str, object]) -> None:
    owner = uuid4()
    headers = _auth(owner)
    project = _seed_project(memory_store, owner)

    for record_type, title in [
        ("sop", "Change control SOP"),
        ("gap", "Missing handover checklist"),
        ("rca", "Late release RCA"),
        ("capa", "Add peer review CAPA"),
        ("improvement", "Automate status pack"),
        ("lesson", "Confirm owners early"),
    ]:
        response = client.post(
            "/api/process",
            headers=headers,
            json={
                "project_id": str(project.id),
                "record_type": record_type,
                "title": title,
                "priority": "medium",
                "status": "open",
            },
        )
        assert response.status_code == 201

    listed = client.get("/api/process", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 6

    gaps = client.get("/api/process?record_type=gap&q=handover", headers=headers)
    assert gaps.status_code == 200
    assert gaps.json()["total"] == 1
    record_id = gaps.json()["items"][0]["id"]

    updated = client.patch(
        f"/api/process/{record_id}",
        headers=headers,
        json={"status": "in_progress", "notes": "Owner assigned"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "in_progress"

    deleted = client.delete(f"/api/process/{record_id}", headers=headers)
    assert deleted.status_code == 204


def test_gap_can_link_to_issue(memory_store: dict[str, object]) -> None:
    owner = uuid4()
    headers = _auth(owner)
    project = _seed_project(memory_store, owner)
    issue = RaidOut(
        id=uuid4(),
        project_id=project.id,
        raid_type=RaidType.ISSUE,
        title="Handover failures",
        severity=Severity.HIGH,
        status=RaidStatus.OPEN,
    )
    raid = memory_store["raid"]
    assert isinstance(raid, dict)
    raid[str(issue.id)] = issue

    created = client.post(
        "/api/process",
        headers=headers,
        json={
            "project_id": str(project.id),
            "record_type": "rca",
            "title": "RCA for handover failures",
            "linked_raid_id": str(issue.id),
            "status": "open",
        },
    )
    assert created.status_code == 201
    assert created.json()["linked_raid_id"] == str(issue.id)


def test_foreign_user_cannot_create_process(
    memory_store: dict[str, object],
) -> None:
    owner = uuid4()
    other = uuid4()
    project = _seed_project(memory_store, owner)
    response = client.post(
        "/api/process",
        headers=_auth(other),
        json={
            "project_id": str(project.id),
            "record_type": "sop",
            "title": "Should fail",
        },
    )
    assert response.status_code == 404
