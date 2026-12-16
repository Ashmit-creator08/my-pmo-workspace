from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import decode_access_token
from app.main import app, create_app

client = TestClient(app)
TEST_SECRET = "phase1-test-jwt-secret"


@pytest.fixture(autouse=True)
def configure_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_JWT_SECRET", TEST_SECRET)
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _make_token(*, expired: bool = False, subject: str | None = None) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": subject or str(uuid4()),
        "email": "owner@example.com",
        "role": "authenticated",
        "aud": "authenticated",
        "iat": now,
        "exp": now + timedelta(minutes=-5 if expired else 30),
    }
    return jwt.encode(payload, TEST_SECRET, algorithm="HS256")


def test_me_requires_auth() -> None:
    response = client.get("/api/me")
    assert response.status_code == 401
    body = response.json()
    assert body["code"] == "unauthenticated"


def test_me_rejects_invalid_token() -> None:
    response = client.get(
        "/api/me",
        headers={"Authorization": "Bearer not-a-real-token"},
    )
    assert response.status_code == 401
    assert response.json()["code"] == "invalid_token"


def test_me_rejects_expired_token() -> None:
    token = _make_token(expired=True)
    response = client.get(
        "/api/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401
    assert response.json()["code"] == "token_expired"


def test_me_accepts_valid_token_without_database() -> None:
    user_id = uuid4()
    token = _make_token(subject=str(user_id))
    response = client.get(
        "/api/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["id"] == str(user_id)
    assert body["user"]["email"] == "owner@example.com"
    assert body["settings"]["currency"] == "USD"
    assert body["database"]["configured"] is False


def test_health_reports_supabase_status() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "supabase" in body
    assert body["supabase"]["jwt_configured"] is True


def test_cryptography_available_for_es256() -> None:
    """ISS-002: ES256 verification requires the cryptography package."""
    import cryptography

    assert cryptography.__version__


def test_decode_accepts_es256_via_jwks(monkeypatch: pytest.MonkeyPatch) -> None:
    """ISS-001: asymmetric Supabase tokens verify through JWKS."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    user_id = uuid4()
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "email": "es256@example.com",
            "role": "authenticated",
            "aud": "authenticated",
            "iat": now,
            "exp": now + timedelta(minutes=30),
        },
        private_key,
        algorithm="ES256",
        headers={"kid": "test-kid"},
    )

    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "")
    get_settings.cache_clear()

    class _FakeJwks:
        def get_signing_key_from_jwt(self, _token: str) -> SimpleNamespace:
            return SimpleNamespace(key=public_key)

    monkeypatch.setattr(
        "app.core.security._jwks_client",
        lambda _url: _FakeJwks(),
    )

    user = decode_access_token(token, get_settings())
    assert user.id == user_id
    assert user.email == "es256@example.com"


def test_dev_cors_allows_unlisted_localhost_port(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ISS-003: development accepts any localhost Vite port via regex."""
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    get_settings.cache_clear()
    local = TestClient(create_app())
    response = local.options(
        "/api/health",
        headers={
            "Origin": "http://127.0.0.1:5199",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.headers.get("access-control-allow-origin") == (
        "http://127.0.0.1:5199"
    )


def test_prod_cors_rejects_unlisted_origin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("CORS_ORIGINS", "https://app.example.com")
    get_settings.cache_clear()
    local = TestClient(create_app())
    response = local.options(
        "/api/health",
        headers={
            "Origin": "http://127.0.0.1:5199",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.headers.get("access-control-allow-origin") != (
        "http://127.0.0.1:5199"
    )


def test_prod_cors_strips_loopback_origins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv(
        "CORS_ORIGINS",
        "http://localhost:5173,https://app.example.com",
    )
    get_settings.cache_clear()
    settings = get_settings()
    assert settings.cors_origin_list == ["https://app.example.com"]


def test_prod_docs_disabled_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("CORS_ORIGINS", "https://app.example.com")
    monkeypatch.setenv("EXPOSE_API_DOCS", "false")
    get_settings.cache_clear()
    local = TestClient(create_app())
    assert local.get("/docs").status_code == 404
    assert local.get("/openapi.json").status_code == 404
