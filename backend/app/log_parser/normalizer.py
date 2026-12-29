from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Optional, Tuple

STANDARD_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")

_LEVEL_MAP = {
    "DEBUG": "DEBUG",
    "DBG": "DEBUG",
    "TRACE": "DEBUG",
    "VERBOSE": "DEBUG",
    "INFO": "INFO",
    "INF": "INFO",
    "INFORMATION": "INFO",
    "NOTICE": "INFO",
    "OK": "INFO",
    "WARN": "WARNING",
    "WARNING": "WARNING",
    "WRN": "WARNING",
    "ERROR": "ERROR",
    "ERR": "ERROR",
    "FAIL": "ERROR",
    "FAILED": "ERROR",
    "EXCEPTION": "ERROR",
    "CRITICAL": "CRITICAL",
    "CRIT": "CRITICAL",
    "FATAL": "CRITICAL",
    "SEVERE": "CRITICAL",
    "PANIC": "CRITICAL",
    "EMERG": "CRITICAL",
    "EMERGENCY": "CRITICAL",
    "ALERT": "CRITICAL",
}

_COMMON_TS_FORMATS = (
    "%Y-%m-%dT%H:%M:%S.%f%z",
    "%Y-%m-%dT%H:%M:%S%z",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M:%S.%f%z",
    "%Y-%m-%d %H:%M:%S%z",
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y-%m-%d %H:%M:%S,%f",
    "%Y-%m-%d %H:%M:%S",
    "%Y/%m/%d %H:%M:%S",
    "%d/%b/%Y:%H:%M:%S %z",
    "%d/%b/%Y:%H:%M:%S",
)

_SYSLOG_TS_RE = re.compile(r"^[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}$")


def normalize_level(raw_level: Optional[str], fallback_message: str = "") -> Tuple[str, Optional[str]]:
    """Normalize arbitrary log level strings to DEBUG/INFO/WARNING/ERROR/CRITICAL."""
    if raw_level:
        cleaned = str(raw_level).strip().strip("[]():").upper()
        if cleaned in _LEVEL_MAP:
            return _LEVEL_MAP[cleaned], str(raw_level).strip()
        for key, normalized in _LEVEL_MAP.items():
            if cleaned.startswith(key):
                return normalized, str(raw_level).strip()

    # Heuristic fallback from message text when level field is absent
    upper_msg = (fallback_message or "").upper()
    if any(tok in upper_msg for tok in ("FATAL", "PANIC", "OUT OF MEMORY", "OOMKILLED", "CRITICAL")):
        return "CRITICAL", None
    if any(tok in upper_msg for tok in ("EXCEPTION", "TRACEBACK", "TIMEOUT", "CONNECTION REFUSED", "FAILED", "ERROR")):
        return "ERROR", None
    if any(tok in upper_msg for tok in ("WARN", "RETRYING", "DEGRADED", "SLOW QUERY", "THROTTL")):
        return "WARNING", None
    return "INFO", (str(raw_level).strip() if raw_level else None)


def parse_timestamp(raw_ts: Optional[str | int | float]) -> Optional[datetime]:
    """Parse common timestamp representations into timezone-aware UTC datetimes."""
    if raw_ts is None:
        return None

    if isinstance(raw_ts, (int, float)):
        try:
            # Heuristic: epoch milliseconds vs seconds
            ts_val = float(raw_ts)
            if ts_val > 1e12:
                ts_val /= 1000.0
            if ts_val <= 0:
                return None
            return datetime.fromtimestamp(ts_val, tz=timezone.utc)
        except (OSError, OverflowError, ValueError):
            return None

    text = str(raw_ts).strip().strip("[]")
    if not text:
        return None

    # Numeric epoch string
    if re.fullmatch(r"\d{10}(\.\d+)?|\d{13}", text):
        try:
            val = float(text)
            if val > 1e12:
                val /= 1000.0
            return datetime.fromtimestamp(val, tz=timezone.utc)
        except (OSError, OverflowError, ValueError):
            return None

    # Handle trailing Z or comma decimal separator
    candidate = text.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(candidate)
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass

    for fmt in _COMMON_TS_FORMATS:
        try:
            dt = datetime.strptime(text, fmt)
            return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue

    if _SYSLOG_TS_RE.match(text):
        try:
            now_year = datetime.now(timezone.utc).year
            dt = datetime.strptime(f"{now_year} {text}", "%Y %b %d %H:%M:%S")
            return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return None

    return None


def generate_evidence_id(content_hash: str, line_number: int, raw_content: str) -> str:
    """Create a deterministic, stable evidence ID for a parsed log record."""
    payload = f"{content_hash}:{line_number}:{raw_content}".encode("utf-8", errors="ignore")
    digest = hashlib.sha256(payload).hexdigest()[:12].upper()
    return f"EV-{digest}"


def compute_content_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
