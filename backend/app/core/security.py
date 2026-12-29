from __future__ import annotations

import re
from pathlib import Path

_UNSAFE_FILENAME_CHARS = re.compile(r"[^A-Za-z0-9._-]+")
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_filename(filename: str) -> str:
    """Strip directory traversal components and unsafe characters from filenames."""
    base_name = Path(filename or "upload.log").name
    cleaned = _UNSAFE_FILENAME_CHARS.sub("_", base_name).strip("._")
    if not cleaned:
        return "upload.log"
    return cleaned[:160]


def sanitize_log_text(text: str) -> str:
    """Remove null/control bytes while preserving newlines and tabs."""
    if not text:
        return ""
    return _CONTROL_CHARS.sub("", text)


def mask_secret(value: str | None) -> str:
    """Never reveal secrets; return a safe status label only."""
    if not value or not value.strip():
        return "not_configured"
    return "configured"
