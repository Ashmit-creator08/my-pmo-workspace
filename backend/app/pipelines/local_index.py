"""
Local JSON index for chunk/embedding verification without Supabase.

Not a production vector store. Production path uses pgvector (see migrations).
"""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.pipelines.chunking import TextChunk, chunk_text
from app.pipelines.embed import EmbeddingResult, embed_texts, openai_configured
from app.pipelines.extractors import extract_text

DEFAULT_STORE_DIR = Path(__file__).resolve().parents[2] / ".rag_verify_store"


@dataclass
class IndexedChunkRecord:
    chunk_id: str
    document_id: str
    project_id: str
    chunk_index: int
    locator: str
    locator_extra: dict[str, Any]
    content_preview: str
    content_chars: int
    approx_tokens: int
    embedding_model: str
    embedding_dimensions: int
    embedding_provider: str
    embedding_present: bool
    embedding_preview: list[float] = field(default_factory=list)
    error: str | None = None


@dataclass
class IndexedDocumentRecord:
    document_id: str
    project_id: str
    filename: str
    category: str
    source_path: str
    chunk_count: int
    failed_chunks: int
    embedding_model: str
    embedding_provider: str
    embedding_dimensions: int
    indexed_at: str
    chunks: list[IndexedChunkRecord] = field(default_factory=list)
    error: str | None = None


def _preview_text(text: str, limit: int = 180) -> str:
    flat = " ".join(text.split())
    if len(flat) <= limit:
        return flat
    return flat[: limit - 1] + "…"


def _preview_vector(vector: list[float], n: int = 6) -> list[float]:
    return [round(v, 6) for v in vector[:n]]


def index_document_bytes(
    *,
    filename: str,
    data: bytes,
    project_id: str,
    document_id: str | None = None,
    category: str = "sow_contract",
    source_path: str = "",
    allow_mock_embeddings: bool = True,
    store_vectors: bool = False,
) -> IndexedDocumentRecord:
    """Extract → chunk → embed one document into an in-memory record."""
    doc_id = document_id or str(uuid.uuid4())
    extension = Path(filename).suffix.lstrip(".") or "txt"
    indexed_at = datetime.now(UTC).isoformat()

    try:
        extraction = extract_text(extension, data)
    except Exception as exc:  # noqa: BLE001
        return IndexedDocumentRecord(
            document_id=doc_id,
            project_id=project_id,
            filename=filename,
            category=category,
            source_path=source_path,
            chunk_count=0,
            failed_chunks=0,
            embedding_model="",
            embedding_provider="",
            embedding_dimensions=0,
            indexed_at=indexed_at,
            error=f"extraction_failed: {exc}",
        )

    if not (extraction.text or "").strip():
        return IndexedDocumentRecord(
            document_id=doc_id,
            project_id=project_id,
            filename=filename,
            category=category,
            source_path=source_path,
            chunk_count=0,
            failed_chunks=0,
            embedding_model="",
            embedding_provider="",
            embedding_dimensions=0,
            indexed_at=indexed_at,
            error=extraction.unsupported_reason or "no_extractable_text",
        )

    chunks: list[TextChunk] = chunk_text(
        extraction.text,
        section_map=extraction.section_map or None,
    )
    if not chunks:
        return IndexedDocumentRecord(
            document_id=doc_id,
            project_id=project_id,
            filename=filename,
            category=category,
            source_path=source_path,
            chunk_count=0,
            failed_chunks=0,
            embedding_model="",
            embedding_provider="",
            embedding_dimensions=0,
            indexed_at=indexed_at,
            error="chunking_produced_zero_chunks",
        )

    records: list[IndexedChunkRecord] = []
    failed = 0
    model_name = ""
    provider = ""
    dimensions = 0

    try:
        embeddings: list[EmbeddingResult] = embed_texts(
            [c.content for c in chunks],
            allow_mock=allow_mock_embeddings,
        )
    except Exception as exc:  # noqa: BLE001
        failed = len(chunks)
        return IndexedDocumentRecord(
            document_id=doc_id,
            project_id=project_id,
            filename=filename,
            category=category,
            source_path=source_path,
            chunk_count=len(chunks),
            failed_chunks=failed,
            embedding_model="",
            embedding_provider="",
            embedding_dimensions=0,
            indexed_at=indexed_at,
            chunks=[
                IndexedChunkRecord(
                    chunk_id=str(uuid.uuid4()),
                    document_id=doc_id,
                    project_id=project_id,
                    chunk_index=c.chunk_index,
                    locator=c.locator,
                    locator_extra=c.locator_extra,
                    content_preview=_preview_text(c.content),
                    content_chars=c.char_count,
                    approx_tokens=c.approx_tokens,
                    embedding_model="",
                    embedding_dimensions=0,
                    embedding_provider="",
                    embedding_present=False,
                    error=f"embed_failed: {exc}",
                )
                for c in chunks
            ],
            error=f"embed_batch_failed: {exc}",
        )

    for chunk, emb in zip(chunks, embeddings, strict=True):
        model_name = emb.model
        provider = emb.provider
        dimensions = emb.dimensions
        present = bool(emb.vector) and emb.dimensions > 0
        if not present:
            failed += 1
        records.append(
            IndexedChunkRecord(
                chunk_id=str(uuid.uuid4()),
                document_id=doc_id,
                project_id=project_id,
                chunk_index=chunk.chunk_index,
                locator=chunk.locator,
                locator_extra=chunk.locator_extra,
                content_preview=_preview_text(chunk.content),
                content_chars=chunk.char_count,
                approx_tokens=chunk.approx_tokens,
                embedding_model=emb.model,
                embedding_dimensions=emb.dimensions,
                embedding_provider=emb.provider,
                embedding_present=present,
                embedding_preview=_preview_vector(emb.vector) if present else [],
                error=None if present else "empty_embedding",
            )
        )
        if store_vectors and present:
            # Keep full vectors only when explicitly requested (debug dumps).
            records[-1].locator_extra = {
                **chunk.locator_extra,
                "_vector_stored_locally": True,
            }

    return IndexedDocumentRecord(
        document_id=doc_id,
        project_id=project_id,
        filename=filename,
        category=category,
        source_path=source_path,
        chunk_count=len(records),
        failed_chunks=failed,
        embedding_model=model_name,
        embedding_provider=provider,
        embedding_dimensions=dimensions,
        indexed_at=indexed_at,
        chunks=records,
        error=None if failed == 0 else f"{failed}_chunks_missing_embeddings",
    )


def save_index(documents: list[IndexedDocumentRecord], store_dir: Path) -> Path:
    store_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "openai_configured": openai_configured(),
        "note": (
            "Local verification index only. Production embeddings live in "
            "Supabase pgvector document_chunks — not written by this store."
        ),
        "documents": [asdict(doc) for doc in documents],
    }
    path = store_dir / "index.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def load_index(store_dir: Path) -> dict[str, Any]:
    path = store_dir / "index.json"
    if not path.exists():
        return {"documents": []}
    return json.loads(path.read_text(encoding="utf-8"))
