"""OpenAI-compatible chat client: prefers Groq, then OpenAI."""

from __future__ import annotations

from typing import Any, Literal

from app.core.config import get_settings

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
ChatProvider = Literal["groq", "openai"]


def _key_looks_set(value: str) -> bool:
    key = (value or "").strip()
    return bool(key) and not key.startswith("your_")


def groq_configured() -> bool:
    return _key_looks_set(get_settings().groq_api_key)


def openai_chat_configured() -> bool:
    return _key_looks_set(get_settings().openai_api_key)


def chat_llm_configured() -> bool:
    return groq_configured() or openai_chat_configured()


def active_chat_provider() -> ChatProvider | None:
    if groq_configured():
        return "groq"
    if openai_chat_configured():
        return "openai"
    return None


def chat_completion(
    messages: list[dict[str, str]],
    *,
    temperature: float = 0.2,
) -> str:
    """
    Run a chat completion via Groq (preferred) or OpenAI.
    Raises RuntimeError when neither key is configured.
    """
    provider = active_chat_provider()
    if provider is None:
        raise RuntimeError("No chat LLM configured (set GROQ_API_KEY or OPENAI_API_KEY)")

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError(
            "openai package is not installed; add openai to requirements",
        ) from exc

    settings = get_settings()
    if provider == "groq":
        client = OpenAI(
            api_key=settings.groq_api_key,
            base_url=GROQ_BASE_URL,
        )
        model = settings.groq_chat_model or "llama-3.3-70b-versatile"
    else:
        client = OpenAI(api_key=settings.openai_api_key)
        model = settings.openai_chat_model or "gpt-4.1-mini"

    response = client.chat.completions.create(
        model=model,
        messages=messages,  # type: ignore[arg-type]
        temperature=temperature,
    )
    content = response.choices[0].message.content or ""
    return content.strip()


def chat_provider_status() -> dict[str, Any]:
    return {
        "configured": chat_llm_configured(),
        "provider": active_chat_provider(),
        "groq_configured": groq_configured(),
        "openai_configured": openai_chat_configured(),
    }
