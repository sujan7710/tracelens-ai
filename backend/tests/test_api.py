from __future__ import annotations

from io import BytesIO


def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "healthy"
    assert body["llm_provider"] == "groq"
    assert "groq_api_key" not in body


def test_llm_status_fallback_without_key(client):
    resp = client.get("/api/llm/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["provider"] == "groq"
    assert body["api_key_status"] == "not_configured"
    assert body["mode"] == "deterministic_fallback"
    assert body["fallback_enabled"] is True


def test_upload_logs_analytics_incidents_and_knowledge_flow(client):
    log_content = (
        "2026-12-29T10:00:00Z | INFO | api-gateway | Health OK | correlation_id=req-a\n"
        "2026-12-29T10:00:05Z | WARN | payment-service | Upstream latency elevated | correlation_id=req-b\n"
        "2026-12-29T10:00:10Z | ERROR | payment-service | Upstream request timed out | correlation_id=req-c\n"
        "2026-12-29T10:00:15Z | CRITICAL | payment-service | Circuit breaker open for stripe-proxy | correlation_id=req-d\n"
        "unstructured raw trailing line\n"
    ).encode("utf-8")

    upload = client.post(
        "/api/logs/upload",
        files={"file": ("payments.log", BytesIO(log_content), "text/plain")},
    )
    assert upload.status_code == 201
    up_body = upload.json()
    assert up_body["file"]["parsed_count"] == 4
    assert up_body["file"]["malformed_count"] == 1
    assert up_body["incidents_created"] >= 1

    # Filter logs by severity
    logs_err = client.get("/api/logs", params={"level": "ERROR"})
    assert logs_err.status_code == 200
    assert logs_err.json()["total"] == 1
    assert logs_err.json()["items"][0]["service"] == "payment-service"

    # Overview analytics reflect uploaded records
    overview = client.get("/api/analytics/overview")
    assert overview.status_code == 200
    ov = overview.json()
    assert ov["logs_processed"] == 5
    assert ov["errors_count"] == 2  # ERROR + CRITICAL
    assert ov["warnings_count"] == 1
    assert ov["malformed_count"] == 1
    assert ov["incidents_count"] >= 1

    # Upload knowledge doc and verify incident detail retrieves it via TF-IDF
    kb = client.post(
        "/api/knowledge/upload",
        files={"file": ("timeout_guide.md", BytesIO(b"# Payment Timeout\nInvestigate stripe-proxy circuit breaker open."), "text/markdown")},
        data={"title": "Payment Timeout Runbook", "category": "runbook", "tags": "timeout,stripe"},
    )
    assert kb.status_code == 201
    doc_id = kb.json()["id"]

    kb_search = client.get("/api/knowledge", params={"q": "stripe circuit breaker timeout"})
    assert kb_search.status_code == 200
    assert kb_search.json()["items"][0]["id"] == doc_id

    incidents = client.get("/api/incidents").json()["items"]
    assert len(incidents) >= 1
    inc_id = incidents[0]["id"]

    detail = client.get(f"/api/incidents/{inc_id}")
    assert detail.status_code == 200
    d_body = detail.json()
    assert len(d_body["evidence"]) >= 1
    assert len(d_body["related_knowledge"]) >= 1

    # Status update works
    patched = client.patch(f"/api/incidents/{inc_id}", json={"status": "investigating"})
    assert patched.status_code == 200
    assert patched.json()["status"] == "investigating"


def test_upload_rejects_unsupported_extension(client):
    resp = client.post(
        "/api/logs/upload",
        files={"file": ("bad.pdf", BytesIO(b"%PDF-1.4"), "application/pdf")},
    )
    assert resp.status_code == 400
