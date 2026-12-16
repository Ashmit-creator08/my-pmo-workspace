from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app, create_app

client = TestClient(app)


def test_health_check_returns_ok() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] in {"ok", "degraded"}
    assert payload["service"] == "My PMO Workspace API"
    assert "llm" in payload
    assert "chat" in payload["llm"]
    assert "embeddings" in payload["llm"]
    assert "cors_origins_configured" in payload
    assert response.headers.get("x-request-id")


def test_ready_endpoint_exists() -> None:
    response = client.get("/api/health/ready")
    assert response.status_code in {200, 503}
    payload = response.json()
    assert "ready" in payload
    assert "reasons" in payload


def test_root_points_to_health() -> None:
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["health"] == "/api/health"
    assert body["ready"] == "/api/health/ready"


def test_production_ready_requires_cors(monkeypatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("CORS_ORIGINS", "")
    get_settings.cache_clear()
    local = TestClient(create_app())
    response = local.get("/api/health/ready")
    assert response.status_code == 503
    assert "cors_origins_empty" in response.json()["reasons"]
