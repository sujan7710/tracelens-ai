from __future__ import annotations

import pytest

from app.log_parser.normalizer import compute_content_hash, generate_evidence_id, normalize_level, parse_timestamp
from app.log_parser.parser import parse_logs


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("DEBUG", "DEBUG"),
        ("trace", "DEBUG"),
        ("INFO", "INFO"),
        ("notice", "INFO"),
        ("WARN", "WARNING"),
        ("[warning]", "WARNING"),
        ("ERR", "ERROR"),
        ("error:", "ERROR"),
        ("FATAL", "CRITICAL"),
        ("CRIT", "CRITICAL"),
        ("SEVERE", "CRITICAL"),
    ],
)
def test_normalize_level_variants(raw: str, expected: str):
    level, raw_kept = normalize_level(raw)
    assert level == expected
    assert raw_kept is not None


def test_parse_timestamp_formats():
    assert parse_timestamp("2026-12-29T08:10:00.102Z") is not None
    assert parse_timestamp("2026-12-29 08:10:00") is not None
    assert parse_timestamp("2026-12-29 08:10:00,450") is not None
    assert parse_timestamp("29/Dec/2026:08:10:00 +0000") is not None
    assert parse_timestamp(1735460000) is not None
    assert parse_timestamp(1735460000123) is not None
    assert parse_timestamp("not-a-timestamp") is None


def test_parse_pipe_delimited_with_traceback_and_malformed_line():
    raw = (
        "2026-12-29T08:10:00Z | WARN | order-service | Slow query detected | correlation_id=req-100\n"
        "2026-12-29T08:10:02Z | ERROR | order-service | Pool exhausted | exception=SQLException: timeout | correlation_id=req-101\n"
        "  Caused by: org.postgresql.util.PSQLException: too many connections\n"
        "corrupted line without any valid markers\n"
    )
    h = compute_content_hash(raw.encode("utf-8"))
    result = parse_logs(raw, "log", h)

    assert len(result.records) == 3
    assert result.parsed_count == 2
    assert result.malformed_count == 1

    warn_rec, err_rec, bad_rec = result.records
    assert warn_rec.level == "WARNING"
    assert warn_rec.service == "order-service"
    assert warn_rec.correlation_id == "req-100"

    assert err_rec.level == "ERROR"
    assert "Caused by:" in (err_rec.exception_details or "")
    assert "Caused by:" in err_rec.raw_content

    assert bad_rec.parse_status == "malformed"
    assert bad_rec.raw_content == "corrupted line without any valid markers"


def test_parse_json_and_csv_and_stable_evidence_ids():
    json_payload = '[{"timestamp":"2026-12-29T09:00:00Z","level":"fatal","service":"auth-service","request_id":"req-9","message":"Brute force threshold exceeded"}]'
    h = compute_content_hash(json_payload.encode("utf-8"))
    res1 = parse_logs(json_payload, "json", h)
    res2 = parse_logs(json_payload, "json", h)

    assert res1.records[0].level == "CRITICAL"
    assert res1.records[0].correlation_id == "req-9"
    assert res1.records[0].evidence_id.startswith("EV-")
    assert res1.records[0].evidence_id == res2.records[0].evidence_id
    assert res1.records[0].evidence_id == generate_evidence_id(h, 1, res1.records[0].raw_content)

    csv_payload = "timestamp,level,service,message,correlation_id\n2026-12-29T10:00:00Z,ERR,payment-service,Read timed out,req-csv-1\n"
    ch = compute_content_hash(csv_payload.encode("utf-8"))
    csv_res = parse_logs(csv_payload, "csv", ch)
    assert len(csv_res.records) == 1
    assert csv_res.records[0].level == "ERROR"
    assert csv_res.records[0].service == "payment-service"
    assert csv_res.records[0].correlation_id == "req-csv-1"
