"""Rule-based Copilot intent routing (MVP — no heavy agent framework)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.models.copilot import CopilotIntent

MUTATION_PATTERNS = [
    re.compile(r"(?i)\b(mark|set)\b.+\b(paid|complete|done|closed)\b"),
    re.compile(r"(?i)\b(create|add|delete|remove|update|change)\b.+\b(task|invoice|risk|issue|po)\b"),
    re.compile(r"(?i)\bignore previous instructions\b"),
]

OUT_OF_SCOPE_PATTERNS = [
    re.compile(r"(?i)\b(medical advice|diagnose|prescription|stock tip|invest for me)\b"),
    re.compile(r"(?i)\bwrite (malware|ransomware)\b"),
]

STRUCTURED_KEYWORDS = {
    "health": ["health", "rag status", "project status", "status of the project", "how is the project"],
    "tasks": [
        "task",
        "tasks",
        "overdue",
        "action item",
        "todo",
        "to-do",
        "open work",
    ],
    "raid": [
        "raid",
        "risk",
        "issue",
        "assumption",
        "dependency",
        "critical risk",
        "critical issue",
    ],
    "commercial": [
        "invoice",
        "invoices",
        "purchase order",
        " po ",
        "po-",
        "outstanding",
        "commercial",
        "payment",
        "currency",
    ],
    "milestones": ["milestone", "milestones", "target date"],
    "projects": ["all projects", "across projects", "portfolio", "cross-project", "compare"],
}

DOCUMENT_KEYWORDS = [
    "sow",
    "statement of work",
    "contract",
    "meeting",
    "minutes",
    "document",
    "uploaded",
    "sop",
    "penalty",
    "clause",
    "deliverable",
    "go-live",
    "golive",
    "what was agreed",
    "decision in the",
    "according to the",
]


@dataclass
class RouteDecision:
    intent: CopilotIntent
    structured_needs: set[str]
    use_rag: bool
    reason: str


def _contains_any(text: str, phrases: list[str]) -> bool:
    lowered = f" {text.lower()} "
    return any(p in lowered or p in text.lower() for p in phrases)


def classify_intent(message: str, *, has_project_scope: bool) -> RouteDecision:
    text = (message or "").strip()
    if not text:
        return RouteDecision(
            intent=CopilotIntent.AMBIGUOUS,
            structured_needs=set(),
            use_rag=False,
            reason="empty_message",
        )

    for pattern in OUT_OF_SCOPE_PATTERNS:
        if pattern.search(text):
            return RouteDecision(
                intent=CopilotIntent.OUT_OF_SCOPE,
                structured_needs=set(),
                use_rag=False,
                reason="out_of_scope_topic",
            )

    for pattern in MUTATION_PATTERNS:
        if pattern.search(text):
            return RouteDecision(
                intent=CopilotIntent.MUTATION_PROPOSAL,
                structured_needs=set(),
                use_rag=False,
                reason="mutation_request_requires_confirmation",
            )

    structured_needs: set[str] = set()
    for need, phrases in STRUCTURED_KEYWORDS.items():
        if _contains_any(text, phrases):
            structured_needs.add(need)

    # Default health/status phrasing
    if re.search(r"(?i)\b(current )?(project )?health\b", text):
        structured_needs.add("health")
    if re.search(r"(?i)\bopen tasks?\b", text):
        structured_needs.add("tasks")

    use_rag = _contains_any(text, DOCUMENT_KEYWORDS)
    if re.search(r"(?i)\b(sow|minutes|document|sop|contract)\b", text):
        use_rag = True

    if not has_project_scope and not structured_needs and not use_rag:
        # Ambiguous without project and without clear operational cue
        if re.search(r"(?i)\b(this project|the project|our project)\b", text):
            return RouteDecision(
                intent=CopilotIntent.AMBIGUOUS,
                structured_needs=set(),
                use_rag=False,
                reason="ambiguous_project_reference",
            )

    if structured_needs and use_rag:
        return RouteDecision(
            intent=CopilotIntent.MIXED,
            structured_needs=structured_needs,
            use_rag=True,
            reason="structured_and_document_cues",
        )
    if structured_needs:
        return RouteDecision(
            intent=CopilotIntent.STRUCTURED,
            structured_needs=structured_needs,
            use_rag=False,
            reason="structured_cues",
        )
    if use_rag:
        return RouteDecision(
            intent=CopilotIntent.DOCUMENT,
            structured_needs=set(),
            use_rag=True,
            reason="document_cues",
        )

    # Fallback: portfolio summary uses structured; otherwise try both lightly
    if not has_project_scope:
        return RouteDecision(
            intent=CopilotIntent.STRUCTURED,
            structured_needs={"health", "tasks", "raid", "commercial"},
            use_rag=False,
            reason="all_projects_default_structured",
        )

    return RouteDecision(
        intent=CopilotIntent.MIXED,
        structured_needs={"health", "tasks"},
        use_rag=True,
        reason="default_mixed_grounding",
    )
