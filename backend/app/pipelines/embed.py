"""OpenAI embedding client with an explicit offline mock for verification."""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from typing import Literal

from app.core.config import get_settings

EMBEDDING_DIMENSIONS = 1536
Provider = Literal["openai", "mock"]


@dataclass
class EmbeddingResult:
    vector: list[float]
    model: str
    dimensions: int
    provider: Provider


_SECRET_PATTERNS = (
    re.compile(r"(?i)sk-[a-z0-9\-_]{10,}"),
    re.compile(r"(?i)api[_-]?key\s*[:=]\s*\S+"),
    re.compile(r"(?i)bearer\s+[a-z0-9\-._~+/]+=*"),
)


def redact_secrets(text: str) -> str:
    """Strip accidental secret-shaped substrings from debug output."""
    redacted = text
    for pattern in _SECRET_PATTERNS:
        redacted = pattern.sub("[redacted]", redacted)
    return redacted


def _l2_normalize(values: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in values))
    if norm == 0:
        return values
    return [v / norm for v in values]


def mock_embedding(text: str, *, dimensions: int = EMBEDDING_DIMENSIONS) -> list[float]:
    """
    Deterministic pseudo-embedding for offline verification.
    Not a substitute for OpenAI quality — labeled provider='mock'.
    """
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    values: list[float] = []
    seed = digest
    while len(values) < dimensions:
        seed = hashlib.sha256(seed).digest()
        for i in range(0, len(seed), 2):
            if len(values) >= dimensions:
                break
            # Map two bytes to [-1, 1]
            raw = int.from_bytes(seed[i : i + 2], "big")
            values.append((raw / 65535.0) * 2.0 - 1.0)
    return _l2_normalize(values)


def openai_configured() -> bool:
    key = (get_settings().openai_api_key or "").strip()
    return bool(key) and not key.startswith("your_")


def embed_texts(
    texts: list[str],
    *,
    model: str | None = None,
    allow_mock: bool = True,
) -> list[EmbeddingResult]:
    """
    Embed one or more texts.
    Uses OpenAI when OPENAI_API_KEY is set; otherwise mock if allow_mock.
    """
    if not texts:
        return []
    settings = get_settings()
    model_name = model or settings.openai_embedding_model or "text-embedding-3-small"

    if openai_configured():
        return _embed_openai(texts, model=model_name)

    if not allow_mock:
        raise RuntimeError(
            "OPENAI_API_KEY is not configured; cannot create live embeddings"
        )

    return [
        EmbeddingResult(
            vector=mock_embedding(text),
            model=f"mock:{model_name}",
            dimensions=EMBEDDING_DIMENSIONS,
            provider="mock",
        )
        for text in texts
    ]


def embed_text(
    text: str,
    *,
    model: str | None = None,
    allow_mock: bool = True,
) -> EmbeddingResult:
    return embed_texts([text], model=model, allow_mock=allow_mock)[0]


def _embed_openai(texts: list[str], *, model: str) -> list[EmbeddingResult]:
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError(
            "openai package is not installed; add openai to requirements"
        ) from exc

    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key)
    response = client.embeddings.create(
        model=model,
        input=texts,
        encoding_format="float",
    )
    by_index = {item.index: item.embedding for item in response.data}
    results: list[EmbeddingResult] = []
    for i in range(len(texts)):
        vector = list(by_index[i])
        results.append(
            EmbeddingResult(
                vector=vector,
                model=model,
                dimensions=len(vector),
                provider="openai",
            )
        )
    return results
