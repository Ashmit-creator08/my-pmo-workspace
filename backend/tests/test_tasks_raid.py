from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.main import app
from app.models.project import ProjectOut, ProjectStatus
from app.models.task_raid import (
    MilestoneCreate,
    MilestoneOut,
    RaidCreate,
    RaidOut,
    RaidType,
    RaidUpdate,
    TaskCreate,
    TaskOut,
    TaskUpdate,
)
from app.services import (
    commercial_service,
    document_service,
    extraction_service,
    milestone_service,
    process_service,
    project_service,
    raid_service,
    task_service,
)

client = TestClient(app)
TEST_SECRET = "phase3-test-jwt-secret"


@pytest.fixture(autouse=True)
def configure_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_JWT_SECRET", TEST_SECRET)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _token(user_id: UUID | None = None) -> str:
    uid = user_id or uuid4()
    now = datetime.now(UTC)
    return jwt.encode(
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


def _auth(user_id: UUID | None = None) -> dict[str, str]:
    return {"Authorization": f"Bearer {_token(user_id)}"}


@pytest.fixture
def memory_store(monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    projects: dict[str, ProjectOut] = {}
    tasks: dict[str, TaskOut] = {}
    raid_items: dict[str, RaidOut] = {}
    milestones: dict[str, MilestoneOut] = {}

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

    def list_tasks(
        user: AuthenticatedUser,
        *,
        project_id: UUID | None = None,
        query: str | None = None,
        status: str | None = None,
        priority: str | None = None,
        overdue_only: bool = False,
    ) -> list[TaskOut]:
        owned = {p.id for p in list_projects(user, include_archived=True)}
        items = [t for t in tasks.values() if t.project_id in owned]
        if project_id is not None:
            assert_project_owned(user, project_id)
            items = [t for t in items if t.project_id == project_id]
        if status:
            items = [t for t in items if t.status.value == status]
        if priority:
            items = [t for t in items if t.priority.value == priority]
        if query:
            needle = query.lower()
            items = [t for t in items if needle in t.title.lower()]
        if overdue_only:
            items = [t for t in items if t.is_overdue]
        return items

    def create_task(user: AuthenticatedUser, payload: TaskCreate) -> TaskOut:
        assert_project_owned(user, payload.project_id)
        task = TaskOut(
            id=uuid4(),
            is_overdue=bool(
                payload.due_date
                and payload.due_date < date.today()
                and payload.status.value not in {"done", "cancelled"}
            ),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
            **payload.model_dump(),
        )
        tasks[str(task.id)] = task
        return task

    def get_task(user: AuthenticatedUser, task_id: UUID) -> TaskOut:
        task = tasks.get(str(task_id))
        if task is None:
            raise AppError("task_not_found", "Task not found", status_code=404)
        assert_project_owned(user, task.project_id)
        return task

    def update_task(
        user: AuthenticatedUser,
        task_id: UUID,
        payload: TaskUpdate,
    ) -> TaskOut:
        current = get_task(user, task_id)
        updated = current.model_copy(
            update={
                **payload.model_dump(exclude_unset=True),
                "updated_at": datetime.now(UTC),
            },
        )
        updated = updated.model_copy(
            update={
                "is_overdue": bool(
                    updated.due_date
                    and updated.due_date < date.today()
                    and updated.status.value not in {"done", "cancelled"}
                ),
            },
        )
        tasks[str(task_id)] = updated
        return updated

    def delete_task(user: AuthenticatedUser, task_id: UUID) -> None:
        get_task(user, task_id)
        tasks.pop(str(task_id), None)

    def list_raid_items(
        user: AuthenticatedUser,
        *,
        project_id: UUID | None = None,
        query: str | None = None,
        raid_type: str | None = None,
        status: str | None = None,
        severity: str | None = None,
        critical_only: bool = False,
        overdue_only: bool = False,
    ) -> list[RaidOut]:
        owned = {p.id for p in list_projects(user, include_archived=True)}
        items = [r for r in raid_items.values() if r.project_id in owned]
        if project_id is not None:
            assert_project_owned(user, project_id)
            items = [r for r in items if r.project_id == project_id]
        if raid_type:
            items = [r for r in items if r.raid_type.value == raid_type]
        if status:
            items = [r for r in items if r.status.value == status]
        if severity:
            items = [r for r in items if r.severity.value == severity]
        if critical_only:
            items = [r for r in items if r.is_critical]
        if overdue_only:
            items = [r for r in items if r.is_overdue]
        return items

    def create_raid_item(user: AuthenticatedUser, payload: RaidCreate) -> RaidOut:
        assert_project_owned(user, payload.project_id)
        is_critical = (
            payload.raid_type in {RaidType.RISK, RaidType.ISSUE}
            and payload.severity.value == "critical"
            and payload.status.value in {"open", "in_progress"}
        )
        item = RaidOut(
            id=uuid4(),
            is_critical=is_critical,
            is_overdue=bool(
                payload.target_resolution_date
                and payload.target_resolution_date < date.today()
                and payload.status.value not in {"mitigated", "closed"}
            ),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
            **payload.model_dump(),
        )
        raid_items[str(item.id)] = item
        return item

    def get_raid_item(user: AuthenticatedUser, raid_id: UUID) -> RaidOut:
        item = raid_items.get(str(raid_id))
        if item is None:
            raise AppError("raid_not_found", "RAID item not found", status_code=404)
        assert_project_owned(user, item.project_id)
        return item

    def update_raid_item(
        user: AuthenticatedUser,
        raid_id: UUID,
        payload: RaidUpdate,
    ) -> RaidOut:
        current = get_raid_item(user, raid_id)
        updated = current.model_copy(
            update={
                **payload.model_dump(exclude_unset=True),
                "updated_at": datetime.now(UTC),
            },
        )
        updated = updated.model_copy(
            update={
                "is_critical": (
                    updated.raid_type in {RaidType.RISK, RaidType.ISSUE}
                    and updated.severity.value == "critical"
                    and updated.status.value in {"open", "in_progress"}
                ),
                "is_overdue": bool(
                    updated.target_resolution_date
                    and updated.target_resolution_date < date.today()
                    and updated.status.value not in {"mitigated", "closed"}
                ),
            },
        )
        raid_items[str(raid_id)] = updated
        return updated

    def delete_raid_item(user: AuthenticatedUser, raid_id: UUID) -> None:
        get_raid_item(user, raid_id)
        raid_items.pop(str(raid_id), None)

    def list_milestones(
        user: AuthenticatedUser,
        *,
        project_id: UUID | None = None,
        upcoming_only: bool = False,
        limit: int | None = None,
    ) -> list[MilestoneOut]:
        owned = {p.id for p in list_projects(user, include_archived=True)}
        items = [m for m in milestones.values() if m.project_id in owned]
        if project_id is not None:
            assert_project_owned(user, project_id)
            items = [m for m in items if m.project_id == project_id]
        if upcoming_only:
            items = [
                m
                for m in items
                if m.status.value != "completed"
                and (m.due_date is None or m.due_date >= date.today())
            ]
        if limit is not None:
            items = items[:limit]
        return items

    def create_milestone(
        user: AuthenticatedUser,
        payload: MilestoneCreate,
    ) -> MilestoneOut:
        assert_project_owned(user, payload.project_id)
        item = MilestoneOut(
            id=uuid4(),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
            **payload.model_dump(),
        )
        milestones[str(item.id)] = item
        return item

    monkeypatch.setattr(project_service, "list_projects", list_projects)
    monkeypatch.setattr(project_service, "assert_project_owned", assert_project_owned)
    monkeypatch.setattr(task_service, "list_tasks", list_tasks)
    monkeypatch.setattr(task_service, "create_task", create_task)
    monkeypatch.setattr(task_service, "get_task", get_task)
    monkeypatch.setattr(task_service, "update_task", update_task)
    monkeypatch.setattr(task_service, "delete_task", delete_task)
    monkeypatch.setattr(raid_service, "list_raid_items", list_raid_items)
    monkeypatch.setattr(raid_service, "create_raid_item", create_raid_item)
    monkeypatch.setattr(raid_service, "get_raid_item", get_raid_item)
    monkeypatch.setattr(raid_service, "update_raid_item", update_raid_item)
    monkeypatch.setattr(raid_service, "delete_raid_item", delete_raid_item)
    monkeypatch.setattr(milestone_service, "list_milestones", list_milestones)
    monkeypatch.setattr(milestone_service, "create_milestone", create_milestone)
    monkeypatch.setattr(
        process_service,
        "list_process_records",
        lambda *args, **kwargs: [],
    )
    monkeypatch.setattr(
        commercial_service,
        "list_purchase_orders",
        lambda *args, **kwargs: [],
    )
    monkeypatch.setattr(
        commercial_service,
        "list_invoices",
        lambda *args, **kwargs: [],
    )
    monkeypatch.setattr(
        document_service,
        "recent_documents",
        lambda *args, **kwargs: [],
    )
    monkeypatch.setattr(
        document_service,
        "count_processing_alerts",
        lambda *args, **kwargs: 0,
    )
    monkeypatch.setattr(
        extraction_service,
        "list_candidates",
        lambda *args, **kwargs: [],
    )

    return {
        "projects": projects,
        "tasks": tasks,
        "raid": raid_items,
        "milestones": milestones,
    }


def _seed_project(store: dict[str, object], owner: UUID) -> ProjectOut:
    project = ProjectOut(
        id=uuid4(),
        owner_id=owner,
        name="Delivery",
        status=ProjectStatus.ACTIVE,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    projects = store["projects"]
    assert isinstance(projects, dict)
    projects[str(project.id)] = project
    return project


def test_task_crud_filters_and_overdue(memory_store: dict[str, object]) -> None:
    owner = uuid4()
    headers = _auth(owner)
    project = _seed_project(memory_store, owner)

    created = client.post(
        "/api/tasks",
        headers=headers,
        json={
            "project_id": str(project.id),
            "title": "Prepare steering pack",
            "priority": "high",
            "status": "todo",
            "due_date": (date.today() - timedelta(days=1)).isoformat(),
        },
    )
    assert created.status_code == 201
    assert created.json()["is_overdue"] is True
    task_id = created.json()["id"]

    client.post(
        "/api/tasks",
        headers=headers,
        json={
            "project_id": str(project.id),
            "title": "Future task",
            "priority": "medium",
            "status": "todo",
            "due_date": (date.today() + timedelta(days=5)).isoformat(),
        },
    )

    overdue = client.get("/api/tasks?overdue=true", headers=headers)
    assert overdue.status_code == 200
    assert overdue.json()["total"] == 1

    updated = client.patch(
        f"/api/tasks/{task_id}",
        headers=headers,
        json={"status": "done", "completion_date": date.today().isoformat()},
    )
    assert updated.status_code == 200
    assert updated.json()["is_overdue"] is False

    deleted = client.delete(f"/api/tasks/{task_id}", headers=headers)
    assert deleted.status_code == 204


def test_raid_crud_critical_filter(memory_store: dict[str, object]) -> None:
    owner = uuid4()
    headers = _auth(owner)
    project = _seed_project(memory_store, owner)

    critical = client.post(
        "/api/raid",
        headers=headers,
        json={
            "project_id": str(project.id),
            "raid_type": "risk",
            "title": "Key vendor outage",
            "severity": "critical",
            "status": "open",
            "probability": "high",
        },
    )
    assert critical.status_code == 201
    assert critical.json()["is_critical"] is True

    client.post(
        "/api/raid",
        headers=headers,
        json={
            "project_id": str(project.id),
            "raid_type": "assumption",
            "title": "Budget remains",
            "severity": "critical",
            "status": "open",
        },
    )

    filtered = client.get("/api/raid?critical=true", headers=headers)
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["raid_type"] == "risk"


def test_foreign_user_cannot_use_project(memory_store: dict[str, object]) -> None:
    owner = uuid4()
    other = uuid4()
    project = _seed_project(memory_store, owner)
    response = client.post(
        "/api/tasks",
        headers=_auth(other),
        json={
            "project_id": str(project.id),
            "title": "Should fail",
            "status": "todo",
        },
    )
    assert response.status_code == 404


def test_dashboard_reconciles_task_and_raid(memory_store: dict[str, object]) -> None:
    owner = uuid4()
    headers = _auth(owner)
    project = _seed_project(memory_store, owner)

    client.post(
        "/api/tasks",
        headers=headers,
        json={
            "project_id": str(project.id),
            "title": "Late task",
            "status": "todo",
            "due_date": (date.today() - timedelta(days=1)).isoformat(),
        },
    )
    client.post(
        "/api/raid",
        headers=headers,
        json={
            "project_id": str(project.id),
            "raid_type": "issue",
            "title": "Critical issue",
            "severity": "critical",
            "status": "open",
        },
    )
    client.post(
        "/api/milestones",
        headers=headers,
        json={
            "project_id": str(project.id),
            "title": "Go-live",
            "due_date": (date.today() + timedelta(days=10)).isoformat(),
            "status": "upcoming",
        },
    )

    dashboard = client.get("/api/dashboard", headers=headers)
    assert dashboard.status_code == 200
    body = dashboard.json()
    assert body["tasks"]["available"] is True
    assert body["tasks"]["open"] == 1
    assert body["tasks"]["overdue"] == 1
    assert body["raid"]["available"] is True
    assert body["raid"]["critical_open"] == 1
    assert body["milestones"]["available"] is True
    assert len(body["milestones"]["upcoming"]) == 1
