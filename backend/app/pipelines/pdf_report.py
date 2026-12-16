"""ReportLab PDF renderer for PMO status reports."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NOT_RECORDED = "Not recorded / Insufficient data"


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "ReportTitle",
            parent=base["Heading1"],
            fontSize=16,
            spaceAfter=6,
            textColor=colors.HexColor("#0f172a"),
        ),
        "meta": ParagraphStyle(
            "ReportMeta",
            parent=base["Normal"],
            fontSize=9,
            textColor=colors.HexColor("#475569"),
            spaceAfter=4,
        ),
        "h2": ParagraphStyle(
            "ReportH2",
            parent=base["Heading2"],
            fontSize=12,
            spaceBefore=12,
            spaceAfter=6,
            textColor=colors.HexColor("#0f172a"),
        ),
        "body": ParagraphStyle(
            "ReportBody",
            parent=base["Normal"],
            fontSize=9,
            leading=12,
            alignment=TA_LEFT,
        ),
        "gap": ParagraphStyle(
            "ReportGap",
            parent=base["Normal"],
            fontSize=9,
            textColor=colors.HexColor("#92400e"),
            leading=12,
        ),
        "footer": ParagraphStyle(
            "ReportFooter",
            parent=base["Normal"],
            fontSize=8,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#64748b"),
        ),
    }


def _safe(text: Any) -> str:
    if text is None or text == "":
        return NOT_RECORDED
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _cell_style() -> ParagraphStyle:
    return ParagraphStyle(
        "TableCell",
        fontName="Helvetica",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#0f172a"),
    )


def _header_style() -> ParagraphStyle:
    return ParagraphStyle(
        "TableHeader",
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#0f172a"),
    )


def _table(headers: list[str], rows: list[list[str]], col_widths: list[float]) -> Table:
    cell = _cell_style()
    header = _header_style()
    blank = [NOT_RECORDED] * len(headers)
    body_rows = rows or [blank]
    data = [
        [Paragraph(_safe(h), header) for h in headers],
        *[
            [Paragraph(_safe(value), cell) for value in row]
            for row in body_rows
        ],
    ]
    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#f8fafc")],
                ),
            ],
        ),
    )
    return table


def render_report_pdf(
    *,
    title: str,
    report_type: str,
    period_start: str,
    period_end: str,
    generated_at: datetime,
    project_label: str,
    commentary: str,
    snapshot: dict[str, Any],
    gaps: list[str],
) -> bytes:
    buffer = BytesIO()
    styles = _styles()
    page_width, _page_height = A4

    def _add_page_number(canvas, doc) -> None:  # noqa: ANN001
        canvas.saveState()
        page = canvas.getPageNumber()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawCentredString(
            page_width / 2,
            12 * mm,
            f"Page {page} · {project_label} · {period_start} to {period_end}",
        )
        canvas.restoreState()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=20 * mm,
        title=title,
    )

    usable = page_width - 32 * mm
    story: list[Any] = []

    story.append(Paragraph(_safe(title), styles["title"]))
    story.append(
        Paragraph(
            f"Report type: {_safe(report_type.title())} · "
            f"Project scope: {_safe(project_label)}",
            styles["meta"],
        ),
    )
    story.append(
        Paragraph(
            f"Reporting period: {_safe(period_start)} to {_safe(period_end)} · "
            f"Generated: {_safe(generated_at.strftime('%Y-%m-%d %H:%M UTC'))}",
            styles["meta"],
        ),
    )
    story.append(Spacer(1, 6))

    # Executive commentary
    story.append(Paragraph("1. Executive summary / commentary", styles["h2"]))
    story.append(
        Paragraph(_safe(commentary or NOT_RECORDED), styles["body"]),
    )

    # Health
    story.append(Paragraph("2. Overall project health", styles["h2"]))
    health_rows = []
    for project in (snapshot.get("health") or {}).get("projects") or []:
        health_rows.append(
            [
                project.get("name"),
                project.get("status"),
                project.get("health"),
                project.get("client"),
            ],
        )
    story.append(
        _table(
            ["Project", "Status", "Health", "Client"],
            health_rows,
            [usable * 0.35, usable * 0.2, usable * 0.2, usable * 0.25],
        ),
    )

    # Accomplishments
    story.append(Paragraph("3. Key accomplishments", styles["h2"]))
    accomplishments = snapshot.get("accomplishments") or []
    if accomplishments:
        for item in accomplishments:
            story.append(Paragraph(f"- {_safe(item)}", styles["body"]))
    else:
        story.append(Paragraph(NOT_RECORDED, styles["gap"]))

    # Tasks / milestones
    story.append(Paragraph("4. Tasks and milestones", styles["h2"]))
    task_rows = []
    for task in (snapshot.get("tasks") or {}).get("open_tasks") or []:
        task_rows.append(
            [
                task.get("title"),
                task.get("status"),
                task.get("due_date"),
                "Yes" if task.get("is_overdue") else "No",
            ],
        )
    story.append(
        KeepTogether(
            [
                Paragraph("Open / pending tasks", styles["body"]),
                _table(
                    ["Task", "Status", "Due", "Overdue"],
                    task_rows,
                    [usable * 0.45, usable * 0.2, usable * 0.2, usable * 0.15],
                ),
            ],
        ),
    )
    story.append(Spacer(1, 6))
    milestone_rows = []
    for item in snapshot.get("milestones") or []:
        milestone_rows.append(
            [
                item.get("title"),
                item.get("due_date"),
                item.get("status"),
            ],
        )
    story.append(
        KeepTogether(
            [
                Paragraph("Milestones", styles["body"]),
                _table(
                    ["Milestone", "Due date", "Status"],
                    milestone_rows,
                    [usable * 0.5, usable * 0.25, usable * 0.25],
                ),
            ],
        ),
    )

    # RAID — prefer full open list; fall back to critical_open
    story.append(Paragraph("5. Open risks and issues (RAID)", styles["h2"]))
    raid_source = snapshot.get("raid_open") or (
        (snapshot.get("raid") or {}).get("critical_open") or []
    )
    seen_raid: set[str] = set()
    raid_rows = []
    for item in raid_source:
        key = f"{item.get('raid_type')}|{item.get('title')}|{item.get('severity')}"
        if key in seen_raid:
            continue
        seen_raid.add(key)
        raid_rows.append(
            [
                item.get("raid_type"),
                item.get("title"),
                item.get("severity"),
                item.get("status"),
            ],
        )
    story.append(
        _table(
            ["Type", "Title", "Severity", "Status"],
            raid_rows,
            [usable * 0.15, usable * 0.45, usable * 0.2, usable * 0.2],
        ),
    )

    # Pending actions
    story.append(Paragraph("6. Pending and overdue actions", styles["h2"]))
    overdue = (snapshot.get("tasks") or {}).get("overdue_tasks") or []
    if overdue:
        for item in overdue:
            story.append(
                Paragraph(
                    f"- {_safe(item.get('title'))} "
                    f"(due {_safe(item.get('due_date'))})",
                    styles["body"],
                ),
            )
    else:
        story.append(Paragraph(NOT_RECORDED, styles["gap"]))

    # Commercial — never blend currencies
    story.append(Paragraph("7. PO and invoice summary", styles["h2"]))
    po_rows = []
    for po in (snapshot.get("commercial") or {}).get("purchase_orders") or []:
        po_rows.append(
            [
                po.get("po_number"),
                po.get("value"),
                po.get("currency"),
                po.get("status"),
            ],
        )
    story.append(Paragraph("Purchase orders (by currency, not blended)", styles["body"]))
    if po_rows:
        story.append(
            _table(
                ["PO number", "Value", "Currency", "Status"],
                po_rows,
                [usable * 0.3, usable * 0.25, usable * 0.2, usable * 0.25],
            ),
        )
    else:
        story.append(Paragraph(NOT_RECORDED, styles["gap"]))
    story.append(Spacer(1, 6))
    inv_rows = []
    for inv in (snapshot.get("commercial") or {}).get("invoices") or []:
        inv_rows.append(
            [
                inv.get("invoice_number"),
                inv.get("outstanding_amount"),
                inv.get("currency"),
                inv.get("status"),
                inv.get("pending_reason_display"),
            ],
        )
    story.append(Paragraph("Invoices", styles["body"]))
    if inv_rows:
        story.append(
            _table(
                ["Invoice", "Outstanding", "Currency", "Status", "Pending reason"],
                inv_rows,
                [
                    usable * 0.2,
                    usable * 0.18,
                    usable * 0.14,
                    usable * 0.18,
                    usable * 0.3,
                ],
            ),
        )
    else:
        story.append(Paragraph(NOT_RECORDED, styles["gap"]))

    # Decisions / escalations
    if len(story) > 40:
        story.append(PageBreak())
    story.append(Paragraph("8. Decisions and escalations", styles["h2"]))
    decisions = snapshot.get("decisions") or []
    escalations = snapshot.get("escalations") or []
    if decisions:
        for item in decisions:
            story.append(Paragraph(f"- Decision: {_safe(item)}", styles["body"]))
    else:
        story.append(Paragraph(f"Decisions: {NOT_RECORDED}", styles["gap"]))
    if escalations:
        for item in escalations:
            story.append(Paragraph(f"- Escalation: {_safe(item)}", styles["body"]))
    else:
        story.append(Paragraph(f"Escalations: {NOT_RECORDED}", styles["gap"]))

    # Next period
    story.append(Paragraph("9. Priorities for next period", styles["h2"]))
    priorities = snapshot.get("next_priorities") or []
    if priorities:
        for item in priorities:
            story.append(Paragraph(f"- {_safe(item)}", styles["body"]))
    else:
        story.append(Paragraph(NOT_RECORDED, styles["gap"]))

    # Gaps
    story.append(Paragraph("10. Data gaps", styles["h2"]))
    if gaps:
        for gap in gaps:
            story.append(Paragraph(f"- {_safe(gap)}", styles["gap"]))
    else:
        story.append(
            Paragraph(
                "No explicit gaps flagged at generation time.",
                styles["body"],
            ),
        )

    doc.build(story, onFirstPage=_add_page_number, onLaterPages=_add_page_number)
    return buffer.getvalue()
