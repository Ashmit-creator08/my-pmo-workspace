from dataclasses import dataclass
from functools import lru_cache
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

from app.core.config import Settings, get_settings
from app.core.errors import AppError

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    id: UUID
    email: str | None
    role: str | None
    raw_claims: dict[str, Any]


@lru_cache
def _jwks_client(supabase_url: str) -> PyJWKClient:
    base = supabase_url.rstrip("/")
    return PyJWKClient(f"{base}/auth/v1/.well-known/jwks.json")


def _decode_claims(token: str, settings: Settings) -> dict[str, Any]:
    """Verify Supabase access tokens (ES256 JWKS and legacy HS256 secret)."""
    try:
        header = jwt.get_unverified_header(token)
    except jwt.InvalidTokenError as exc:
        raise AppError(
            "invalid_token",
            "Authentication token is invalid",
            status_code=401,
        ) from exc

    alg = str(header.get("alg") or "")
    try:
        if alg.startswith("ES") or alg.startswith("RS"):
            if not settings.supabase_url:
                raise AppError(
                    "auth_not_configured",
                    "SUPABASE_URL is required to verify asymmetric JWTs",
                    status_code=503,
                )
            key = _jwks_client(settings.supabase_url).get_signing_key_from_jwt(
                token,
            )
            return jwt.decode(
                token,
                key.key,
                algorithms=[alg],
                audience="authenticated",
                leeway=120,
            )

        if not settings.supabase_jwt_secret:
            raise AppError(
                "auth_not_configured",
                "SUPABASE_JWT_SECRET is not configured on the backend",
                status_code=503,
            )
        return jwt.decode(
            token,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
            leeway=120,
        )
    except AppError:
        raise
    except jwt.ExpiredSignatureError as exc:
        raise AppError(
            "token_expired",
            "Authentication token has expired",
            status_code=401,
        ) from exc
    except jwt.ImmatureSignatureError as exc:
        raise AppError(
            "invalid_token",
            "Authentication token is not yet valid (check system clock)",
            status_code=401,
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise AppError(
            "invalid_token",
            "Authentication token is invalid",
            status_code=401,
        ) from exc
    except Exception as exc:  # noqa: BLE001 - JWKS network/parse failures
        raise AppError(
            "invalid_token",
            f"Authentication token verification failed: {exc}",
            status_code=401,
        ) from exc


def decode_access_token(token: str, settings: Settings) -> AuthenticatedUser:
    if not settings.supabase_url and not settings.supabase_jwt_secret:
        raise AppError(
            "auth_not_configured",
            "Supabase auth is not configured on the backend",
            status_code=503,
        )

    claims = _decode_claims(token, settings)

    subject = claims.get("sub")
    if not subject:
        raise AppError(
            "invalid_token",
            "Authentication token is missing subject",
            status_code=401,
        )

    try:
        user_id = UUID(str(subject))
    except ValueError as exc:
        raise AppError(
            "invalid_token",
            "Authentication token subject is not a valid user id",
            status_code=401,
        ) from exc

    return AuthenticatedUser(
        id=user_id,
        email=claims.get("email"),
        role=claims.get("role"),
        raw_claims=claims,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(
            "unauthenticated",
            "Missing or invalid Authorization bearer token",
            status_code=401,
        )
    return decode_access_token(credentials.credentials, settings)
