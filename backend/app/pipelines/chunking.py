"""Locator-aware text chunking for RAG indexing."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.pipelines.candidates import (
    SECTION_HEADER,
    UNTRUSTED_MARKERS,
    _locator_from_header,
)

# ~4 chars/token heuristic; aligned with docs/rag-research.md
TARGET_CHARS = 2000  # ~500 tokens
MAX_CHARS = 3200  # ~800 tokens soft max
MIN_CHARS = 80  # allow short labeled PMO lines; tiny whole docs stay unsplit
OVERLAP_RATIO = 0.12


@dataclass
class TextChunk:
    chunk_index: int
    content: str
    locator: str
    locator_extra: dict[str, Any] = field(default_factory=dict)
    char_count: int = 0
    approx_tokens: int = 0

    def __post_init__(self) -> None:
        self.char_count = len(self.content)
        self.approx_tokens = max(1, (self.char_count + 3) // 4)


def clean_for_embedding(text: str) -> str:
    """Normalize whitespace and redact untrusted instruction bait."""
    if not text:
        return ""
    cleaned = UNTRUSTED_MARKERS.sub("[redacted-untrusted-instruction]", text)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _sections_from_map(section_map: dict[str, str]) -> list[tuple[str, str]]:
    return [(locator, body) for locator, body in section_map.items() if body.strip()]


def _sections_from_headers(text: str) -> list[tuple[str, str]]:
    lines = text.split("\n")
    sections: list[tuple[str, str]] = []
    current_locator: str | None = None
    current_lines: list[str] = []

    def flush() -> None:
        nonlocal current_locator, current_lines
        if current_locator is None:
            return
        body = "\n".join(current_lines).strip()
        if body:
            sections.append((current_locator, body))
        current_locator = None
        current_lines = []

    for line in lines:
        header = SECTION_HEADER.match(line.strip())
        if header:
            flush()
            current_locator = _locator_from_header(line.strip()) or "section:unknown"
            current_lines = []
            continue
        if current_locator is None:
            current_locator = "section:full_text"
        current_lines.append(line)
    flush()
    return sections


def split_into_sections(
    text: str,
    section_map: dict[str, str] | None = None,
) -> list[tuple[str, str]]:
    cleaned = clean_for_embedding(text)
    if not cleaned:
        return []

    # Prefer explicit multi-locator maps from extractors (PDF/DOCX/XLSX/PPTX).
    if section_map:
        meaningful = {
            k: clean_for_embedding(v)
            for k, v in section_map.items()
            if k not in {"section:full_text", "manual:body"} and v.strip()
        }
        if meaningful:
            return _sections_from_map(meaningful)

    # TXT / manual may still contain [page N] style headers from fixtures.
    header_sections = _sections_from_headers(cleaned)
    if header_sections and not (
        len(header_sections) == 1 and header_sections[0][0] == "section:full_text"
    ):
        return header_sections

    if section_map:
        mapped = _sections_from_map(
            {k: clean_for_embedding(v) for k, v in section_map.items()}
        )
        if mapped:
            return mapped
    return [("section:full_text", cleaned)]


def _window_split(text: str, *, target: int, overlap: int) -> list[str]:
    if len(text) <= MAX_CHARS:
        return [text]
    parts: list[str] = []
    start = 0
    length = len(text)
    while start < length:
        end = min(start + target, length)
        if end < length:
            # Prefer break at paragraph, then line, then space
            window = text[start:end]
            break_at = max(
                window.rfind("\n\n"),
                window.rfind("\n"),
                window.rfind(" "),
            )
            if break_at > target // 3:
                end = start + break_at
        chunk = text[start:end].strip()
        if chunk:
            parts.append(chunk)
        if end >= length:
            break
        start = max(end - overlap, start + 1)
    return parts


def _split_sheet_rows(
    locator: str,
    body: str,
    *,
    target: int,
) -> list[tuple[str, str, dict[str, Any]]]:
    """Keep row integrity for sheet: locators; batch rows into size windows."""
    lines = body.split("\n")
    batches: list[tuple[str, str, dict[str, Any]]] = []
    batch_lines: list[str] = []
    batch_start_row: int | None = None
    batch_end_row: int | None = None
    size = 0

    def flush() -> None:
        nonlocal batch_lines, batch_start_row, batch_end_row, size
        if not batch_lines:
            return
        extra: dict[str, Any] = {}
        if batch_start_row is not None:
            extra["row_start"] = batch_start_row
            extra["row_end"] = batch_end_row
        batches.append((locator, "\n".join(batch_lines).strip(), extra))
        batch_lines = []
        batch_start_row = None
        batch_end_row = None
        size = 0

    row_re = re.compile(r"^R(\d+):")
    for line in lines:
        match = row_re.match(line.strip())
        row_num = int(match.group(1)) if match else None
        line_len = len(line) + 1
        if batch_lines and size + line_len > target:
            flush()
        if not batch_lines and row_num is not None:
            batch_start_row = row_num
        if row_num is not None:
            batch_end_row = row_num
        batch_lines.append(line)
        size += line_len
    flush()
    return batches


def chunk_text(
    text: str,
    *,
    section_map: dict[str, str] | None = None,
    target_chars: int = TARGET_CHARS,
    overlap_ratio: float = OVERLAP_RATIO,
) -> list[TextChunk]:
    """
    Section/locator-first chunking. Tiny documents remain a single chunk.
    """
    sections = split_into_sections(text, section_map=section_map)
    if not sections:
        return []

    # Whole-doc tiny: single chunk even if multiple empty-ish sections collapsed
    total = "\n\n".join(body for _, body in sections)
    if len(total) <= target_chars and len(sections) == 1:
        locator, body = sections[0]
        return [
            TextChunk(
                chunk_index=0,
                content=body,
                locator=locator,
            )
        ]

    overlap = max(40, int(target_chars * overlap_ratio))
    pieces: list[tuple[str, str, dict[str, Any]]] = []

    for locator, body in sections:
        if locator.startswith("sheet:") and "\nR" in body:
            pieces.extend(_split_sheet_rows(locator, body, target=target_chars))
            continue
        if len(body) <= MAX_CHARS:
            pieces.append((locator, body, {}))
            continue
        for part in _window_split(body, target=target_chars, overlap=overlap):
            pieces.append((locator, part, {"split": "window"}))

    # If still one tiny piece after multi-section with small total, keep as-is
    chunks: list[TextChunk] = []
    for locator, content, extra in pieces:
        if not content.strip():
            continue
        if len(content) < MIN_CHARS and chunks and locator == chunks[-1].locator:
            # Merge tiny trailing fragment into previous same-locator chunk
            prev = chunks[-1]
            merged = f"{prev.content}\n{content}".strip()
            chunks[-1] = TextChunk(
                chunk_index=prev.chunk_index,
                content=merged,
                locator=prev.locator,
                locator_extra=prev.locator_extra,
            )
            continue
        chunks.append(
            TextChunk(
                chunk_index=len(chunks),
                content=content.strip(),
                locator=locator,
                locator_extra=extra,
            )
        )

    # Re-number after merges
    for i, chunk in enumerate(chunks):
        chunk.chunk_index = i
    return chunks
