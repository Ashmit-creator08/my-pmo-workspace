"""OCR helpers for images and scanned PDF pages.

Tesseract is optional. When unavailable, callers receive a clear reason
instead of invented text. Uploaded bytes are never executed.
"""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO


@dataclass
class OcrResult:
    text: str
    available: bool
    reason: str | None = None


def ocr_is_available() -> bool:
    try:
        import pytesseract
        from PIL import Image  # noqa: F401

        # Probe binary without requiring a real image decode first.
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def ocr_image_bytes(data: bytes, *, locator: str = "image:ocr") -> OcrResult:
    try:
        from PIL import Image
    except ImportError:
        return OcrResult(
            text="",
            available=False,
            reason="Pillow not installed; cannot OCR images",
        )
    try:
        image = Image.open(BytesIO(data))
        image.load()
    except Exception as exc:  # noqa: BLE001
        return OcrResult(
            text="",
            available=False,
            reason=f"Invalid image for OCR ({locator}): {exc}",
        )
    return ocr_pil_image(image, locator=locator)


def ocr_pil_image(image: object, *, locator: str = "image:ocr") -> OcrResult:
    try:
        import pytesseract
    except ImportError:
        return OcrResult(
            text="",
            available=False,
            reason=(
                "pytesseract not installed. Install pytesseract and the "
                "Tesseract binary to enable OCR."
            ),
        )
    try:
        text = (pytesseract.image_to_string(image) or "").strip()  # type: ignore[arg-type]
    except Exception as exc:  # noqa: BLE001
        return OcrResult(
            text="",
            available=False,
            reason=(
                f"OCR failed for {locator}: {exc}. "
                "Confirm Tesseract is installed and on PATH."
            ),
        )
    if not text:
        return OcrResult(
            text="",
            available=True,
            reason=f"OCR returned no readable text ({locator})",
        )
    return OcrResult(text=text, available=True, reason=None)
