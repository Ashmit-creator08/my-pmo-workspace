from dataclasses import dataclass

from app.core.config import get_settings
from app.core.errors import AppError

# Allowlisted extensions and MIME types. Uploaded bytes are never executed.
ALLOWED_EXTENSIONS: dict[str, set[str]] = {
    "pdf": {"application/pdf"},
    "docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/octet-stream",
    },
    "xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/octet-stream",
    },
    "pptx": {
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/octet-stream",
    },
    "jpg": {"image/jpeg"},
    "jpeg": {"image/jpeg"},
    "png": {"image/png"},
    "txt": {"text/plain", "application/octet-stream", "text/markdown"},
}

BLOCKED_EXTENSIONS = {
    "exe",
    "bat",
    "cmd",
    "com",
    "msi",
    "scr",
    "js",
    "jar",
    "ps1",
    "sh",
    "dll",
    "vbs",
}


@dataclass(frozen=True)
class ValidatedUpload:
    filename: str
    extension: str
    content_type: str
    size: int
    data: bytes


def normalize_extension(filename: str) -> str:
    name = (filename or "").strip()
    if "." not in name:
        return ""
    return name.rsplit(".", 1)[-1].lower()


def validate_upload(
    *,
    filename: str,
    content_type: str | None,
    data: bytes,
) -> ValidatedUpload:
    settings = get_settings()
    size = len(data)
    if size <= 0:
        raise AppError("empty_file", "Uploaded file is empty", status_code=400)
    if size > settings.max_upload_bytes:
        raise AppError(
            "file_too_large",
            f"File exceeds maximum size of {settings.max_upload_bytes} bytes",
            status_code=413,
        )

    extension = normalize_extension(filename)
    if not extension:
        raise AppError(
            "unsupported_file_type",
            "File extension is required",
            status_code=400,
        )
    if extension in BLOCKED_EXTENSIONS:
        raise AppError(
            "unsupported_file_type",
            f".{extension} files are not allowed",
            status_code=400,
        )
    if extension not in ALLOWED_EXTENSIONS:
        raise AppError(
            "unsupported_file_type",
            (
                f".{extension} is not supported. Allowed: "
                + ", ".join(sorted(ALLOWED_EXTENSIONS))
            ),
            status_code=400,
        )

    mime = (content_type or "application/octet-stream").split(";")[0].strip().lower()
    allowed_mimes = ALLOWED_EXTENSIONS[extension]
    if mime not in allowed_mimes and mime != "application/octet-stream":
        # Be strict when client declares an unexpected MIME.
        raise AppError(
            "unsupported_content_type",
            f"Content type {mime} is not allowed for .{extension}",
            status_code=400,
        )

    base_name = filename.replace("\\", "/").split("/")[-1].strip()
    safe_name = base_name or f"upload.{extension}"
    resolved_mime = (
        mime
        if mime != "application/octet-stream"
        else next(iter(allowed_mimes))
    )
    return ValidatedUpload(
        filename=safe_name,
        extension=extension,
        content_type=resolved_mime,
        size=size,
        data=data,
    )
