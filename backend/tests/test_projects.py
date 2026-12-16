from datetime import UTC, datetime
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import AuthenticatedUser
from app.main import app
from app.models.project import ProjectCreate, ProjectOut, ProjectUpdate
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
TEST_SECRET = "phase2-test-jwt-secret"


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
def memory_projects(monkeypatch: pytest.MonkeyPatch) -> dict[str, ProjectOut]:
    store: dict[str, ProjectOut] = {}

    def list_projects(
        user: AuthenticatedUser,
        *,
        query: str | None = None,
        status: str | None = None,
        health: str | None = None,
        include_archived: bool = False,
    ) -> list[ProjectOut]:
        items = [p for p in store.values() if p.owner_id == user.id]
        if not include_archived:
            items = [p for p in items if p.archived_at is None]
        if status:
            items = [p for p in items if p.status.value == status]
        if health:
            items = [p for p in items if p.health.value == health]
        if query:
            needle = query.lower()
            items = [
                p
                for p in items
                if needle in p.name.lower() or needle in (p.client or "").lower()
            ]
        return items

    def get_project(user: AuthenticatedUser, project_id: UUID) -> ProjectOut:
        project = store.get(str(project_id))
        if project is None or project.owner_id != user.id:
            from app.core.errors import AppError

            raise AppError("project_not_found", "Project not found", status_code=404)
        return project

    def create_project(user: AuthenticatedUser, payload: ProjectCreate) -> ProjectOut:
        project = ProjectOut(
            id=uuid4(),
            owner_id=user.id,
            archived_at=None,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
            **payload.model_dump(),
        )
        store[str(project.id)] = project
        return project

    def update_project(
        user: AuthenticatedUser,
        project_id: UUID,
        payload: ProjectUpdate,
    ) -> ProjectOut:
        current = get_project(user, project_id)
        updated = current.model_copy(
            update={
                **payload.model_dump(exclude_unset=True),
                "updated_at": datetime.now(UTC),
            },
        )
        store[str(project_id)] = updated
        return updated

    def archive_project(user: AuthenticatedUser, project_id: UUID) -> ProjectOut:
        current = get_project(user, project_id)
        updated = current.model_copy(
            update={
                "archived_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            },
        )
        store[str(project_id)] = updated
        return updated

    monkeypatch.setattr(project_service, "list_projects", list_projects)
    monkeypatch.setattr(project_service, "get_project", get_project)
    monkeypatch.setattr(project_service, "create_project", create_project)
    monkeypatch.setattr(project_service, "update_project", update_project)
    monkeypatch.setattr(project_service, "archive_project", archive_project)
    monkeypatch.setattr(project_service, "assert_project_owned", get_project)
    monkeypatch.setattr(task_service, "list_tasks", lambda *args, **kwargs: [])
    monkeypatch.setattr(
        raid_service,
        "list_raid_items",
        lambda *args, **kwargs: [],
    )
    monkeypatch.setattr(
        milestone_service,
        "list_milestones",
        lambda *args, **kwargs: [],
    )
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
    return store


def test_projects_require_auth() -> None:
    assert client.get("/api/projects").status_code == 401
    assert client.get("/api/dashboard").status_code == 401


def test_project_crud_archive_and_filters(
    memory_projects: dict[str, ProjectOut],
) -> None:
    owner = uuid4()
    headers = _auth(owner)

    created = client.post(
        "/api/projects",
        headers=headers,
        json={
            "name": "Alpha Transformation",
            "client": "Acme Corp",
            "status": "active",
            "health": "green",
            "category": "Delivery",
        },
    )
    assert created.status_code == 201
    project_id = created.json()["id"]

    client.post(
        "/api/projects",
        headers=headers,
        json={
            "name": "Beta Discovery",
            "client": "Beta LLC",
            "status": "planning",
            "health": "amber",
        },
    )

    listed = client.get("/api/projects", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 2

    filtered = client.get("/api/projects?status=active&q=alpha", headers=headers)
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["name"] == "Alpha Transformation"

    updated = client.patch(
        f"/api/projects/{project_id}",
        headers=headers,
        json={"health": "amber", "notes": "Watch delivery risk"},
    )
    assert updated.status_code == 200
    assert updated.json()["health"] == "amber"
    assert updated.json()["notes"] == "Watch delivery risk"

    archived = client.post(f"/api/projects/{project_id}/archive", headers=headers)
    assert archived.status_code == 200
    assert archived.json()["archived_at"] is not None

    active_only = client.get("/api/projects", headers=headers)
    assert active_only.json()["total"] == 1

    with_archived = client.get("/api/projects?include_archived=true", headers=headers)
    assert with_archived.json()["total"] == 2


def test_foreign_user_cannot_access_project(
    memory_projects: dict[str, ProjectOut],
) -> None:
    owner = uuid4()
    other = uuid4()
    created = client.post(
        "/api/projects",
        headers=_auth(owner),
        json={"name": "Owner Only", "status": "active"},
    )
    project_id = created.json()["id"]

    response = client.get(f"/api/projects/{project_id}", headers=_auth(other))
    assert response.status_code == 404
    assert response.json()["code"] == "project_not_found"


def test_dashboard_uses_project_counts(memory_projects: dict[str, ProjectOut]) -> None:
    owner = uuid4()
    headers = _auth(owner)
    first = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "One", "status": "active", "health": "green"},
    ).json()
    client.post(
        "/api/projects",
        headers=headers,
        json={"name": "Two", "status": "planning", "health": "not_assessed"},
    )

    all_projects = client.get("/api/dashboard", headers=headers)
    assert all_projects.status_code == 200
    body = all_projects.json()
    assert body["projects"]["total"] == 2
    assert body["projects"]["active"] == 1
    assert body["projects"]["by_health"]["green"] == 1
    assert body["tasks"]["available"] is True
    assert body["tasks"]["open"] == 0
    assert body["raid"]["available"] is True
    assert body["raid"]["critical_open"] == 0

    scoped = client.get(
        f"/api/dashboard?project_id={first['id']}",
        headers=headers,
    )
    assert scoped.status_code == 200
    scoped_body = scoped.json()
    assert scoped_body["scope"]["project_id"] == first["id"]
    assert scoped_body["projects"]["total"] == 1
    assert scoped_body["projects"]["by_status"]["active"] == 1


def test_create_project_validation() -> None:
    response = client.post(
        "/api/projects",
        headers=_auth(),
        json={"name": "   "},
    )
    assert response.status_code == 422
