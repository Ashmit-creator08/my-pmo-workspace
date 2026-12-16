from io import BytesIO

from app.pipelines.candidates import propose_candidates
from app.pipelines.extractors import extract_text


def test_txt_extraction_and_candidates() -> None:
    text = (
        "Action: Prepare UAT checklist\n"
        "Risk: Vendor delay on hardware\n"
        "Issue: Missing environment access\n"
        "Milestone: Go-live 2026-09-15\n"
        "Decision: Use blue/green deploy\n"
        "Reference PO-ALPHA-100 in the SOW\n"
    )
    result = extract_text("txt", text.encode("utf-8"))
    assert "UAT checklist" in result.text
    assert result.unsupported_reason is None

    candidates = propose_candidates(result.text)
    types = {item.entity_type for item in candidates}
    assert "task" in types or "action_item" in types
    assert "risk" in types or "issue" in types
    assert any("PO-ALPHA-100" in item.title.upper() for item in candidates)


def test_image_reports_unsupported_without_ocr() -> None:
    from PIL import Image

    buffer = BytesIO()
    Image.new("RGB", (16, 16), color=(20, 40, 60)).save(buffer, format="PNG")
    result = extract_text("png", buffer.getvalue())
    assert result.text == ""
    assert result.unsupported_reason
    reason = result.unsupported_reason.lower()
    assert "ocr" in reason


def test_corrupt_pdf_reports_clear_failure() -> None:
    result = extract_text("pdf", b"not-a-real-pdf")
    assert result.text == ""
    assert result.unsupported_reason
    assert "PDF" in result.unsupported_reason


def test_docx_xlsx_pptx_roundtrip_smoke() -> None:
    from docx import Document
    from openpyxl import Workbook
    from pptx import Presentation

    doc = Document()
    doc.add_paragraph("Action: Review DOCX extract")
    docx_buf = BytesIO()
    doc.save(docx_buf)
    docx_result = extract_text("docx", docx_buf.getvalue())
    assert "Review DOCX extract" in docx_result.text

    wb = Workbook()
    wb.active["A1"] = "Risk: Sheet risk"
    xlsx_buf = BytesIO()
    wb.save(xlsx_buf)
    xlsx_result = extract_text("xlsx", xlsx_buf.getvalue())
    assert "Sheet risk" in xlsx_result.text

    prs = Presentation()
    blank = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank)
    box = slide.shapes.add_textbox(0, 0, 3000000, 1000000)
    box.text_frame.text = "Milestone: Kickoff"
    pptx_buf = BytesIO()
    prs.save(pptx_buf)
    pptx_result = extract_text("pptx", pptx_buf.getvalue())
    assert "Kickoff" in pptx_result.text
