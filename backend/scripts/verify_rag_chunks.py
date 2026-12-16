#!/usr/bin/env python3
"""
Safe verification of chunking + embeddings against sample documents.

Never prints API keys or full document bodies. Uses a local JSON store
(not Supabase) so verification can run without live credentials.

Usage (from backend/):
  .venv\\Scripts\\python scripts/verify_rag_chunks.py
  .venv\\Scripts\\python scripts/verify_rag_chunks.py --show-vector-preview
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.pipelines.embed import openai_configured, redact_secrets  # noqa: E402
from app.pipelines.local_index import (  # noqa: E402
    DEFAULT_STORE_DIR,
    IndexedDocumentRecord,
    index_document_bytes,
    save_index,
)

SAMPLES_DIR = BACKEND_ROOT / "tests" / "fixtures" / "samples"
# Stable IDs for repeatable verification reports
PROJECT_ALPHA = "00000000-0000-4000-8000-0000000000a1"


def _sample_files() -> list[Path]:
    if not SAMPLES_DIR.is_dir():
        return []
    return sorted(
        p
        for p in SAMPLES_DIR.iterdir()
        if p.is_file()
        and p.suffix.lower() in {".txt", ".pdf", ".docx", ".xlsx", ".pptx"}
    )


def _print_document(doc: IndexedDocumentRecord, *, show_vector: bool) -> None:
    print("=" * 72)
    print(f"Document: {doc.filename}")
    print(f"  document_id : {doc.document_id}")
    print(f"  project_id  : {doc.project_id}")
    print(f"  category    : {doc.category}")
    print(f"  source      : {doc.source_path}")
    print(f"  chunks      : {doc.chunk_count}  failed_chunks={doc.failed_chunks}")
    print(f"  embed model : {doc.embedding_model or '(none)'}")
    print(f"  provider    : {doc.embedding_provider or '(none)'}")
    print(f"  dimensions  : {doc.embedding_dimensions or '(none)'}")
    if doc.error:
        print(f"  doc error   : {redact_secrets(doc.error)}")
    for chunk in doc.chunks:
        print("-" * 72)
        print(f"  chunk_id    : {chunk.chunk_id}")
        print(f"  document_id : {chunk.document_id}")
        print(f"  project_id  : {chunk.project_id}")
        print(f"  index       : {chunk.chunk_index}")
        print(f"  locator     : {chunk.locator}")
        if chunk.locator_extra:
            safe_extra = {
                k: v
                for k, v in chunk.locator_extra.items()
                if not str(k).startswith("_vector")
            }
            if safe_extra:
                print(f"  locator_extra: {json.dumps(safe_extra)}")
        print(f"  preview     : {redact_secrets(chunk.content_preview)}")
        print(f"  chars/tok   : {chunk.content_chars} / ~{chunk.approx_tokens}")
        print(f"  embedding   : {'YES' if chunk.embedding_present else 'NO'}")
        print(f"  emb model   : {chunk.embedding_model or '(none)'}")
        print(f"  emb dims    : {chunk.embedding_dimensions or '(none)'}")
        if show_vector and chunk.embedding_preview:
            print(f"  vector[:6]  : {chunk.embedding_preview}")
        if chunk.error:
            print(f"  chunk error : {redact_secrets(chunk.error)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify RAG chunks and embeddings")
    parser.add_argument(
        "--store-dir",
        type=Path,
        default=DEFAULT_STORE_DIR,
        help="Directory for local index.json (default: backend/.rag_verify_store)",
    )
    parser.add_argument(
        "--show-vector-preview",
        action="store_true",
        help="Print truncated float preview of each embedding",
    )
    parser.add_argument(
        "--require-openai",
        action="store_true",
        help="Fail if OPENAI_API_KEY is missing (no mock embeddings)",
    )
    args = parser.parse_args()

    samples = _sample_files()
    print("RAG chunk/embedding verification")
    print(f"Samples dir : {SAMPLES_DIR}")
    print(f"Store dir   : {args.store_dir}")
    print(f"OpenAI key  : {'configured' if openai_configured() else 'NOT configured'}")
    print(f"Sample files: {len(samples)}")
    if not samples:
        print("ERROR: No sample documents found. Cannot verify indexing.")
        return 1

    allow_mock = not args.require_openai
    documents: list[IndexedDocumentRecord] = []
    for path in samples:
        data = path.read_bytes()
        # Deterministic document id from filename for stable reports
        doc_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"sample:{path.name}"))
        record = index_document_bytes(
            filename=path.name,
            data=data,
            project_id=PROJECT_ALPHA,
            document_id=doc_id,
            category="sow_contract",
            source_path=str(path.relative_to(BACKEND_ROOT)),
            allow_mock_embeddings=allow_mock,
        )
        documents.append(record)
        _print_document(record, show_vector=args.show_vector_preview)

    store_path = save_index(documents, args.store_dir)

    total_docs = len(documents)
    ok_docs = sum(1 for d in documents if d.error is None and d.chunk_count > 0)
    failed_docs = total_docs - ok_docs
    total_chunks = sum(d.chunk_count for d in documents)
    failed_chunks = sum(d.failed_chunks for d in documents)
    locators_present = all(
        c.locator for d in documents for c in d.chunks
    ) and total_chunks > 0
    dims = {d.embedding_dimensions for d in documents if d.embedding_dimensions}
    providers = {d.embedding_provider for d in documents if d.embedding_provider}

    print("=" * 72)
    print("SUMMARY")
    print(f"  documents processed : {total_docs}")
    print(f"  documents ok        : {ok_docs}")
    print(f"  documents failed    : {failed_docs}")
    print(f"  chunks created      : {total_chunks}")
    print(f"  chunks failed       : {failed_chunks}")
    print(f"  embedding dims      : {sorted(dims) if dims else '(none)'}")
    print(f"  embedding provider  : {sorted(providers) if providers else '(none)'}")
    print(f"  source refs kept    : {'YES' if locators_present else 'NO'}")
    print(f"  local index written : {store_path}")

    live_openai = openai_configured() and "openai" in providers
    live_pgvector = False  # this script never writes to Supabase
    print()
    print("VERDICT (honesty)")
    if total_chunks == 0:
        print("  FAIL — no chunks created.")
        return 1
    if failed_chunks:
        print("  PARTIAL — some chunks missing embeddings.")
    if live_openai:
        print("  Chunking + live OpenAI embeddings verified locally.")
    else:
        print(
            "  Chunking verified with MOCK embeddings "
            "(OPENAI_API_KEY not set — not live OpenAI)."
        )
    if not live_pgvector:
        print(
            "  Supabase pgvector indexing NOT verified "
            "(local JSON store only; apply migration + credentials for live DB)."
        )
    if locators_present and failed_chunks == 0 and ok_docs == total_docs:
        print("  Local index step: PASS (with caveats above).")
        return 0
    print("  Local index step: PARTIAL or FAIL — see details above.")
    return 1 if failed_docs or failed_chunks else 0


if __name__ == "__main__":
    raise SystemExit(main())
