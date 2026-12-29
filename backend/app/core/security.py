from __future__ import annotations

import hmac
import re
from pathlib import Path

from fastapi import HTTPException, Request, status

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


def require_destructive_access(request: Request) -> None:
    """
    Protect destructive endpoints (delete/reset) when DEMO_PROTECT_DESTRUCTIVE=true.
    - If DEMO_ADMIN_TOKEN is configured, require matching X-Demo-Admin-Token header.
    - If DEMO_ADMIN_TOKEN is empty, block anonymous destructive calls with 403.
    - In local dev (DEMO_PROTECT_DESTRUCTIVE=false), allow normally.
    """
    from app.core.config import get_settings

    settings = get_settings()
    if not settings.demo_protect_destructive:
        return

    expected = settings.demo_admin_token.strip()
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Destructive delete/reset actions are disabled on this public demo instance.",
        )

    provided = request.headers.get("x-demo-admin-token", "").strip()
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Valid admin token required for this action on the public demo instance.",
        )
