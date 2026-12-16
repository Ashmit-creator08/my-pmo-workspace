"""Evidence-based commentary for reports (LLM optional; template fallback)."""

from __future__ import annotations

import json
from typing import Any

from app.pipelines.chat_llm import chat_completion, chat_llm_configured


def draft_commentary(
    *,
    report_type: str,
    period_start: str,
    period_end: str,
    snapshot: dict[str, Any],
    gaps: list[str],
) -> str:
    if chat_llm_configured():
        try:
            return _llm_commentary(
                report_type=report_type,
                period_start=period_start,
                period_end=period_end,
                snapshot=snapshot,
                gaps=gaps,
            )
        except Exception:
            pass
    return template_commentary(
        report_type=report_type,
        period_start=period_start,
        period_end=period_end,
        snapshot=snapshot,
        gaps=gaps,
    )


def template_commentary(
    *,
    report_type: str,
    period_start: str,
    period_end: str,
    snapshot: dict[str, Any],
    gaps: list[str],
) -> str:
    projects = (snapshot.get("health") or {}).get("projects") or []
    names = ", ".join(p.get("name") or "Unnamed" for p in projects) or "No projects"
    health_bits = "; ".join(
        f"{p.get('name')}: health={p.get('health')}, status={p.get('status')}"
        for p in projects
    ) or "Health not recorded"
    tasks = snapshot.get("tasks") or {}
    raid = snapshot.get("raid") or {}
    lines = [
        f"This {report_type} status report covers {period_start} to {period_end} "
        f"for {names}.",
        "",
        "Facts (from structured database snapshot):",
        f"- Project health: {health_bits}",
        f"- Open tasks: {tasks.get('open_count', 0)}; "
        f"overdue: {tasks.get('overdue_count', 0)}",
        f"- Critical open RAID items: {raid.get('critical_count', 0)}",
    ]
    accomplishments = snapshot.get("accomplishments") or []
    if accomplishments:
        lines.append("- Accomplishments: " + "; ".join(accomplishments[:5]))
    else:
        lines.append("- Accomplishments: Not recorded / Insufficient data")
    if gaps:
        lines.append("")
        lines.append("Missing information:")
        lines.extend(f"- {gap}" for gap in gaps[:10])
    lines.append("")
    lines.append(
        "Recommendations: Prioritise overdue actions and critical RAID items "
        "listed in the fact tables. This commentary does not invent metrics "
        "beyond the snapshot.",
    )
    return "\n".join(lines)


def _llm_commentary(
    *,
    report_type: str,
    period_start: str,
    period_end: str,
    snapshot: dict[str, Any],
    gaps: list[str],
) -> str:
    prompt = (
        "Write a short executive commentary for a PMO status report. "
        "Use ONLY the provided snapshot JSON. Do not invent numbers, dates, "
        "or commitments. Separate Facts from Recommendations. "
        "Call out gaps explicitly.\n\n"
        f"report_type={report_type} period={period_start}..{period_end}\n"
        f"gaps={json.dumps(gaps)}\n"
        f"snapshot={json.dumps(snapshot, default=str)[:10000]}"
    )
    content = chat_completion(
        [
            {
                "role": "system",
                "content": "You draft evidence-based PMO report commentary only.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
    )
    return content or template_commentary(
        report_type=report_type,
        period_start=period_start,
        period_end=period_end,
        snapshot=snapshot,
        gaps=gaps,
    )
