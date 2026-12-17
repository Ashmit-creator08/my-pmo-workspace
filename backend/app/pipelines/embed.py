"""Embedding client: local fastembed (default), optional OpenAI, offline mock."""

from __future__ import annotations

import hashlib
import logging
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

from app.core.config import get_settings

# Matches BAAI/bge-small-en-v1.5 (same stack as the mutual-fund RAG project).
EMBEDDING_DIMENSIONS = 384
LOCAL_EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
Provider = Literal["local", "openai", "mock"]

logger = logging.getLogger(__name__)

_SECRET_PATTERNS = (
    re.compile(r"(?i)sk-[a-z0-9\-_]{10,}"),
    re.compile(r"(?i)api[_-]?key\s*[:=]\s*\S+"),
    re.compile(r"(?i)bearer\s+[a-z0-9\-._~+/]+=*"),
)


@dataclass
class EmbeddingResult:
    vector: list[float]
    model: str
    dimensions: int
    provider: Provider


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
    Not a substitute for live quality — labeled provider='mock'.
    """
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    values: list[float] = []
    seed = digest
    while len(values) < dimensions:
        seed = hashlib.sha256(seed).digest()
        for i in range(0, len(seed), 2):
            if len(values) >= dimensions:
                break
            raw = int.from_bytes(seed[i : i + 2], "big")
            values.append((raw / 65535.0) * 2.0 - 1.0)
    return _l2_normalize(values)


def openai_configured() -> bool:
    key = (get_settings().openai_api_key or "").strip()
    return bool(key) and not key.startswith("your_")


def local_embeddings_available() -> bool:
    try:
        import fastembed  # noqa: F401
    except ImportError:
        return False
    return True


def embeddings_available() -> bool:
    """True when production indexing/search can create live vectors."""
    return local_embeddings_available() or openai_configured()


@lru_cache(maxsize=1)
def _get_local_embedder():
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=LOCAL_EMBEDDING_MODEL)


def warm_local_embedder() -> None:
    """Download/load the local model once (startup or first request)."""
    if not local_embeddings_available():
        return
    _get_local_embedder()
    logger.info("local_embedder_ready model=%s dims=%s", LOCAL_EMBEDDING_MODEL, EMBEDDING_DIMENSIONS)


def embed_texts(
    texts: list[str],
    *,
    model: str | None = None,
    allow_mock: bool = True,
    is_query: bool = False,
) -> list[EmbeddingResult]:
    """
    Embed one or more texts.

    Production (allow_mock=False): local fastembed → OpenAI (384-d) → error.
    Tests (allow_mock=True): deterministic mock vectors.
    """
    if not texts:
        return []

    if not allow_mock:
        if local_embeddings_available():
            return _embed_local(texts, is_query=is_query)
        if openai_configured():
            model_name = model or get_settings().openai_embedding_model or "text-embedding-3-small"
            return _embed_openai(texts, model=model_name)
        raise RuntimeError(
            "No embedding provider available; install fastembed or set OPENAI_API_KEY"
        )

    model_name = model or LOCAL_EMBEDDING_MODEL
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
    is_query: bool = False,
) -> EmbeddingResult:
    return embed_texts(
        [text],
        model=model,
        allow_mock=allow_mock,
        is_query=is_query,
    )[0]


def _embed_local(texts: list[str], *, is_query: bool) -> list[EmbeddingResult]:
    payloads = (
        [f"{BGE_QUERY_PREFIX}{text}" for text in texts] if is_query else list(texts)
    )
    model = _get_local_embedder()
    vectors: list[list[float]] = []
    for vec in model.embed(payloads):
        if hasattr(vec, "tolist"):
            values = [float(x) for x in vec.tolist()]
        else:
            values = [float(x) for x in vec]
        if len(values) != EMBEDDING_DIMENSIONS:
            raise RuntimeError(
                f"Unexpected local embedding size {len(values)}; "
                f"expected {EMBEDDING_DIMENSIONS}"
            )
        vectors.append(_l2_normalize(values))
    return [
        EmbeddingResult(
            vector=vector,
            model=LOCAL_EMBEDDING_MODEL,
            dimensions=EMBEDDING_DIMENSIONS,
            provider="local",
        )
        for vector in vectors
    ]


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
        dimensions=EMBEDDING_DIMENSIONS,
        encoding_format="float",
    )
    by_index = {item.index: item.embedding for item in response.data}
    results: list[EmbeddingResult] = []
    for i in range(len(texts)):
        vector = list(by_index[i])
        if len(vector) != EMBEDDING_DIMENSIONS:
            raise RuntimeError(
                f"Unexpected OpenAI embedding size {len(vector)}; "
                f"expected {EMBEDDING_DIMENSIONS}"
            )
        results.append(
            EmbeddingResult(
                vector=vector,
                model=model,
                dimensions=len(vector),
                provider="openai",
            )
        )
    return results
