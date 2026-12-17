from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

# Dev-only: any Vite/local origin on loopback (ISS-003).
LOCALHOST_ORIGIN_REGEX = r"https?://(localhost|127\.0\.0\.1)(:\d+)?"

_DEFAULT_DEV_CORS = (
    "http://localhost:5173,http://127.0.0.1:5173,"
    "http://localhost:5174,http://127.0.0.1:5174,"
    "http://localhost:5175,http://127.0.0.1:5175,"
    "http://localhost:5176,http://127.0.0.1:5176,"
    "http://localhost:5177,http://127.0.0.1:5177,"
    "http://localhost:5178,http://127.0.0.1:5178"
)


def _is_loopback_origin(origin: str) -> bool:
    lowered = origin.lower()
    return "://localhost" in lowered or "://127.0.0.1" in lowered


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "My PMO Workspace API"
    app_env: str = "development"
    api_prefix: str = "/api"
    log_level: str = "INFO"
    # Empty in production: set CORS_ORIGINS explicitly to the Vercel origin(s).
    # Development falls back to local Vite ports when unset.
    cors_origins: str = ""
    # When true (and not development), enable /docs and /redoc.
    expose_api_docs: bool = False

    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""
    openai_api_key: str = ""
    openai_chat_model: str = "gpt-4.1-mini"
    # Optional OpenAI fallback; production default is local bge-small (384-d).
    openai_embedding_model: str = "text-embedding-3-small"
    # Groq (OpenAI-compatible) — preferred for Copilot / report commentary chat.
    groq_api_key: str = ""
    groq_chat_model: str = "openai/gpt-oss-20b"
    max_upload_bytes: int = 20_971_520

    @property
    def is_dev_environment(self) -> bool:
        return self.app_env.strip().lower() in {"development", "dev", "local"}

    @property
    def api_docs_enabled(self) -> bool:
        return self.is_dev_environment or self.expose_api_docs

    @property
    def cors_origin_list(self) -> list[str]:
        raw = self.cors_origins.strip()
        if not raw and self.is_dev_environment:
            raw = _DEFAULT_DEV_CORS

        configured = [
            origin.strip()
            for origin in raw.split(",")
            if origin.strip()
        ]
        if not self.is_dev_environment:
            # Production: never accidentally allow loopback defaults.
            configured = [o for o in configured if not _is_loopback_origin(o)]

        seen: set[str] = set()
        result: list[str] = []
        for origin in configured:
            if origin not in seen:
                seen.add(origin)
                result.append(origin)
        return result


@lru_cache
def get_settings() -> Settings:
    return Settings()
