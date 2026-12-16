"""Groq / OpenAI chat client selection tests."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core.config import get_settings
from app.pipelines import chat_llm


@pytest.fixture(autouse=True)
def clear_settings() -> None:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_prefers_groq_when_both_keys_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key")
    monkeypatch.setenv("OPENAI_API_KEY", "sk_test_key")
    get_settings.cache_clear()
    assert chat_llm.groq_configured() is True
    assert chat_llm.active_chat_provider() == "groq"


def test_falls_back_to_openai_when_groq_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "sk_test_key")
    get_settings.cache_clear()
    assert chat_llm.active_chat_provider() == "openai"


def test_chat_completion_uses_groq_base_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key")
    monkeypatch.setenv("GROQ_CHAT_MODEL", "openai/gpt-oss-20b")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()

    captured: dict = {}

    class _FakeCompletions:
        def create(self, **kwargs):  # noqa: ANN003
            captured["create"] = kwargs
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))],
            )

    class _FakeClient:
        def __init__(self, *, api_key: str, base_url: str | None = None) -> None:
            captured["api_key"] = api_key
            captured["base_url"] = base_url
            self.chat = SimpleNamespace(completions=_FakeCompletions())

    monkeypatch.setattr("openai.OpenAI", _FakeClient)

    text = chat_llm.chat_completion(
        [{"role": "user", "content": "hi"}],
        temperature=0.1,
    )
    assert text == "ok"
    assert captured["api_key"] == "gsk_test_key"
    assert captured["base_url"] == chat_llm.GROQ_BASE_URL
    assert captured["create"]["model"] == "openai/gpt-oss-20b"
