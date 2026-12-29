from __future__ import annotations

from datetime import datetime, timedelta, timezone
from io import BytesIO

from app.anomaly.detector import detect_anomalies, detect_anomaly_findings
from app.correlation.correlator import correlate_event_chains
from app.log_parser.parser import ParsedLogRecord
from app.models.entities import KnowledgeDocument
from app.rag.retriever import chunk_document_text, rank_documents_tfidf


def _rec(idx: int, sec: int, level: str, service: str, message: str, exc: str | None = None, cid: str | None = None) -> ParsedLogRecord:
    base = datetime(2026, 12, 29, 12, 0, 0, tzinfo=timezone.utc)
    return ParsedLogRecord(
        line_number=idx,
        evidence_id=f"EV-{idx:012d}",
        timestamp=base + timedelta(seconds=sec),
        timestamp_raw=None,
        level=level,
        level_raw=level,
        service=service,
        message=message,
        exception_details=exc,
        correlation_id=cid,
        raw_content=message,
        parse_status="parsed",
    )


def test_single_isolated_error_is_not_flagged_as_anomaly():
    records = [
        _rec(1, 0, "INFO", "billing-service", "Invoice generated"),
        _rec(2, 15, "INFO", "billing-service", "Invoice emailed"),
        _rec(3, 30, "ERROR", "billing-service", "Optional promo coupon parse failed"),
        _rec(4, 45, "INFO", "billing-service", "Checkout finished"),
        _rec(5, 60, "INFO", "billing-service", "Health check OK"),
    ]
    findings = detect_anomaly_findings(records)
    assert findings == []
    assert detect_anomalies(records) == {}


def test_error_burst_and_repeated_exception_detection():
    records = [
        _rec(1, 0, "INFO", "order-service", "Healthy"),
        _rec(2, 120, "INFO", "order-service", "Healthy"),
        _rec(3, 240, "INFO", "order-service", "Healthy"),
        _rec(4, 300, "ERROR", "order-service", "Pool exhausted", exc="SQLException: HikariPool-1 timeout"),
        _rec(5, 305, "ERROR", "order-service", "Pool exhausted", exc="SQLException: HikariPool-1 timeout"),
        _rec(6, 310, "ERROR", "order-service", "Pool exhausted", exc="SQLException: HikariPool-1 timeout"),
        _rec(7, 315, "ERROR", "order-service", "Pool exhausted", exc="SQLException: HikariPool-1 timeout"),
    ]
    findings = detect_anomaly_findings(records)
    types = {f.anomaly_type for f in findings}
    assert "error_burst" in types
    assert "repeated_exception" in types
    for f in findings:
        assert f.anomaly_id.startswith("ANM-")
        assert f.affected_service == "order-service"
        assert len(f.evidence_ids) >= 3
        assert f.severity in ("LOW", "MEDIUM", "HIGH", "CRITICAL")


def test_correlation_shared_id_and_dependency_chain():
    records = [
        _rec(1, 10, "WARNING", "order-service", "Pool utilization high", cid="req-x1"),
        _rec(2, 15, "ERROR", "order-service", "Database connection pool exhausted", exc="SQLException: HikariPool timeout", cid="req-x1"),
        _rec(3, 16, "ERROR", "api-gateway", "Upstream HTTP 500 returned", exc="UpstreamServiceException: order-service 500", cid="req-x1"),
        _rec(4, 22, "ERROR", "billing-service", "Database connection pool exhausted", exc="SQLException: HikariPool timeout", cid="req-x2"),
        _rec(5, 24, "ERROR", "api-gateway", "Upstream HTTP 500 returned", exc="UpstreamServiceException: billing-service 500", cid="req-x2"),
        _rec(6, 28, "CRITICAL", "order-service", "Readiness probe failed", cid="req-x3"),
    ]
    chains = correlate_event_chains(records)
    assert len(chains) >= 2
    shared = [c for c in chains if c.correlation_type == "shared_correlation_id"]
    assert shared
    assert any("observed_facts" in c.to_dict() and len(c.observed_facts) > 0 for c in shared)
    assert any(len(c.inferred_relationships) > 0 for c in shared)
    assert shared[0].correlation_id.startswith("COR-")


def test_chunked_rag_returns_real_source_references(db_session):
    long_db = (
        "# PostgreSQL Pool Exhaustion\n\n"
        + ("General overview text. " * 20)
        + "\n\n## Investigation Steps\nCheck pg_stat_activity for idle-in-transaction sessions and HikariPool timeouts."
    )
    doc_db = KnowledgeDocument(
        title="Postgres Pool Runbook",
        category="runbook",
        tags="postgres,hikaripool",
        content=long_db,
        content_type="markdown",
        file_size=len(long_db),
        source_type="seed",
    )
    doc_auth = KnowledgeDocument(
        title="JWT Auth Guide",
        category="security",
        tags="jwt,401",
        content="# JWT\nCheck InvalidSignatureError and rotated JWKS keys.",
        content_type="markdown",
        file_size=60,
        source_type="seed",
    )
    db_session.add_all([doc_db, doc_auth])
    db_session.commit()

    chunks = chunk_document_text(long_db, max_chars=300)
    assert len(chunks) >= 2

    hits = rank_documents_tfidf("hikaripool idle in transaction sessions", [doc_db, doc_auth], top_k=2)
    assert hits[0].document.id == doc_db.id
    assert hits[0].score > 0
    assert "idle-in-transaction" in hits[0].snippet.lower() or "hikaripool" in hits[0].snippet.lower()


def test_investigation_api_persistence_and_chat_isolation(client):
    # Upload two distinct incidents
    inc_a_log = (
        "2026-12-29T08:10:00Z | WARNING | order-service | Pool utilization high | correlation_id=req-a1\n"
        "2026-12-29T08:10:05Z | ERROR | order-service | Database connection pool exhausted | exception=SQLException: HikariPool timeout | correlation_id=req-a1\n"
        "2026-12-29T08:10:06Z | ERROR | api-gateway | Upstream HTTP 500 returned | correlation_id=req-a1\n"
        "2026-12-29T08:10:09Z | ERROR | order-service | Database connection pool exhausted | exception=SQLException: HikariPool timeout | correlation_id=req-a2\n"
        "2026-12-29T08:10:12Z | CRITICAL | order-service | Readiness probe failed for primary PostgreSQL | correlation_id=req-a3\n"
    ).encode("utf-8")

    inc_b_log = (
        "2026-12-29T09:10:00Z | ERROR | auth-service | 401 Unauthorized: Invalid credentials | exception=AuthError: InvalidPasswordHash | correlation_id=req-b1\n"
        "2026-12-29T09:10:03Z | ERROR | auth-service | 401 Unauthorized: Invalid credentials | exception=AuthError: InvalidPasswordHash | correlation_id=req-b2\n"
        "2026-12-29T09:10:06Z | ERROR | auth-service | 401 Unauthorized: Invalid credentials | exception=AuthError: InvalidPasswordHash | correlation_id=req-b3\n"
        "2026-12-29T09:10:09Z | CRITICAL | auth-service | Brute force threshold exceeded | correlation_id=req-b4\n"
    ).encode("utf-8")

    assert client.post("/api/logs/upload", files={"file": ("db.log", BytesIO(inc_a_log), "text/plain")}).status_code == 201
    assert client.post("/api/logs/upload", files={"file": ("auth.log", BytesIO(inc_b_log), "text/plain")}).status_code == 201

    incidents = client.get("/api/incidents").json()["items"]
    assert len(incidents) >= 2
    db_inc = next(i for i in incidents if "order-service" in i["affected_service"])
    auth_inc = next(i for i in incidents if "auth-service" in i["affected_service"])

    # Before analysis, GET returns 404
    assert client.get(f"/api/incidents/{db_inc['id']}/analysis").status_code == 404

    # Run investigation (deterministic fallback without key)
    res1 = client.post(f"/api/incidents/{db_inc['id']}/analyze")
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["analysis_source"] == "deterministic_fallback"
    assert body1["verified_evidence_count"] >= 1
    assert body1["rejected_evidence_ids"] == []
    assert len(body1["report"]["probable_root_causes"]) >= 1

    # Persisted repeat call returns same analysis ID unless force=true
    res_cached = client.post(f"/api/incidents/{db_inc['id']}/analyze")
    assert res_cached.json()["id"] == body1["id"]

    res_get = client.get(f"/api/incidents/{db_inc['id']}/analysis")
    assert res_get.status_code == 200
    assert res_get.json()["id"] == body1["id"]

    # Anomalies and correlations endpoints work
    assert len(client.get(f"/api/incidents/{db_inc['id']}/anomalies").json()) >= 1
    assert isinstance(client.get(f"/api/incidents/{db_inc['id']}/correlations").json(), list)

    # Chat history is strictly isolated per incident
    chat_a = client.post(f"/api/incidents/{db_inc['id']}/chat", json={"question": "What caused this incident?"})
    assert chat_a.status_code == 200
    assert len(chat_a.json()["history"]) == 2
    assert "order-service" in chat_a.json()["assistant_message"]["content"].lower()

    chat_b_hist = client.get(f"/api/incidents/{auth_inc['id']}/chat")
    assert chat_b_hist.status_code == 200
    assert chat_b_hist.json() == []
