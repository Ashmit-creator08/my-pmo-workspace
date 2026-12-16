import pytest

from app.core.errors import AppError
from app.services.file_validation import validate_upload

DOCX = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PPTX = (
    "application/vnd.openxmlformats-officedocument.presentationml.presentation"
)


def test_accepts_supported_extensions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAX_UPLOAD_BYTES", "1000")
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        for name, mime in [
            ("notes.txt", "text/plain"),
            ("brief.pdf", "application/pdf"),
            ("spec.docx", DOCX),
            ("grid.xlsx", XLSX),
            ("deck.pptx", PPTX),
            ("photo.jpg", "image/jpeg"),
            ("photo.jpeg", "image/jpeg"),
            ("diagram.png", "image/png"),
        ]:
            result = validate_upload(
                filename=name,
                content_type=mime,
                data=b"hello-world-content",
            )
            assert result.extension in name
    finally:
        get_settings.cache_clear()


def test_rejects_exe_and_oversize(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAX_UPLOAD_BYTES", "20")
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        with pytest.raises(AppError) as blocked:
            validate_upload(
                filename="malware.exe",
                content_type="application/octet-stream",
                data=b"MZ",
            )
        assert blocked.value.code == "unsupported_file_type"

        with pytest.raises(AppError) as oversized:
            validate_upload(
                filename="big.txt",
                content_type="text/plain",
                data=b"x" * 50,
            )
        assert oversized.value.status_code == 413
    finally:
        get_settings.cache_clear()
