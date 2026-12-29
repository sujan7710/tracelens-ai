from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.core.security import sanitize_log_text
from app.log_parser.normalizer import generate_evidence_id, normalize_level, parse_timestamp

# Common log line patterns
_STRUCTURED_PIPE_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\s*"
    r"(?:\|\s*|\s+)"
    r"(?:\[?(?P<level>TRACE|DEBUG|DBG|INFO|INF|NOTICE|WARN|WARNING|WRN|ERROR|ERR|CRITICAL|CRIT|FATAL|SEVERE|PANIC)\]?)\s*"
    r"(?:\|\s*|\s+)"
    r"(?:\[(?P<service_bracket>[^\]]+)\]|(?P<service_plain>[A-Za-z0-9._-]+)(?:\s*\|\s*|:\s+))"
    r"(?:\s*(?:\|\s*)?)"
    r"(?P<message>.*)$",
    re.IGNORECASE,
)

_LEVEL_FIRST_RE = re.compile(
    r"^(?:\[?(?P<level>TRACE|DEBUG|DBG|INFO|INF|WARN|WARNING|ERROR|ERR|CRITICAL|FATAL|SEVERE)\]?)\s+"
    r"(?P<ts>\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\s+"
    r"(?:\[(?P<service>[^\]]+)\]\s*)?"
    r"(?P<message>.*)$",
    re.IGNORECASE,
)

_SYSLOG_RE = re.compile(
    r"^(?P<ts>[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})\s+"
    r"(?P<host>[A-Za-z0-9._-]+)\s+"
    r"(?P<service>[A-Za-z0-9._/-]+)(?:\[\d+\])?:\s*"
    r"(?P<message>.*)$"
)

_TS_MESSAGE_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\s+(?P<message>.*)$"
)

_CORR_ID_RE = re.compile(
    r"\b(?:correlation[_-]?id|corr[_-]?id|request[_-]?id|req[_-]?id|trace[_-]?id)\s*[=:]\s*[\"']?([A-Za-z0-9_.:-]+)",
    re.IGNORECASE,
)

_EXCEPTION_HINT_RE = re.compile(
    r"(?:Exception|Error|Traceback|Caused by:|SQLException|TimeoutError|OperationalError|ConnectionRefusedError|KeyError|ValueError)",
    re.IGNORECASE,
)

_CONTINUATION_RE = re.compile(
    r"^(?:\s{2,}|\t+|Traceback \(most recent call last\):|Caused by:|File \".+\", line \d+|\s*at\s+[\w.$<>]+\()"
)

_SERVICE_INLINE_RE = re.compile(r"\bservice\s*[=:]\s*[\"']?([A-Za-z0-9_.-]+)", re.IGNORECASE)


@dataclass
class ParsedLogRecord:
    line_number: int
    evidence_id: str
    timestamp: Optional[datetime]
    timestamp_raw: Optional[str]
    level: str
    level_raw: Optional[str]
    service: str
    message: str
    exception_details: Optional[str]
    correlation_id: Optional[str]
    raw_content: str
    parse_status: str  # "parsed" | "partial" | "malformed"
    extra_metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ParseResult:
    records: List[ParsedLogRecord]
    total_lines: int
    parsed_count: int
    malformed_count: int


def _extract_correlation_id(text: str, mapping: Optional[Dict[str, Any]] = None) -> Optional[str]:
    if mapping:
        for key in ("correlation_id", "request_id", "trace_id", "req_id", "corr_id", "x_request_id", "traceId", "requestId"):
            val = mapping.get(key)
            if val is not None and str(val).strip():
                return str(val).strip()[:120]
    match = _CORR_ID_RE.search(text or "")
    if match:
        return match.group(1).strip(".,;)")[:120]
    return None


def _extract_exception_from_message(message: str, explicit: Optional[str] = None) -> Optional[str]:
    if explicit and str(explicit).strip():
        return str(explicit).strip()
    if "|" in message:
        parts = [p.strip() for p in message.split("|")]
        for p in parts:
            if p.lower().startswith(("exception=", "error=", "exc=")):
                return p.split("=", 1)[1].strip()
    if _EXCEPTION_HINT_RE.search(message):
        # Return concise exception excerpt when embedded inside message
        m = re.search(r"([A-Za-z0-9_.]+(?:Exception|Error)(?::\s*[^|;\n]+)?)", message)
        if m:
            return m.group(1).strip()
    return None


def _clean_message_service(raw_service: Optional[str], message: str) -> str:
    if raw_service and raw_service.strip():
        return raw_service.strip().strip("[]")[:120]
    m = _SERVICE_INLINE_RE.search(message or "")
    if m:
        return m.group(1).strip()[:120]
    return "unknown-service"


def _parse_json_object(obj: Dict[str, Any], line_number: int, raw_line: str, content_hash: str) -> ParsedLogRecord:
    ts_raw = (
        obj.get("timestamp")
        or obj.get("time")
        or obj.get("ts")
        or obj.get("@timestamp")
        or obj.get("datetime")
        or obj.get("date")
    )
    ts = parse_timestamp(ts_raw)
    raw_level = obj.get("level") or obj.get("severity") or obj.get("log_level") or obj.get("lvl")
    message = str(obj.get("message") or obj.get("msg") or obj.get("event") or obj.get("log") or "").strip()
    if not message:
        message = json.dumps(obj, ensure_ascii=False)[:500]
    service = _clean_message_service(
        str(obj.get("service") or obj.get("app") or obj.get("logger") or obj.get("component") or ""),
        message,
    )
    level, level_raw = normalize_level(str(raw_level) if raw_level is not None else None, message)
    exc = obj.get("exception") or obj.get("error") or obj.get("stack_trace") or obj.get("traceback")
    if isinstance(exc, dict):
        exc = json.dumps(exc, ensure_ascii=False)
    exc_str = _extract_exception_from_message(message, str(exc) if exc is not None else None)
    corr_id = _extract_correlation_id(message, obj)

    known_keys = {
        "timestamp", "time", "ts", "@timestamp", "datetime", "date",
        "level", "severity", "log_level", "lvl",
        "message", "msg", "event", "log",
        "service", "app", "logger", "component",
        "exception", "error", "stack_trace", "traceback",
        "correlation_id", "request_id", "trace_id", "req_id", "corr_id",
        "x_request_id", "traceId", "requestId",
    }
    extra = {k: v for k, v in obj.items() if k not in known_keys}
    parse_status = "parsed" if (ts is not None and raw_level is not None) else "partial"

    return ParsedLogRecord(
        line_number=line_number,
        evidence_id=generate_evidence_id(content_hash, line_number, raw_line),
        timestamp=ts,
        timestamp_raw=str(ts_raw) if ts_raw is not None else None,
        level=level,
        level_raw=level_raw,
        service=service,
        message=message,
        exception_details=exc_str,
        correlation_id=corr_id,
        raw_content=raw_line,
        parse_status=parse_status,
        extra_metadata=extra,
    )


def _parse_text_line(line: str, line_number: int, content_hash: str) -> ParsedLogRecord:
    stripped = line.strip()

    # Try JSON-lines embedded inside .log/.txt files
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            obj = json.loads(stripped)
            if isinstance(obj, dict):
                return _parse_json_object(obj, line_number, stripped, content_hash)
        except json.JSONDecodeError:
            pass

    # Pattern 1: TIMESTAMP LEVEL [service] message  OR  TIMESTAMP | LEVEL | service | message
    m = _STRUCTURED_PIPE_RE.match(stripped)
    if m:
        ts_raw = m.group("ts")
        ts = parse_timestamp(ts_raw)
        message = m.group("message").strip()
        service = _clean_message_service(m.group("service_bracket") or m.group("service_plain"), message)
        level, level_raw = normalize_level(m.group("level"), message)
        exc = _extract_exception_from_message(message)
        corr_id = _extract_correlation_id(message)
        return ParsedLogRecord(
            line_number=line_number,
            evidence_id=generate_evidence_id(content_hash, line_number, stripped),
            timestamp=ts,
            timestamp_raw=ts_raw,
            level=level,
            level_raw=level_raw,
            service=service,
            message=message,
            exception_details=exc,
            correlation_id=corr_id,
            raw_content=stripped,
            parse_status="parsed" if ts is not None else "partial",
        )

    # Pattern 2: LEVEL TIMESTAMP [service] message
    m = _LEVEL_FIRST_RE.match(stripped)
    if m:
        ts_raw = m.group("ts")
        ts = parse_timestamp(ts_raw)
        message = m.group("message").strip()
        service = _clean_message_service(m.group("service"), message)
        level, level_raw = normalize_level(m.group("level"), message)
        return ParsedLogRecord(
            line_number=line_number,
            evidence_id=generate_evidence_id(content_hash, line_number, stripped),
            timestamp=ts,
            timestamp_raw=ts_raw,
            level=level,
            level_raw=level_raw,
            service=service,
            message=message,
            exception_details=_extract_exception_from_message(message),
            correlation_id=_extract_correlation_id(message),
            raw_content=stripped,
            parse_status="parsed" if ts is not None else "partial",
        )

    # Pattern 3: Syslog format
    m = _SYSLOG_RE.match(stripped)
    if m:
        ts_raw = m.group("ts")
        ts = parse_timestamp(ts_raw)
        message = m.group("message").strip()
        level, level_raw = normalize_level(None, message)
        return ParsedLogRecord(
            line_number=line_number,
            evidence_id=generate_evidence_id(content_hash, line_number, stripped),
            timestamp=ts,
            timestamp_raw=ts_raw,
            level=level,
            level_raw=level_raw,
            service=_clean_message_service(m.group("service"), message),
            message=message,
            exception_details=_extract_exception_from_message(message),
            correlation_id=_extract_correlation_id(message),
            raw_content=stripped,
            parse_status="partial",
            extra_metadata={"host": m.group("host")},
        )

    # Pattern 4: Timestamp followed by unstructured message
    m = _TS_MESSAGE_RE.match(stripped)
    if m:
        ts_raw = m.group("ts")
        ts = parse_timestamp(ts_raw)
        message = m.group("message").strip()
        level, level_raw = normalize_level(None, message)
        return ParsedLogRecord(
            line_number=line_number,
            evidence_id=generate_evidence_id(content_hash, line_number, stripped),
            timestamp=ts,
            timestamp_raw=ts_raw,
            level=level,
            level_raw=level_raw,
            service=_clean_message_service(None, message),
            message=message,
            exception_details=_extract_exception_from_message(message),
            correlation_id=_extract_correlation_id(message),
            raw_content=stripped,
            parse_status="partial",
        )

    # Unrecognized / malformed line — preserve gracefully!
    level, level_raw = normalize_level(None, stripped)
    return ParsedLogRecord(
        line_number=line_number,
        evidence_id=generate_evidence_id(content_hash, line_number, stripped),
        timestamp=None,
        timestamp_raw=None,
        level=level,
        level_raw=level_raw,
        service=_clean_message_service(None, stripped),
        message=stripped,
        exception_details=_extract_exception_from_message(stripped),
        correlation_id=_extract_correlation_id(stripped),
        raw_content=stripped,
        parse_status="malformed",
    )


def parse_logs(
    content: str,
    file_format: str,
    content_hash: str,
    max_entries: int = 10000,
) -> ParseResult:
    """Parse log text in log/txt/csv/json/jsonl format while preserving malformed records."""
    sanitized = sanitize_log_text(content)
    fmt = file_format.lower().lstrip(".")
    records: List[ParsedLogRecord] = []
    total_lines = 0

    if fmt == "json":
        try:
            payload = json.loads(sanitized)
            if isinstance(payload, list):
                items = payload
            elif isinstance(payload, dict):
                for key in ("logs", "entries", "records", "events", "items"):
                    if isinstance(payload.get(key), list):
                        items = payload[key]
                        break
                else:
                    items = [payload]
            else:
                items = [payload]

            total_lines = len(items)
            for idx, item in enumerate(items[:max_entries], start=1):
                if isinstance(item, dict):
                    raw_line = json.dumps(item, ensure_ascii=False)
                    records.append(_parse_json_object(item, idx, raw_line, content_hash))
                else:
                    raw_line = str(item)
                    rec = _parse_text_line(raw_line, idx, content_hash)
                    rec.parse_status = "malformed"
                    records.append(rec)
        except json.JSONDecodeError:
            # Fall back to JSONL / line-by-line parsing so malformed JSON is still preserved
            return parse_logs(sanitized, "jsonl", content_hash, max_entries=max_entries)

    elif fmt == "jsonl":
        lines = [ln for ln in sanitized.splitlines() if ln.strip()]
        total_lines = len(lines)
        for idx, line in enumerate(lines[:max_entries], start=1):
            stripped = line.strip()
            try:
                obj = json.loads(stripped)
                if isinstance(obj, dict):
                    records.append(_parse_json_object(obj, idx, stripped, content_hash))
                    continue
            except json.JSONDecodeError:
                pass
            rec = _parse_text_line(stripped, idx, content_hash)
            rec.parse_status = "malformed"
            records.append(rec)

    elif fmt == "csv":
        reader = csv.DictReader(io.StringIO(sanitized))
        if not reader.fieldnames:
            lines = [ln for ln in sanitized.splitlines() if ln.strip()]
            total_lines = len(lines)
            for idx, line in enumerate(lines[:max_entries], start=1):
                rec = _parse_text_line(line, idx, content_hash)
                rec.parse_status = "malformed"
                records.append(rec)
        else:
            rows = list(reader)
            total_lines = len(rows)
            for idx, row in enumerate(rows[:max_entries], start=1):
                normalized_row = {
                    (k.strip().lower() if k else f"col_{i}"): (v.strip() if isinstance(v, str) else v)
                    for i, (k, v) in enumerate(row.items())
                }
                raw_line = json.dumps(normalized_row, ensure_ascii=False)
                records.append(_parse_json_object(normalized_row, idx, raw_line, content_hash))

    else:
        raw_lines = sanitized.splitlines()
        non_empty = [ln for ln in raw_lines if ln.strip()]
        total_lines = len(non_empty)
        line_num = 0
        for line in raw_lines:
            if not line.strip():
                continue
            line_num += 1
            if records and _CONTINUATION_RE.match(line):
                prev = records[-1]
                cont = line.rstrip()
                prev.raw_content = f"{prev.raw_content}\n{cont}"
                prev.exception_details = (
                    f"{prev.exception_details}\n{cont.strip()}"
                    if prev.exception_details
                    else cont.strip()
                )
                continue

            if len(records) >= max_entries:
                break

            records.append(_parse_text_line(line, line_num, content_hash))

    parsed_count = sum(1 for r in records if r.parse_status in ("parsed", "partial"))
    malformed_count = sum(1 for r in records if r.parse_status == "malformed")
    return ParseResult(
        records=records,
        total_lines=total_lines,
        parsed_count=parsed_count,
        malformed_count=malformed_count,
    )
