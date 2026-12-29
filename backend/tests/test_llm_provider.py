from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.core.config import Settings
from app.llm.groq_provider import GroqProvider, validate_and_filter_evidence_ids
from app.schemas.investigation import KnowledgeSourceRef, ProbableRootCause, StructuredRCAReport, SupportingEvidenceRef


def test_groq_status_missing_key_uses_fallback():
    provider = GroqProvider(Settings(groq_api_key="", llm_provider="groq"))
    status = provider.get_status(verify=True)
    assert status.api_key_status == "not_configured"
    assert status.available is False
    assert status.mode == "deterministic_fallback"


def test_groq_status_verified_and_model_not_found(monkeypatch):
    provider = GroqProvider(Settings(groq_api_key="gsk_fake_test_key", groq_model="llama-3.3-70b-versatile"))
    fake_client = MagicMock()
    fake_client.models.list.return_value = SimpleNamespace(
        data=[SimpleNamespace(id="llama-3.3-70b-versatile"), SimpleNamespace(id="mixtral-8x7b-32768")]
    )
    monkeypatch.setattr(provider, "_create_client", lambda: fake_client)

    ok_status = provider.get_status(verify=True)
    assert ok_status.verified is True
    assert ok_status.available is True
    assert ok_status.model_found is True
    assert ok_status.mode == "groq"
    assert "gsk_fake_test_key" not in ok_status.model_dump_json()

    fake_client.models.list.return_value = SimpleNamespace(data=[SimpleNamespace(id="other-model")])
    miss_status = provider.get_status(verify=True)
    assert miss_status.available is False
    assert miss_status.model_found is False
    assert miss_status.error_type == "model_not_found"
    assert miss_status.mode == "deterministic_fallback"


def test_groq_valid_response_strips_unknown_evidence_ids(monkeypatch):
    provider = GroqProvider(Settings(groq_api_key="gsk_fake_test_key", groq_model="llama-3.3-70b-versatile"))
    fake_payload = {
        "incident_title": "Database Connection Failure",
        "severity": "CRITICAL",
        "summary": "Connection pool exhaustion disrupted order-service writes.",
        "probable_root_causes": [
            {
                "cause": "HikariPool exhausted",
                "confidence": 0.88,
                "reasoning": "Repeated acquisition timeouts precede HTTP 500s.",
                "evidence_ids": ["EV-REAL00000001", "EV-FAKE99999999"],
            }
        ],
        "supporting_evidence": [
            {"evidence_id": "EV-REAL00000001", "explanation": "Pool exhausted error."},
            {"evidence_id": "EV-HALLUCINATED", "explanation": "Invented record."},
        ],
        "related_events": ["order-service -> api-gateway propagation"],
        "recommended_actions": ["Inspect pg_stat_activity for idle-in-transaction sessions."],
        "preventive_measures": ["Configure idle_in_transaction_session_timeout."],
        "knowledge_sources": [{"document_id": 999, "title": "Fake Doc", "score": 0.99, "excerpt": "ignored"}],
        "limitations": [],
    }
    fake_client = MagicMock()
    fake_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(fake_payload)))]
    )
    monkeypatch.setattr(provider, "_create_client", lambda: fake_client)

    real_kb = [KnowledgeSourceRef(document_id=1, title="PostgreSQL Runbook", category="runbook", chunk_index=0, score=0.45, excerpt="Real excerpt")]
    report, source, model, reason, rejected = provider.investigate_incident(
        title="Database Connection Failure",
        affected_service="order-service",
        severity="critical",
        summary="Pool exhausted",
        root_cause_hint="Pool saturation",
        evidence_records=[{"evidence_id": "EV-REAL00000001", "level": "ERROR", "service": "order-service", "message": "Pool exhausted"}],
        anomalies=[],
        correlations=[],
        knowledge_sources=real_kb,
    )
    assert source == "groq"
    assert model == "llama-3.3-70b-versatile"
    assert reason is None
    assert "EV-FAKE99999999" in rejected
    assert "EV-HALLUCINATED" in rejected
    assert report.probable_root_causes[0].evidence_ids == ["EV-REAL00000001"]
    assert [s.evidence_id for s in report.supporting_evidence] == ["EV-REAL00000001"]
    # Real RAG doc must override any fabricated doc returned by model
    assert report.knowledge_sources[0].title == "PostgreSQL Runbook"


def test_groq_handles_rate_limit_timeout_and_malformed_json(monkeypatch):
    class RateLimitError(Exception):
        pass

    provider = GroqProvider(Settings(groq_api_key="gsk_fake_test_key", groq_model="llama-3.3-70b-versatile"))
    ev = [{"evidence_id": "EV-111111111111", "level": "ERROR", "service": "order-service", "message": "HikariPool timeout"}]

    # Rate limit
    c1 = MagicMock()
    c1.chat.completions.create.side_effect = RateLimitError("429 rate limit exceeded")
    monkeypatch.setattr(provider, "_create_client", lambda: c1)
    _, src1, _, reason1, _ = provider.investigate_incident("DB", "order-service", "high", "s", "h", ev, [], [], [])
    assert src1 == "deterministic_fallback"
    assert "rate limit" in (reason1 or "").lower()

    # Timeout
    c2 = MagicMock()
    c2.chat.completions.create.side_effect = TimeoutError("timed out")
    monkeypatch.setattr(provider, "_create_client", lambda: c2)
    _, src2, _, reason2, _ = provider.investigate_incident("DB", "order-service", "high", "s", "h", ev, [], [], [])
    assert src2 == "deterministic_fallback"
    assert "timed out" in (reason2 or "").lower()

    # Malformed JSON
    c3 = MagicMock()
    c3.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="{not valid json"))]
    )
    monkeypatch.setattr(provider, "_create_client", lambda: c3)
    _, src3, _, reason3, _ = provider.investigate_incident("DB", "order-service", "high", "s", "h", ev, [], [], [])
    assert src3 == "deterministic_fallback"
    assert "malformed" in (reason3 or "").lower()


def test_validate_and_filter_evidence_ids_helper():
    report = StructuredRCAReport(
        incident_title="Test",
        severity="HIGH",
        summary="Summary",
        probable_root_causes=[ProbableRootCause(cause="Database pool exhaustion", confidence=0.7, reasoning="Repeated timeouts", evidence_ids=["EV-OK", "EV-NO"])],
        supporting_evidence=[SupportingEvidenceRef(evidence_id="EV-OK", explanation="Good"), SupportingEvidenceRef(evidence_id="EV-NO", explanation="Bad")],
    )
    cleaned, rejected = validate_and_filter_evidence_ids(report, {"EV-OK"}, [])
    assert rejected == ["EV-NO"]
    assert cleaned.probable_root_causes[0].evidence_ids == ["EV-OK"]
    assert len(cleaned.supporting_evidence) == 1
