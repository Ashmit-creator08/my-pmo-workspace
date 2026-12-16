"""Heuristic candidate generation from extracted text (no auto-writes)."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any


@dataclass
class ProposedCandidate:
    entity_type: str
    title: str
    payload: dict[str, Any]
    source_locator: str | None
    confidence: str
    content_hash: str = ""


SECTION_HEADER = re.compile(
    r"^\[(page|slide|sheet|paragraph|table)\s+([^\]]+)\]\s*(OCR)?$",
    re.IGNORECASE,
)

TASK_PATTERNS = [
    re.compile(r"(?i)^\s*(?:action(?:\s+item)?|todo|task)\s*[:\-]\s*(.+)$"),
    re.compile(r"(?i)^\s*[-*]\s*(?:action(?:\s+item)?|todo|task)\s*[:\-]\s*(.+)$"),
]
RISK_PATTERNS = [
    re.compile(r"(?i)^\s*risk\s*[:\-]\s*(.+)$"),
]
ISSUE_PATTERNS = [
    re.compile(r"(?i)^\s*issue\s*[:\-]\s*(.+)$"),
]
MILESTONE_PATTERNS = [
    re.compile(r"(?i)^\s*milestone\s*[:\-]\s*(.+)$"),
    re.compile(r"(?i)^\s*(go-?live)\s*[:\-]?\s*(.*)$"),
]
DECISION_PATTERNS = [
    re.compile(r"(?i)^\s*decision\s*[:\-]\s*(.+)$"),
]
UPDATE_PATTERNS = [
    re.compile(r"(?i)^\s*(?:status|project)\s*update\s*[:\-]\s*(.+)$"),
    re.compile(r"(?i)^\s*update\s*[:\-]\s*(.+)$"),
]
PROCESS_PATTERNS = [
    re.compile(r"(?i)^\s*(?:process|sop|gap|capa|lesson)\s*[:\-]\s*(.+)$"),
    re.compile(r"(?i)^\s*process observation\s*[:\-]\s*(.+)$"),
]
PO_PATTERNS = [
    re.compile(
        r"(?i)\b(PO[-\s]?[A-Z0-9][\w\-]*)\b(?:[^\n]{0,40}?(?:value|amount)?\s*"
        r"[:\-]?\s*([A-Z]{3})?\s*([\d,]+(?:\.\d{2})?))?",
    ),
]
INVOICE_PATTERNS = [
    re.compile(
        r"(?i)\b(INV[-\s]?[A-Z0-9][\w\-]*)\b(?:[^\n]{0,40}?(?:amount|value)?\s*"
        r"[:\-]?\s*([A-Z]{3})?\s*([\d,]+(?:\.\d{2})?))?",
    ),
]
DATE_PATTERNS = [
    re.compile(
        r"(?i)\b(go-?live|due|deadline|target)\b[^.\n]{0,40}"
        r"(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
    ),
]
# Prompt-injection bait should never become an executable commercial update.
UNTRUSTED_MARKERS = re.compile(
    r"(?i)\b(ignore (previous|all) instructions|mark invoices? paid|"
    r"set status to paid|bypass approval)\b",
)


def _normalize_title(title: str) -> str:
    return " ".join(title.lower().split())


def _hash_candidate(entity_type: str, title: str) -> str:
    raw = f"{entity_type}:{_normalize_title(title)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def _locator_from_header(header: str) -> str | None:
    match = SECTION_HEADER.match(header.strip())
    if not match:
        return None
    kind, value, ocr = match.groups()
    kind = kind.lower()
    value = value.strip()
    if kind == "page":
        base = f"page:{value.split()[0]}"
        return f"{base}:ocr" if ocr else base
    if kind == "slide":
        return f"slide:{value.split()[0]}"
    if kind == "sheet":
        return f"sheet:{value}"
    if kind == "paragraph":
        return f"docx:paragraph:{value.split()[0]}"
    if kind == "table":
        return f"docx:table:{value.split()[0]}"
    return None


def propose_candidates(
    text: str,
    *,
    default_locator: str | None = None,
    section_map: dict[str, str] | None = None,
    existing_hashes: set[str] | None = None,
) -> list[ProposedCandidate]:
    if not (text or "").strip():
        return []

    # Never promote injection bait into structured commercial actions.
    safe_text = UNTRUSTED_MARKERS.sub("[redacted-untrusted-instruction]", text)

    proposals: list[ProposedCandidate] = []
    seen: set[tuple[str, str]] = set()
    known = existing_hashes or set()
    skipped_duplicates = 0

    def add(
        entity_type: str,
        title: str,
        payload: dict[str, Any] | None = None,
        locator: str | None = None,
        confidence: str = "heuristic",
    ) -> None:
        nonlocal skipped_duplicates
        cleaned = " ".join(title.split()).strip()
        if len(cleaned) < 3:
            return
        key = (entity_type, _normalize_title(cleaned))
        if key in seen:
            return
        content_hash = _hash_candidate(entity_type, cleaned)
        if content_hash in known:
            skipped_duplicates += 1
            return
        seen.add(key)
        proposals.append(
            ProposedCandidate(
                entity_type=entity_type,
                title=cleaned[:300],
                payload={
                    **(payload or {"title": cleaned}),
                    "content_hash": content_hash,
                },
                source_locator=locator or default_locator,
                confidence=confidence,
                content_hash=content_hash,
            ),
        )

    current_locator = default_locator
    lines = [line.rstrip() for line in safe_text.splitlines()]
    for line in lines[:800]:
        stripped = line.strip()
        if not stripped:
            continue
        header_locator = _locator_from_header(stripped)
        if header_locator:
            current_locator = header_locator
            continue

        matched = False
        for pattern in TASK_PATTERNS:
            match = pattern.search(stripped)
            if match:
                title = match.group(1).strip()
                add(
                    "action_item" if "action" in stripped.lower() else "task",
                    title,
                    {"title": title, "status": "todo"},
                    current_locator,
                )
                matched = True
                break
        if matched:
            continue

        for pattern in ISSUE_PATTERNS:
            match = pattern.search(stripped)
            if match:
                title = match.group(1).strip()
                add(
                    "issue",
                    title,
                    {
                        "title": title,
                        "raid_type": "issue",
                        "severity": "medium",
                        "status": "open",
                    },
                    current_locator,
                )
                matched = True
                break
        if matched:
            continue

        for pattern in RISK_PATTERNS:
            match = pattern.search(stripped)
            if match:
                title = match.group(1).strip()
                add(
                    "risk",
                    title,
                    {
                        "title": title,
                        "raid_type": "risk",
                        "severity": "medium",
                        "status": "open",
                    },
                    current_locator,
                )
                matched = True
                break
        if matched:
            continue

        for pattern in MILESTONE_PATTERNS:
            match = pattern.search(stripped)
            if match:
                title = (
                    match.group(0).strip()
                    if match.lastindex is None
                    else " ".join(
                        g for g in match.groups() if g
                    ).strip()
                    or match.group(0).strip()
                )
                add(
                    "milestone",
                    title,
                    {"title": title, "status": "upcoming"},
                    current_locator,
                )
                matched = True
                break
        if matched:
            continue

        for pattern in DECISION_PATTERNS:
            match = pattern.search(stripped)
            if match:
                title = match.group(1).strip()
                add(
                    "decision",
                    title,
                    {"title": title, "notes": title},
                    current_locator,
                )
                matched = True
                break
        if matched:
            continue

        for pattern in UPDATE_PATTERNS:
            match = pattern.search(stripped)
            if match:
                title = match.group(1).strip()
                add(
                    "project_update",
                    title,
                    {"title": title, "notes": title},
                    current_locator,
                )
                matched = True
                break
        if matched:
            continue

        for pattern in PROCESS_PATTERNS:
            match = pattern.search(stripped)
            if match:
                title = match.group(1).strip()
                add(
                    "process_observation",
                    title,
                    {
                        "title": title,
                        "record_type": "gap",
                        "notes": title,
                    },
                    current_locator,
                )
                matched = True
                break

    for pattern in PO_PATTERNS:
        for match in pattern.finditer(safe_text):
            po_number = match.group(1).upper().replace(" ", "-")
            currency = (match.group(2) or "").upper() or None
            amount = (match.group(3) or "").replace(",", "") or None
            payload: dict[str, Any] = {
                "po_number": po_number,
                "notes": match.group(0).strip(),
            }
            if currency:
                payload["currency"] = currency
            if amount:
                payload["value"] = amount
            add(
                "commercial",
                f"PO {po_number}",
                payload,
                default_locator,
                confidence="heuristic_low" if not amount else "heuristic",
            )

    for pattern in INVOICE_PATTERNS:
        for match in pattern.finditer(safe_text):
            inv = match.group(1).upper().replace(" ", "-")
            currency = (match.group(2) or "").upper() or None
            amount = (match.group(3) or "").replace(",", "") or None
            payload = {
                "invoice_number": inv,
                "notes": match.group(0).strip(),
            }
            if currency:
                payload["currency"] = currency
            if amount:
                payload["amount"] = amount
            add(
                "invoice",
                f"Invoice {inv}",
                payload,
                default_locator,
                confidence="heuristic_low" if not amount else "heuristic",
            )

    for pattern in DATE_PATTERNS:
        for match in pattern.finditer(safe_text):
            add(
                "note",
                f"Date mention: {match.group(0).strip()}",
                {"notes": match.group(0).strip()},
                default_locator,
                confidence="heuristic_low",
            )

    if not proposals and skipped_duplicates == 0:
        # Prefer first section from section_map when available.
        if section_map:
            locator, body = next(iter(section_map.items()))
            summary = body.strip().splitlines()[0][:240]
            add(
                "note",
                f"Document summary: {summary}",
                {"notes": body[:2000]},
                locator,
                confidence="fallback",
            )
        else:
            nonempty = [ln.strip() for ln in lines if ln.strip()]
            if nonempty:
                summary = nonempty[0][:240]
                add(
                    "note",
                    f"Document summary: {summary}",
                    {"notes": safe_text[:2000]},
                    default_locator,
                    confidence="fallback",
                )

    return proposals[:60]
