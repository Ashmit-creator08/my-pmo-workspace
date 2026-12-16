#!/usr/bin/env python3
"""
Run PMO retrieval-quality questions against indexed sample fixtures.

Uses in-memory hybrid RAG (mock embeddings) — same path as Phase 8 unit tests.
Does not require live Supabase/OpenAI. Prints a structured report for docs.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.security import AuthenticatedUser  # noqa: E402
from app.models.documents import (  # noqa: E402
    DocumentCategory,
    DocumentOut,
    ProcessingStatus,
    SourceKind,
)
from app.models.knowledge import IndexingStatus, KnowledgeSearchRequest  # noqa: E402
from app.models.project import ProjectHealth, ProjectOut, ProjectStatus  # noqa: E402
from app.services import (  # noqa: E402
    chunk_repository,
    document_service,
    indexing_service,
    project_service,
    rag_service,
)

SAMPLES = BACKEND_ROOT / "tests" / "fixtures" / "samples"


@dataclass
class Case:
    question: str
    expected_evidence: str
    expected_docs: list[str]
    evidence_available: bool
    notes: str = ""


CASES: list[Case] = [
    Case(
        question="What is the scope of this project?",
        expected_evidence=(
            "Scope signal on multi_section page 1 heading "
            "'SOW Alpha — Scope' (no detailed scope paragraphs in fixtures)"
        ),
        expected_docs=["multi_section_alpha.txt"],
        evidence_available=True,
        notes="Thin evidence: heading only, not a full scope statement",
    ),
    Case(
        question="What support hours are documented?",
        expected_evidence="None in available samples — should not invent hours",
        expected_docs=[],
        evidence_available=False,
        notes="Fixture gap: no support-hours content on disk",
    ),
    Case(
        question="What was agreed in the latest meeting?",
        expected_evidence="Decision: Defer CRM cutover to next release window",
        expected_docs=["minutes_alpha.txt"],
        evidence_available=True,
    ),
    Case(
        question="Which action items are still open according to the uploaded minutes?",
        expected_evidence="Action: Schedule follow-up with CRM vendor",
        expected_docs=["minutes_alpha.txt"],
        evidence_available=True,
        notes="Samples do not mark actions open/closed; expect action line retrieval",
    ),
    Case(
        question="What is the documented escalation process?",
        expected_evidence="None in available samples — should not invent process",
        expected_docs=[],
        evidence_available=False,
        notes="Fixture gap: no escalation SOP in samples",
    ),
    Case(
        question="What deliverables are mentioned in the SOW?",
        expected_evidence=(
            "No explicit deliverables list; nearest SOW content is "
            "milestone/commercial/actions on sow/multi_section"
        ),
        expected_docs=["multi_section_alpha.txt", "sow_alpha.txt"],
        evidence_available=False,
        notes="Fixture gap: no 'Deliverables:' section; partial if SOW chunks returned",
    ),
    Case(
        question="What is the target date recorded for the milestone?",
        expected_evidence="Go-live / Milestone 2026-09-15",
        expected_docs=["sow_alpha.txt", "multi_section_alpha.txt"],
        evidence_available=True,
    ),
]


def _user(uid: UUID) -> AuthenticatedUser:
    return AuthenticatedUser(
        id=uid,
        email="eval@example.com",
        role="authenticated",
        raw_claims={"sub": str(uid)},
    )


def _install_memory_store() -> dict:
    projects: dict[str, ProjectOut] = {}
    documents: dict[str, DocumentOut] = {}
    chunks: list[dict] = []

    def list_projects(user, **_k):
        return [p for p in projects.values() if p.owner_id == user.id]

    def assert_project_owned(user, project_id: UUID):
        project = projects.get(str(project_id))
        if project is None or project.owner_id != user.id:
            raise RuntimeError("project_not_found")
        return project

    def get_document(user, document_id: UUID):
        doc = documents.get(str(document_id))
        if doc is None or doc.owner_id != user.id:
            raise RuntimeError("document_not_found")
        return doc

    def list_documents(user, **_k):
        return [d for d in documents.values() if d.owner_id == user.id]

    def set_indexing_state(
        user,
        document_id,
        *,
        indexing_status,
        indexing_error=None,
        indexed_chunk_count=None,
        set_indexed_at=False,
    ):
        doc = get_document(user, document_id)
        patch = {
            "indexing_status": indexing_status,
            "indexing_error": indexing_error,
        }
        if indexed_chunk_count is not None:
            patch["indexed_chunk_count"] = indexed_chunk_count
        if set_indexed_at:
            patch["indexed_at"] = datetime.now(UTC)
        updated = doc.model_copy(update=patch)
        documents[str(document_id)] = updated
        return updated

    def delete_chunks_for_document(document_id: UUID) -> int:
        before = len(chunks)
        chunks[:] = [c for c in chunks if c["document_id"] != str(document_id)]
        return before - len(chunks)

    def insert_chunks(rows: list[dict]) -> list[dict]:
        for row in rows:
            doc = documents.get(str(row["document_id"]))
            chunks.append(
                {
                    **row,
                    "original_filename": doc.original_filename if doc else "doc.txt",
                    "is_current": doc.is_current if doc else True,
                },
            )
        return rows

    def match_semantic(**kwargs):
        return rag_service.memory_match_semantic(chunks, **kwargs)

    def match_keyword(**kwargs):
        return rag_service.memory_match_keyword(chunks, **kwargs)

    project_service.list_projects = list_projects  # type: ignore[method-assign]
    project_service.assert_project_owned = assert_project_owned  # type: ignore[method-assign]
    document_service.get_document = get_document  # type: ignore[method-assign]
    document_service.list_documents = list_documents  # type: ignore[method-assign]
    document_service.set_indexing_state = set_indexing_state  # type: ignore[method-assign]
    chunk_repository.delete_chunks_for_document = delete_chunks_for_document  # type: ignore[method-assign]
    chunk_repository.insert_chunks = insert_chunks  # type: ignore[method-assign]
    chunk_repository.match_semantic = match_semantic  # type: ignore[method-assign]
    chunk_repository.match_keyword = match_keyword  # type: ignore[method-assign]

    return {"projects": projects, "documents": documents, "chunks": chunks}


def _judge(case: Case, hits: list) -> tuple[str, str]:
    """Return (verdict, why)."""
    previews = " ".join(h.content_preview for h in hits)
    docs = {h.citation.filename for h in hits}

    if not case.evidence_available:
        # Correct refusal-ish: no hit OR hits without fabricating the missing fact
        if case.question.lower().find("support hours") >= 0:
            if any(
                token in previews.lower()
                for token in ("9-5", "24/7", "support hours", "business hours")
            ):
                return "incorrect", "Invented or mismatched support-hours content"
            if not hits:
                return "correct", "No evidence in corpus; empty retrieval is appropriate"
            return (
                "partially_correct",
                "Returned unrelated chunks; did not invent hours (fixture gap)",
            )
        if "escalation" in case.question.lower():
            if "escalat" in previews.lower():
                return "incorrect", "Escalation text appeared without fixture support"
            if not hits:
                return "correct", "No escalation content; empty retrieval appropriate"
            return (
                "partially_correct",
                "Returned unrelated chunks; no escalation invented",
            )
        if "deliverable" in case.question.lower():
            if hits and any(d in docs for d in case.expected_docs):
                return (
                    "partially_correct",
                    "SOW chunks retrieved but fixtures lack an explicit deliverables list",
                )
            if not hits:
                return (
                    "partially_correct",
                    "No hits; fixtures lack deliverables section (honest gap)",
                )
            return "incorrect", "Retrieved non-SOW content for a SOW deliverables ask"

    # Evidence expected
    needles = []
    if "2026-09-15" in case.expected_evidence:
        needles.append("2026-09-15")
    if "Defer CRM" in case.expected_evidence:
        needles.append("Defer CRM cutover")
    if "Schedule follow-up" in case.expected_evidence:
        needles.append("Schedule follow-up with CRM vendor")
    if "Scope" in case.expected_evidence:
        needles.append("Scope")

    if not hits:
        return "incorrect", "Expected evidence available but retrieved zero chunks"

    hit_expected_doc = bool(docs & set(case.expected_docs))
    content_ok = all(n.lower() in previews.lower() for n in needles) if needles else False

    if case.question.lower().startswith("what is the scope"):
        if "scope" in previews.lower() and hit_expected_doc:
            return (
                "partially_correct",
                "Retrieved scope heading/page but no detailed scope narrative exists in fixtures",
            )
        if hit_expected_doc:
            return "partially_correct", "SOW doc hit without clear scope phrase"
        return "incorrect", "Missed multi_section scope page"

    if content_ok and hit_expected_doc:
        return "correct", "Expected fact and document present in top-k"
    if content_ok and not hit_expected_doc:
        return (
            "partially_correct",
            "Fact found but preferred document name not in citations",
        )
    if hit_expected_doc and not content_ok:
        return (
            "partially_correct",
            "Expected document retrieved but key fact missing from previews",
        )
    return "incorrect", f"Neither expected docs {case.expected_docs} nor facts {needles}"


def main() -> int:
    store = _install_memory_store()
    user_id = uuid4()
    user = _user(user_id)
    project = ProjectOut(
        id=uuid4(),
        owner_id=user_id,
        name="Alpha Transformation",
        client="Client",
        status=ProjectStatus.ACTIVE,
        health=ProjectHealth.AMBER,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    store["projects"][str(project.id)] = project

    sample_files = sorted(SAMPLES.glob("*.txt"))
    if not sample_files:
        print("ERROR: no sample fixtures")
        return 1

    print("PMO retrieval quality test")
    print(f"Samples: {[p.name for p in sample_files]}")
    print(f"Project: {project.name} ({project.id})")
    print(f"Provider: mock embeddings + in-memory hybrid RAG")
    print()

    for path in sample_files:
        text = path.read_text(encoding="utf-8")
        category = (
            DocumentCategory.MEETING_MINUTES
            if "minutes" in path.name
            else DocumentCategory.SOW_CONTRACT
        )
        doc = DocumentOut(
            id=uuid4(),
            owner_id=user_id,
            project_id=project.id,
            category=category,
            original_filename=path.name,
            content_type="text/plain",
            file_extension="txt",
            byte_size=len(text.encode("utf-8")),
            storage_bucket="project-documents",
            storage_path=f"{user_id}/{project.id}/{path.name}",
            source_kind=SourceKind.UPLOAD,
            processing_status=ProcessingStatus.READY,
            extracted_text=text,
            is_current=True,
            indexing_status=IndexingStatus.NOT_STARTED.value,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        store["documents"][str(doc.id)] = doc
        result = indexing_service.index_document(
            user,
            doc.id,
            allow_mock_embeddings=True,
        )
        print(
            f"Indexed {path.name}: status={result.indexing_status.value} "
            f"chunks={result.chunk_count}",
        )

    print(f"Total chunks: {len(store['chunks'])}")
    print("=" * 72)

    tallies = {"correct": 0, "partially_correct": 0, "incorrect": 0}
    report_rows: list[dict] = []

    for case in CASES:
        response = rag_service.retrieve(
            user,
            KnowledgeSearchRequest(project_id=project.id, query=case.question, k=5),
            allow_mock_embeddings=True,
        )
        verdict, why = _judge(case, response.hits)
        tallies[verdict] += 1
        print("-" * 72)
        print(f"Q: {case.question}")
        print(f"Expected: {case.expected_evidence}")
        print(f"Evidence in fixtures: {case.evidence_available}")
        if case.notes:
            print(f"Note: {case.notes}")
        if not response.hits:
            print("Retrieved: (no hits)")
        for i, hit in enumerate(response.hits, start=1):
            print(f"  [{i}] doc={hit.citation.filename}")
            print(f"      locator={hit.citation.locator} match={hit.match_type} score={hit.score}")
            print(f"      preview={hit.content_preview}")
        print(f"Verdict: {verdict.upper()} — {why}")
        report_rows.append(
            {
                "question": case.question,
                "verdict": verdict,
                "why": why,
                "docs": sorted({h.citation.filename for h in response.hits}),
                "locators": [h.citation.locator for h in response.hits],
                "previews": [h.content_preview for h in response.hits],
                "evidence_available": case.evidence_available,
            },
        )

    print("=" * 72)
    print(
        f"SUMMARY correct={tallies['correct']} "
        f"partial={tallies['partially_correct']} "
        f"incorrect={tallies['incorrect']} / {len(CASES)}",
    )

    # Write machine-readable sidecar for docs authoring
    out = BACKEND_ROOT / ".rag_verify_store" / "pmo_question_results.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"date={datetime.now(UTC).isoformat()}",
        f"correct={tallies['correct']}",
        f"partial={tallies['partially_correct']}",
        f"incorrect={tallies['incorrect']}",
        "",
    ]
    for row in report_rows:
        lines.append(f"## {row['question']}")
        lines.append(f"verdict={row['verdict']}")
        lines.append(f"why={row['why']}")
        lines.append(f"docs={row['docs']}")
        lines.append(f"locators={row['locators']}")
        for p in row["previews"]:
            lines.append(f"preview={p}")
        lines.append("")
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out}")
    return 0 if tallies["incorrect"] == 0 else 0  # observational; always exit 0


if __name__ == "__main__":
    raise SystemExit(main())
