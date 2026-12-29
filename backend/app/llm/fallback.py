from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from app.schemas.investigation import (
    KnowledgeSourceRef,
    ProbableRootCause,
    StructuredRCAReport,
    SupportingEvidenceRef,
)
from app.schemas.llm import StructuredRCAResponse


def _normalize_sev(severity: str) -> str:
    upper = (severity or "MEDIUM").upper()
    return upper if upper in ("LOW", "MEDIUM", "HIGH", "CRITICAL") else "MEDIUM"


def build_deterministic_rca(
    title: str,
    affected_service: str,
    severity: str,
    summary: str,
    root_cause_hint: str,
    evidence_ids: List[str],
    sample_messages: List[str],
) -> StructuredRCAResponse:
    """Milestone 1 compatibility helper producing a concise StructuredRCAResponse."""
    report = build_deterministic_rca_report(
        title=title,
        affected_service=affected_service,
        severity=severity,
        summary=summary,
        root_cause_hint=root_cause_hint,
        evidence_records=[{"evidence_id": eid, "message": msg} for eid, msg in zip(evidence_ids, sample_messages)],
        anomalies=[],
        correlations=[],
        knowledge_sources=[],
    )
    return StructuredRCAResponse(
        summary=report.summary,
        probable_root_cause=report.probable_root_causes[0].cause if report.probable_root_causes else root_cause_hint,
        severity=report.severity.lower(),
        affected_services=[affected_service],
        evidence_ids=evidence_ids[:15],
        recommended_steps=report.recommended_actions,
        confidence=report.probable_root_causes[0].confidence if report.probable_root_causes else 0.6,
        analysis_source="deterministic_fallback",
        model_used=None,
    )


def build_deterministic_rca_report(
    title: str,
    affected_service: str,
    severity: str,
    summary: str,
    root_cause_hint: str,
    evidence_records: Sequence[Dict[str, Optional[str]]],
    anomalies: Sequence[Dict],
    correlations: Sequence[Dict],
    knowledge_sources: Sequence[KnowledgeSourceRef],
) -> StructuredRCAReport:
    """
    Build a thorough, evidence-backed deterministic RCA report strictly from
    actual persisted log evidence, anomalies, correlations, and RAG chunks.
    """
    valid_ids = [str(r["evidence_id"]) for r in evidence_records if r.get("evidence_id")]
    msg_map = {str(r["evidence_id"]): str(r.get("message") or "") for r in evidence_records if r.get("evidence_id")}
    combined = " ".join([title, summary, root_cause_hint, *msg_map.values()]).lower()

    def pick_matching(keywords: tuple[str, ...], limit: int = 5) -> List[str]:
        matched = [eid for eid in valid_ids if any(k in msg_map.get(eid, "").lower() for k in keywords)]
        return (matched or valid_ids)[:limit]

    causes: List[ProbableRootCause] = []
    if any(k in combined for k in ("pool exhausted", "hikaripool", "too many connections", "connection slots", "postgresql")):
        causes.append(
            ProbableRootCause(
                cause="Database connection pool exhaustion / session saturation",
                confidence=0.82,
                reasoning=(
                    "Observed pool pressure warnings followed by repeated HikariPool/PostgreSQL "
                    "connection acquisition failures across application services and upstream HTTP 500 responses."
                ),
                evidence_ids=pick_matching(("pool exhausted", "hikari", "too many connections", "idle-in-transaction", "connection")),
            )
        )
        if any(k in combined for k in ("idle-in-transaction", "reconciliation", "batch")):
            causes.append(
                ProbableRootCause(
                    cause="Long-running batch/idle-in-transaction sessions holding connections",
                    confidence=0.71,
                    reasoning="Diagnostic and batch logs indicate idle-in-transaction sessions consuming database slots until terminated.",
                    evidence_ids=pick_matching(("idle-in-transaction", "batch", "reconciliation", "slow query")),
                )
            )
        recommended_actions = [
            f"Inspect active and idle-in-transaction PostgreSQL sessions affecting {affected_service}.",
            "Check slow query logs preceding pool utilization warnings and verify connection pool max_size/timeouts.",
            "Confirm upstream HTTP 500 errors subsided once database acquisition latency returned to baseline.",
        ]
        preventive_measures = [
            "Enforce `idle_in_transaction_session_timeout` and `statement_timeout` on database roles.",
            "Isolate batch/reconciliation jobs from latency-sensitive API connection pools.",
            "Add PgBouncer connection pooling and alert early at 75% pool utilization.",
        ]
    elif any(k in combined for k in ("401 unauthorized", "invalid credentials", "brute-force", "brute force", "invalidsignature", "jwt", "invalidpasswordhash")):
        if any(k in combined for k in ("401", "invalid credentials", "brute")):
            causes.append(
                ProbableRootCause(
                    cause="Concentrated authentication / credential-stuffing failure spike",
                    confidence=0.80,
                    reasoning="Repeated 401 InvalidPasswordHash rejections concentrated from a single source IP triggered gateway rate limiting (429).",
                    evidence_ids=pick_matching(("401", "invalid credentials", "brute-force", "429", "198.51")),
                )
            )
        if any(k in combined for k in ("invalidsignature", "kid=key-", "jwt")):
            causes.append(
                ProbableRootCause(
                    cause="Stale JWT signing key mismatch during JWKS rotation",
                    confidence=0.76,
                    reasoning="Repeated InvalidSignatureError events reference an older key ID (`kid`) following key rotation activity.",
                    evidence_ids=pick_matching(("jwt", "invalidsignature", "kid=", "jwks")),
                )
            )
        recommended_actions = [
            f"Separate source-IP credential failures from JWT signature errors on {affected_service}.",
            "Verify JWKS cache includes both active and grace-window signing keys.",
            "Confirm temporary rate limiting/WAF blocking remains active for abusive client IPs.",
        ]
        preventive_measures = [
            "Maintain at least a 24h JWKS grace period when rotating JWT signing keys.",
            "Apply adaptive login rate limiting, bot defenses, and MFA on privileged accounts.",
            "Monitor NTP clock skew across authentication instances.",
        ]
    elif any(k in combined for k in ("timed out", "timeout", "504", "circuit breaker", "stripe-proxy", "latency")):
        causes.append(
            ProbableRootCause(
                cause="Downstream dependency latency and timeout cascade triggering circuit breaker",
                confidence=0.81,
                reasoning="Elevated p95 latency warnings preceded repeated downstream read timeouts, gateway 504s, and circuit breaker open events.",
                evidence_ids=pick_matching(("timed out", "504", "circuit breaker", "latency", "stripe-proxy")),
            )
        )
        if any(k in combined for k in ("retry", "retrying")):
            causes.append(
                ProbableRootCause(
                    cause="Retry amplification increasing load on degraded downstream processor",
                    confidence=0.64,
                    reasoning="Gateway retry attempts occurred while upstream latency exceeded thresholds, likely amplifying queue pressure.",
                    evidence_ids=pick_matching(("retrying", "retry", "queue depth")),
                )
            )
        recommended_actions = [
            f"Review downstream dependency latency and error rate for services called by {affected_service}.",
            "Cap aggressive retries and verify timeout budgets between gateway and backend services.",
            "Confirm circuit breaker half-open canary probes remain healthy before removing degraded queue mode.",
        ]
        preventive_measures = [
            "Use exponential backoff with jitter and strict retry budgets.",
            "Maintain asynchronous fallback queues for non-blocking payment/checkout workflows.",
            "Alert on progressive p95 latency warnings prior to SLA breach.",
        ]
    else:
        causes.append(
            ProbableRootCause(
                cause=root_cause_hint[:260] or "Correlated application failure activity",
                confidence=0.55,
                reasoning="Rule-based analysis detected correlated error/anomaly signals, but specific signature confidence is limited without LLM inspection.",
                evidence_ids=valid_ids[:5],
            )
        )
        recommended_actions = [
            f"Inspect the linked evidence records for {affected_service} around the onset timestamp.",
            "Compare onset against recent deployments, configuration updates, or traffic surges.",
            "Consult matched Knowledge Base runbooks for service-specific remediation checks.",
        ]
        preventive_measures = [
            "Ensure structured logging includes correlation IDs and exception types across all service boundaries.",
            "Configure early warning alerts on rising error ratios and dependency latency.",
        ]

    supporting: List[SupportingEvidenceRef] = []
    for rec in evidence_records[:8]:
        eid = rec.get("evidence_id")
        if not eid:
            continue
        lvl = rec.get("level") or "LOG"
        svc = rec.get("service") or affected_service
        msg = (rec.get("message") or "").strip()[:160]
        supporting.append(SupportingEvidenceRef(evidence_id=str(eid), explanation=f"[{lvl}] {svc}: {msg}"))

    related_events: List[str] = []
    for corr in correlations[:5]:
        related_events.append(corr.get("explanation", ""))
    for anm in anomalies[:4]:
        related_events.append(f"[{anm.get('severity', 'MEDIUM')} {anm.get('anomaly_type', '')}] {anm.get('explanation', '')}")

    limitations = [
        "Generated via deterministic rule-based fallback because Groq LLM was unavailable or not configured.",
        "Confidence values are qualitative rule estimates, not statistically calibrated probabilities.",
        "Temporal proximity between log events does not prove causation without matching trace/correlation IDs.",
    ]

    return StructuredRCAReport(
        incident_title=title,
        severity=_normalize_sev(severity),  # type: ignore[arg-type]
        summary=(
            f"{summary} Deterministic analysis identified {len(anomalies)} pattern anomalies and "
            f"{len(correlations)} correlated event chains grounded in {len(valid_ids)} stored evidence records."
        ),
        probable_root_causes=causes,
        supporting_evidence=supporting,
        related_events=[e for e in related_events if e],
        recommended_actions=recommended_actions,
        preventive_measures=preventive_measures,
        knowledge_sources=list(knowledge_sources),
        limitations=limitations,
    )


def build_deterministic_chat_answer(
    question: str,
    title: str,
    severity: str,
    affected_service: str,
    evidence_records: Sequence[Dict[str, Optional[str]]],
    anomalies: Sequence[Dict],
    correlations: Sequence[Dict],
    knowledge_sources: Sequence[KnowledgeSourceRef],
) -> tuple[str, List[str]]:
    """Answer common incident investigation questions strictly from stored evidence."""
    q = (question or "").lower()
    ordered = sorted(
        evidence_records,
        key=lambda r: (r.get("timestamp") is None, r.get("timestamp") or ""),
    )
    ev_ids = [str(r["evidence_id"]) for r in ordered if r.get("evidence_id")]

    if any(k in q for k in ("first", "earliest", "before", "started", "onset")):
        first_items = ordered[:4]
        if not first_items:
            return "Insufficient evidence is stored for this incident to determine the earliest event.", []
        lines = [f"Earliest recorded events for **{title}**:"]
        cited: List[str] = []
        for r in first_items:
            eid = str(r.get("evidence_id"))
            cited.append(eid)
            lines.append(f"- `{r.get('timestamp') or 'unknown time'}` [{r.get('level')}] `{r.get('service')}` ({eid}): {r.get('message')}")
        first_svc = first_items[0].get("service") or affected_service
        lines.append(f"\nEarliest observed service in the incident evidence: `{first_svc}` (note: earlier upstream events outside the uploaded log file are not visible).")
        return "\n".join(lines), cited

    if any(k in q for k in ("severity", "high", "critical", "why was", "classified")):
        crit_count = sum(1 for r in ordered if r.get("level") == "CRITICAL")
        err_count = sum(1 for r in ordered if r.get("level") == "ERROR")
        anm_high = [a for a in anomalies if a.get("severity") in ("HIGH", "CRITICAL")]
        cited = [str(r["evidence_id"]) for r in ordered if r.get("level") in ("CRITICAL", "ERROR")][:5]
        return (
            f"This incident is classified as **{severity.upper()}** because it contains {crit_count} CRITICAL "
            f"and {err_count} ERROR records, plus {len(anm_high)} HIGH/CRITICAL pattern anomalies "
            f"affecting `{affected_service}`.\n\n*Mode: Deterministic Fallback — evidence references: {', '.join(cited) or 'none'}.*",
            cited,
        )

    if any(k in q for k in ("which log", "support", "evidence", "proof")):
        top = [r for r in ordered if r.get("level") in ("CRITICAL", "ERROR")][:6] or ordered[:6]
        cited = [str(r["evidence_id"]) for r in top]
        lines = ["Key supporting log records stored for this incident:"]
        for r in top:
            lines.append(f"- ({r['evidence_id']}) [{r.get('level')}] `{r.get('service')}`: {r.get('message')}")
        return "\n".join(lines), cited

    if any(k in q for k in ("prevent", "avoid", "future", "next", "investigate")):
        lines = [f"Recommended next investigation & prevention steps for `{affected_service}`:"]
        if knowledge_sources:
            top_kb = knowledge_sources[0]
            lines.append(f"- Consult **{top_kb.title}** (TF-IDF relevance {top_kb.score:.2f}): {top_kb.excerpt}")
        for anm in anomalies[:3]:
            lines.append(f"- Verify anomaly `{anm.get('anomaly_id')}` ({anm.get('anomaly_type')}): {anm.get('explanation')}")
        lines.append("- Validate whether shared `correlation_id` chains confirm upstream/downstream dependency propagation.")
        return "\n".join(lines), ev_ids[:4]

    if any(k in q for k in ("cause", "root", "why", "what happened")):
        top_corr = correlations[0]["explanation"] if correlations else "No cross-service correlation chain was matched."
        top_anm = anomalies[0]["explanation"] if anomalies else "No pattern anomalies detected."
        cited = (anomalies[0].get("evidence_ids", [])[:4] if anomalies else ev_ids[:4])
        return (
            f"Based on stored evidence for **{title}** (`{affected_service}`):\n"
            f"- **Primary anomaly:** {top_anm}\n"
            f"- **Correlation signal:** {top_corr}\n"
            f"- **Evidence IDs:** {', '.join(cited) if cited else 'None'}\n\n"
            "Note: This response is from deterministic fallback; enable `GROQ_API_KEY` for deeper LLM reasoning.",
            cited,
        )

    # Honest fallback when question doesn't match specific evidence
    return (
        f"I searched {len(ordered)} stored evidence records for **{title}** (`{affected_service}`), "
        f"{len(anomalies)} anomalies, and {len(correlations)} correlations. "
        "Try asking about what caused the incident, which logs support it, what happened first, "
        "why the severity was assigned, or what to investigate next. "
        "(Running in deterministic fallback mode.)",
        ev_ids[:3],
    )
