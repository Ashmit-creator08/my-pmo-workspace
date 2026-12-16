"""Text extractors for allowlisted document types. Never executes uploads."""

from __future__ import annotations

from dataclasses import dataclass, field
from io import BytesIO

from app.pipelines.ocr import ocr_image_bytes, ocr_is_available, ocr_pil_image


@dataclass
class ExtractionResult:
    text: str
    locators: list[str]
    unsupported_reason: str | None = None
    partial: bool = False
    ocr_used: bool = False
    section_map: dict[str, str] = field(default_factory=dict)


def extract_text(extension: str, data: bytes) -> ExtractionResult:
    ext = extension.lower().lstrip(".")
    if ext == "txt":
        return _extract_txt(data)
    if ext == "pdf":
        return _extract_pdf(data)
    if ext == "docx":
        return _extract_docx(data)
    if ext == "xlsx":
        return _extract_xlsx(data)
    if ext == "pptx":
        return _extract_pptx(data)
    if ext in {"jpg", "jpeg", "png"}:
        return _extract_image(ext, data)
    return ExtractionResult(
        text="",
        locators=[],
        unsupported_reason=f"No extractor registered for .{ext}",
        partial=True,
    )


def _extract_txt(data: bytes) -> ExtractionResult:
    for encoding in ("utf-8", "utf-16", "latin-1"):
        try:
            text = data.decode(encoding)
            return ExtractionResult(
                text=text.strip(),
                locators=["section:full_text"],
                section_map={"section:full_text": text.strip()},
            )
        except UnicodeDecodeError:
            continue
    return ExtractionResult(
        text="",
        locators=[],
        unsupported_reason="Could not decode text file encoding",
        partial=True,
    )


def _extract_pdf(data: bytes) -> ExtractionResult:
    try:
        from pypdf import PdfReader
    except ImportError:
        return ExtractionResult(
            text="",
            locators=[],
            unsupported_reason="PDF extractor unavailable (pypdf not installed)",
            partial=True,
        )
    try:
        reader = PdfReader(BytesIO(data))
        parts: list[str] = []
        locators: list[str] = []
        section_map: dict[str, str] = {}
        ocr_used = False
        ocr_notes: list[str] = []
        empty_pages = 0

        for index, page in enumerate(reader.pages, start=1):
            locator = f"page:{index}"
            page_text = (page.extract_text() or "").strip()
            # Heuristic table-ish blocks: keep consecutive lines with |
            # or multiple spaced columns as-is from text layer.
            if len(page_text) >= 40:
                block = f"[page {index}]\n{page_text}"
                parts.append(block)
                locators.append(locator)
                section_map[locator] = page_text
                continue

            empty_pages += 1
            # Attempt OCR on embedded images when text layer is scarce.
            ocr_chunks: list[str] = []
            try:
                resources = page.get("/Resources") or {}
                xobject = resources.get("/XObject") if resources else None
                if xobject is not None:
                    xobject = xobject.get_object()
                    for name in xobject:
                        obj = xobject[name]
                        if obj.get("/Subtype") != "/Image":
                            continue
                        raw = obj.get_data()
                        result = ocr_image_bytes(
                            raw,
                            locator=f"page:{index}:image",
                        )
                        if result.text:
                            ocr_chunks.append(result.text)
                            ocr_used = True
                        elif result.reason:
                            ocr_notes.append(result.reason)
            except Exception as exc:  # noqa: BLE001
                ocr_notes.append(f"page:{index} image OCR skipped: {exc}")

            if ocr_chunks:
                page_ocr = "\n".join(ocr_chunks).strip()
                block = f"[page {index} OCR]\n{page_ocr}"
                parts.append(block)
                locators.append(f"{locator}:ocr")
                section_map[f"{locator}:ocr"] = page_ocr
            elif ocr_is_available() is False and not page_text:
                ocr_notes.append(
                    f"page:{index} has little text; OCR unavailable",
                )

        text = "\n\n".join(parts).strip()
        if text:
            reason = None
            partial = False
            if empty_pages and ocr_notes and not ocr_used:
                reason = (
                    "Some PDF pages lacked a text layer. "
                    + "; ".join(dict.fromkeys(ocr_notes))[:400]
                )
                partial = True
            elif ocr_used:
                reason = "OCR used for one or more scanned/image pages"
                partial = False
            return ExtractionResult(
                text=text,
                locators=locators,
                unsupported_reason=reason,
                partial=partial,
                ocr_used=ocr_used,
                section_map=section_map,
            )

        if not ocr_is_available():
            return ExtractionResult(
                text="",
                locators=[],
                unsupported_reason=(
                    "PDF has little or no extractable text layer and OCR is "
                    "unavailable (install Tesseract + pytesseract for scanned PDFs)"
                ),
                partial=True,
            )
        return ExtractionResult(
            text="",
            locators=[],
            unsupported_reason=(
                "PDF text layer empty and OCR found no readable page images. "
                + "; ".join(dict.fromkeys(ocr_notes))[:300]
            ),
            partial=True,
            ocr_used=ocr_used,
        )
    except Exception as exc:  # noqa: BLE001
        return ExtractionResult(
            text="",
            locators=[],
            unsupported_reason=f"PDF extraction failed: {exc}",
            partial=True,
        )


def _extract_docx(data: bytes) -> ExtractionResult:
    try:
        from docx import Document
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except ImportError:
        return ExtractionResult(
            text="",
            locators=[],
            unsupported_reason=(
                "DOCX extractor unavailable (python-docx not installed)"
            ),
            partial=True,
        )
    try:
        document = Document(BytesIO(data))
        parts: list[str] = []
        locators: list[str] = []
        section_map: dict[str, str] = {}
        para_index = 0
        table_index = 0

        # Walk body in document order for paragraphs and tables.
        body = document.element.body
        for child in body.iterchildren():
            if child.tag.endswith("}p"):
                paragraph = Paragraph(child, document)
                text = paragraph.text.strip()
                if not text:
                    continue
                para_index += 1
                locator = f"docx:paragraph:{para_index}"
                parts.append(f"[paragraph {para_index}]\n{text}")
                locators.append(locator)
                section_map[locator] = text
            elif child.tag.endswith("}tbl"):
                table = Table(child, document)
                table_index += 1
                rows: list[str] = []
                for row in table.rows:
                    cells = [
                        cell.text.strip()
                        for cell in row.cells
                        if cell.text and cell.text.strip()
                    ]
                    if cells:
                        rows.append(" | ".join(cells))
                if rows:
                    locator = f"docx:table:{table_index}"
                    table_text = "\n".join(rows)
                    parts.append(f"[table {table_index}]\n{table_text}")
                    locators.append(locator)
                    section_map[locator] = table_text

        text = "\n\n".join(parts).strip()
        if not text:
            return ExtractionResult(
                text="",
                locators=[],
                unsupported_reason=(
                    "DOCX contained no readable paragraphs or tables"
                ),
                partial=True,
            )
        return ExtractionResult(
            text=text,
            locators=locators,
            section_map=section_map,
        )
    except Exception as exc:  # noqa: BLE001
        return ExtractionResult(
            text="",
            locators=[],
            unsupported_reason=f"DOCX extraction failed: {exc}",
            partial=True,
        )


def _extract_xlsx(data: bytes) -> ExtractionResult:
    try:
        from openpyxl import load_workbook
    except ImportError:
        return ExtractionResult(
            text="",
            locators=[],
            unsupported_reason=(
                "XLSX extractor unavailable (openpyxl not installed)"
            ),
            partial=True,
        )
    try:
        workbook = load_workbook(BytesIO(data), data_only=True, read_only=True)
        parts: list[str] = []
        locators: list[str] = []
        section_map: dict[str, str] = {}
        for sheet in workbook.worksheets:
            rows: list[str] = []
            for row_idx, row in enumerate(
                sheet.iter_rows(values_only=True),
                start=1,
            ):
                cells = [
                    str(cell).strip()
                    for cell in row
                    if cell is not None and str(cell).strip()
                ]
                if cells:
                    rows.append(f"R{row_idx}: " + " | ".join(cells))
            if rows:
                locator = f"sheet:{sheet.title}"
                sheet_text = "\n".join(rows[:500])
                parts.append(f"[sheet {sheet.title}]\n{sheet_text}")
                locators.append(locator)
                section_map[locator] = sheet_text
        text = "\n\n".join(parts).strip()
        if not text:
            return ExtractionResult(
                text="",
                locators=[],
                unsupported_reason="XLSX contained no readable cell values",
                partial=True,
            )
        return ExtractionResult(
            text=text,
            locators=locators,
            section_map=section_map,
        )
    except Exception as exc:  # noqa: BLE001
        return ExtractionResult(
            text="",
            locators=[],
            unsupported_reason=f"XLSX extraction failed: {exc}",
            partial=True,
        )


def _extract_pptx(data: bytes) -> ExtractionResult:
    try:
        from pptx import Presentation
    except ImportError:
        return ExtractionResult(
            text="",
            locators=[],
            unsupported_reason=(
                "PPTX extractor unavailable (python-pptx not installed)"
            ),
            partial=True,
        )
    try:
        presentation = Presentation(BytesIO(data))
        parts: list[str] = []
        locators: list[str] = []
        section_map: dict[str, str] = {}
        for index, slide in enumerate(presentation.slides, start=1):
            texts: list[str] = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text and shape.text.strip():
                    texts.append(shape.text.strip())
                if shape.has_table:
                    table = shape.table
                    for row in table.rows:
                        cells = [
                            cell.text.strip()
                            for cell in row.cells
                            if cell.text and cell.text.strip()
                        ]
                        if cells:
                            texts.append(" | ".join(cells))
            if texts:
                locator = f"slide:{index}"
                slide_text = "\n".join(texts)
                parts.append(f"[slide {index}]\n{slide_text}")
                locators.append(locator)
                section_map[locator] = slide_text
        text = "\n\n".join(parts).strip()
        if not text:
            return ExtractionResult(
                text="",
                locators=[],
                unsupported_reason="PPTX contained no readable slide text",
                partial=True,
            )
        return ExtractionResult(
            text=text,
            locators=locators,
            section_map=section_map,
        )
    except Exception as exc:  # noqa: BLE001
        return ExtractionResult(
            text="",
            locators=[],
            unsupported_reason=f"PPTX extraction failed: {exc}",
            partial=True,
        )


def _extract_image(extension: str, data: bytes) -> ExtractionResult:
    try:
        from PIL import Image
    except ImportError:
        return ExtractionResult(
            text="",
            locators=[],
            unsupported_reason=(
                "Image validation unavailable (Pillow not installed)"
            ),
            partial=True,
        )
    try:
        with Image.open(BytesIO(data)) as image:
            image.load()
            result = ocr_pil_image(image, locator=f"image:{extension}:ocr")
    except Exception as exc:  # noqa: BLE001
        return ExtractionResult(
            text="",
            locators=[],
            unsupported_reason=f"Invalid or corrupt image: {exc}",
            partial=True,
        )

    locator = f"image:{extension}:ocr"
    if result.text:
        return ExtractionResult(
            text=result.text,
            locators=[locator],
            ocr_used=True,
            section_map={locator: result.text},
        )
    return ExtractionResult(
        text="",
        locators=[f"image:{extension}"],
        unsupported_reason=result.reason
        or "OCR returned no readable text from the image",
        partial=True,
        ocr_used=result.available,
    )
