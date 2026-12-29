from __future__ import annotations

from io import BytesIO

from fastapi.testclient import TestClient

from app.core import config as config_module
from app.core.rate_limit import rate_limiter
from app.main import create_app
from app.services.seed import seed_demo_data_if_empty


def test_security_headers_and_health_flags(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    body = resp.json()
    assert "ephemeral_storage" in body
    assert "demo_protect_destructive" in body
    assert "demo_admin_token" not in body


def test_cors_allows_configured_origin(monkeypatch):
    monkeypatch.setenv("AUTO_SEED_DEMO_DATA", "false")
    monkeypatch.setenv("CORS_ORIGINS", "https://tracelens-ai-sujan.vercel.app")
    config_module.get_settings.cache_clear()
    try:
        app = create_app()
        with TestClient(app) as tc:
            allowed = tc.options(
                "/api/health",
                headers={
                    "Origin": "https://tracelens-ai-sujan.vercel.app",
                    "Access-Control-Request-Method": "GET",
                },
            )
            assert allowed.headers.get("access-control-allow-origin") == "https://tracelens-ai-sujan.vercel.app"

            denied = tc.options(
                "/api/health",
                headers={
                    "Origin": "https://evil-site.example",
                    "Access-Control-Request-Method": "GET",
                },
            )
            assert denied.headers.get("access-control-allow-origin") is None
    finally:
        config_module.get_settings.cache_clear()


def test_destructive_endpoints_protected_in_public_demo_mode(client, monkeypatch):
    # First seed a log file & knowledge doc under normal mode
    log_bytes = b"2026-12-29T10:00:00Z | INFO | api-gateway | Health OK | correlation_id=req-1\n"
    up = client.post("/api/logs/upload", files={"file": ("ok.log", BytesIO(log_bytes), "text/plain")})
    assert up.status_code == 201
    file_id = up.json()["file"]["id"]

    # Turn on public demo protection WITHOUT admin token
    monkeypatch.setenv("DEMO_PROTECT_DESTRUCTIVE", "true")
    monkeypatch.setenv("DEMO_ADMIN_TOKEN", "")
    config_module.get_settings.cache_clear()
    try:
        assert client.delete(f"/api/logs/files/{file_id}").status_code == 403
        assert client.post("/api/logs/demo/reset").status_code == 403

        # With admin token configured, wrong token -> 403, valid token -> 200
        monkeypatch.setenv("DEMO_ADMIN_TOKEN", "secret-demo-token")
        config_module.get_settings.cache_clear()
        assert client.delete(f"/api/logs/files/{file_id}", headers={"X-Demo-Admin-Token": "wrong"}).status_code == 403
        ok = client.delete(f"/api/logs/files/{file_id}", headers={"X-Demo-Admin-Token": "secret-demo-token"})
        assert ok.status_code == 200
    finally:
        config_module.get_settings.cache_clear()


def test_rate_limiter_enforces_429_on_ai_endpoint(client, monkeypatch):
    rate_limiter.reset()
    monkeypatch.setenv("RATE_LIMIT_AI_PER_MINUTE", "2")
    config_module.get_settings.cache_clear()
    try:
        assert client.get("/api/llm/status?verify=true").status_code == 200
        assert client.get("/api/llm/status?verify=true").status_code == 200
        blocked = client.get("/api/llm/status?verify=true")
        assert blocked.status_code == 429
    finally:
        rate_limiter.reset()
        config_module.get_settings.cache_clear()


def test_demo_seeding_is_idempotent(db_session):
    first = seed_demo_data_if_empty(db_session)
    assert first["seeded_files"] == 3
    assert first["seeded_docs"] == 8

    second = seed_demo_data_if_empty(db_session)
    assert second["seeded_files"] == 0
    assert second["seeded_docs"] == 0
