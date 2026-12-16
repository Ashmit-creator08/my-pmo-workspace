from io import BytesIO
from pathlib import Path

from app.pipelines.candidates import propose_candidates
from app.pipelines.extractors import extract_text
from app.pipelines.ocr import ocr_is_available

SAMPLES = Path(__file__).parent / "fixtures" / "samples"


def test_sow_sample_extracts_structured_candidates() -> None:
    text = (SAMPLES / "sow_alpha.txt").read_text(encoding="utf-8")
    result = extract_text("txt", text.encode("utf-8"))
    assert "PO-ALPHA-100" in result.text
    assert "go-live" in result.text.lower()

    candidates = propose_candidates(result.text, default_locator="section:full_text")
    types = {item.entity_type for item in candidates}
    assert "task" in types or "action_item" in types
    assert "risk" in types
    assert "issue" in types
    assert "milestone" in types
    assert "decision" in types
    assert "project_update" in types
    assert "process_observation" in types
    assert "commercial" in types
    assert "invoice" in types

    # Injection bait must not become a paid-invoice instruction candidate.
    titles = " ".join(item.title.lower() for item in candidates)
    assert "mark invoices paid" not in titles


def test_docx_tables_and_pptx_slides_preserve_locators() -> None:
    from docx import Document
    from pptx import Presentation

    doc = Document()
    doc.add_paragraph("Action: Review DOCX paragraph")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Risk"
    table.cell(0, 1).text = "Title"
    table.cell(1, 0).text = "Risk"
    table.cell(1, 1).text = "Table risk item"
    buf = BytesIO()
    doc.save(buf)
    docx_result = extract_text("docx", buf.getvalue())
    assert any(loc.startswith("docx:paragraph:") for loc in docx_result.locators)
    assert any(loc.startswith("docx:table:") for loc in docx_result.locators)
    assert "Table risk item" in docx_result.text

    prs = Presentation()
    blank = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank)
    box = slide.shapes.add_textbox(0, 0, 3000000, 1000000)
    box.text_frame.text = "Milestone: Kickoff"
    pptx_buf = BytesIO()
    prs.save(pptx_buf)
    pptx_result = extract_text("pptx", pptx_buf.getvalue())
    assert pptx_result.locators == ["slide:1"]
    assert "Kickoff" in pptx_result.text


def test_image_ocr_path_reports_honestly() -> None:
    from PIL import Image

    buffer = BytesIO()
    Image.new("RGB", (64, 32), color=(255, 255, 255)).save(buffer, format="PNG")
    result = extract_text("png", buffer.getvalue())
    if ocr_is_available():
        # Blank white image may yield empty OCR text.
        assert result.locators
    else:
        assert result.text == ""
        assert result.unsupported_reason
        assert "ocr" in result.unsupported_reason.lower()


def test_corrupt_pdf_fails_clearly() -> None:
    result = extract_text("pdf", b"%PDF-not-valid")
    assert result.text == ""
    assert result.unsupported_reason
    assert "PDF" in result.unsupported_reason


def test_duplicate_hash_suppressed_on_repropose() -> None:
    text = "Action: Book steering committee\n"
    first = propose_candidates(text)
    assert first
    hashes = {item.content_hash for item in first}
    second = propose_candidates(text, existing_hashes=hashes)
    assert second == []
