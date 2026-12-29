from __future__ import annotations

import pytest

from app.core.security import sanitize_filename
from app.log_parser.validators import FileValidationError, validate_knowledge_upload, validate_log_upload


def test_validate_log_upload_valid():
    fmt, text = validate_log_upload("app.log", b"2026-12-29T00:00:00Z INFO svc hello", 1024)
    assert fmt == "log"
    assert "hello" in text


def test_validate_log_upload_rejects_bad_extension():
    with pytest.raises(FileValidationError, match="Unsupported file extension"):
        validate_log_upload("malware.exe", b"hello", 1024)


def test_validate_log_upload_rejects_empty_and_oversized_and_binary():
    with pytest.raises(FileValidationError, match="empty"):
        validate_log_upload("empty.log", b"   ", 1024)

    with pytest.raises(FileValidationError, match="maximum allowed size"):
        validate_log_upload("big.log", b"a" * 2048, 1024)

    with pytest.raises(FileValidationError, match="Binary"):
        validate_log_upload("bin.log", b"abc\x00\x00def", 1024)


def test_validate_knowledge_upload_and_sanitize_filename():
    ctype, text = validate_knowledge_upload("runbook.md", b"# DB Runbook", 1024)
    assert ctype == "markdown"
    assert text == "# DB Runbook"
    assert sanitize_filename("../../etc/passwd.log") == "passwd.log"
