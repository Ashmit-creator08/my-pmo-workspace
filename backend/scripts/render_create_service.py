"""Create Render web service from local backend/.env (secrets not printed)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RENDER = ROOT / "tools" / "render" / "render.exe"
ENV_PATH = ROOT / "backend" / ".env"

KEYS = [
    "APP_NAME",
    "APP_ENV",
    "API_PREFIX",
    "LOG_LEVEL",
    "EXPOSE_API_DOCS",
    "PYTHON_VERSION",
    "CORS_ORIGINS",
    "SUPABASE_URL",
    "SUPABASE_SERVICE_ROLE_KEY",
    "SUPABASE_JWT_SECRET",
    "GROQ_API_KEY",
    "GROQ_CHAT_MODEL",
    "OPENAI_API_KEY",
    "OPENAI_CHAT_MODEL",
    "OPENAI_EMBEDDING_MODEL",
    "MAX_UPLOAD_BYTES",
]


def load_env(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        data[key] = value
    return data


def redact(text: str, env: dict[str, str]) -> str:
    out = text
    for key in (
        "SUPABASE_SERVICE_ROLE_KEY",
        "SUPABASE_JWT_SECRET",
        "GROQ_API_KEY",
        "OPENAI_API_KEY",
    ):
        value = env.get(key, "")
        if value and len(value) > 8:
            out = out.replace(value, "[REDACTED]")
    return out


def main() -> int:
    if not RENDER.exists():
        print("Render CLI missing:", RENDER)
        return 2
    if not ENV_PATH.exists():
        print("Missing backend/.env")
        return 2

    env = load_env(ENV_PATH)
    env["APP_ENV"] = "production"
    env["EXPOSE_API_DOCS"] = "false"
    env["PYTHON_VERSION"] = "3.12.8"
    env.setdefault("LOG_LEVEL", "INFO")
    cors = env.get("CORS_ORIGINS", "")
    if (
        not cors
        or "localhost" in cors.lower()
        or "127.0.0.1" in cors
    ):
        env["CORS_ORIGINS"] = "https://placeholder.invalid"

    start = (
        "uvicorn app.main:app --host 0.0.0.0 --port $PORT "
        "--proxy-headers --forwarded-allow-ips='*'"
    )
    cmd = [
        str(RENDER),
        "services",
        "create",
        "--name",
        "my-pmo-workspace-api",
        "--type",
        "web_service",
        "--repo",
        "https://github.com/Ashmit-creator08/my-pmo-workspace",
        "--branch",
        "main",
        "--runtime",
        "python",
        "--root-directory",
        "backend",
        "--build-command",
        "pip install -r requirements.txt",
        "--start-command",
        start,
        "--health-check-path",
        "/api/health",
        "--plan",
        "free",
        "--region",
        "oregon",
        "--auto-deploy",
        "--confirm",
        "-o",
        "json",
    ]
    for key in KEYS:
        cmd.extend(["--env-var", f"{key}={env.get(key, '')}"])

    print(
        "Creating service with keys:",
        [k for k in KEYS if (env.get(k) or "").strip()],
    )
    result = subprocess.run(cmd, capture_output=True, text=True)
    print("EXIT", result.returncode)
    combined = (result.stdout or "") + "\n" + (result.stderr or "")
    print(redact(combined, env)[:5000])
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
