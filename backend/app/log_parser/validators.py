from __future__ import annotations

from pathlib import Path

ALLOWED_LOG_EXTENSIONS = {".log", ".txt", ".csv", ".json", ".jsonl"}
ALLOWED_KNOWLEDGE_EXTENSIONS = {".md", ".markdown", ".txt", ".json"}


class FileValidationError(ValueError):
    """Raised when an uploaded file fails extension, size, or content checks."""


def validate_log_upload(filename: str, content: bytes, max_size_bytes: int) -> tuple[str, str]:
    """Validate uploaded log file and return (file_format, decoded_text)."""
    if not filename:
        raise FileValidationError("Filename is required.")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_LOG_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_LOG_EXTENSIONS))
        raise FileValidationError(f"Unsupported file extension '{ext or '(none)'}'. Allowed: {allowed}")

    if not content or len(content.strip()) == 0:
        raise FileValidationError("Uploaded file is empty.")

    if len(content) > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        raise FileValidationError(f"File exceeds maximum allowed size of {max_mb:.1f} MB.")

    # Reject binary content (excessive null bytes)
    sample = content[:4096]
    if b"\x00" in sample:
        raise FileValidationError("Binary files are not supported. Please upload plain text, CSV, or JSON logs.")

    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            decoded = content.decode("latin-1")
        except UnicodeDecodeError as exc:
            raise FileValidationError("Unable to decode file content as UTF-8 or Latin-1 text.") from exc

    file_format = ext.lstrip(".")
    return file_format, decoded


def validate_knowledge_upload(filename: str, content: bytes, max_size_bytes: int) -> tuple[str, str]:
    """Validate uploaded knowledge base document and return (content_type, decoded_text)."""
    if not filename:
        raise FileValidationError("Filename is required.")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_KNOWLEDGE_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_KNOWLEDGE_EXTENSIONS))
        raise FileValidationError(f"Unsupported knowledge file extension '{ext or '(none)'}'. Allowed: {allowed}")

    if not content or len(content.strip()) == 0:
        raise FileValidationError("Uploaded knowledge document is empty.")

    if len(content) > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        raise FileValidationError(f"File exceeds maximum allowed size of {max_mb:.1f} MB.")

    if b"\x00" in content[:4096]:
        raise FileValidationError("Binary files are not supported for knowledge base documents.")

    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        decoded = content.decode("latin-1", errors="replace")

    content_type_map = {
        ".md": "markdown",
        ".markdown": "markdown",
        ".txt": "text",
        ".json": "json",
    }
    return content_type_map[ext], decoded
