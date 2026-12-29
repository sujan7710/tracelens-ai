from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from app.log_parser.parser import ParsedLogRecord

# Known service dependency topology (caller -> downstream dependencies)
SERVICE_DEPENDENCIES: Dict[str, Set[str]] = {
    "api-gateway": {"order-service", "billing-service", "payment-service", "auth-service", "inventory-service"},
    "order-service": {"inventory-service", "payment-service", "billing-service", "auth-service"},
    "billing-service": {"payment-service", "auth-service"},
    "payment-service": {"stripe-proxy"},
}

TEMPORAL_WINDOW_SECONDS = 30


@dataclass
class CorrelatedIncidentDraft:
    correlation_key: str
    title: str
    severity: str  # low | medium | high | critical
    affected_service: str
    summary: str
    root_cause_hint: str
    log_count: int
    error_count: int
    started_at: Optional[datetime]
    ended_at: Optional[datetime]
    evidence_ids: List[str]
    relevance_notes: Dict[str, str]


@dataclass
class CorrelationFinding:
    """Explainable relationship chain separating observed facts from inferred links."""

    correlation_id: str
    correlation_type: str  # shared_correlation_id | service_dependency_chain | temporal_proximity | repeated_failure_sequence
    affected_services: List[str]
    evidence_ids: List[str]
    timeline: List[Dict[str, Any]]
    explanation: str
    correlation_strength: float  # Qualitative heuristic 0.0..1.0 (NOT proven causation)
    observed_facts: List[str] = field(default_factory=list)
    inferred_relationships: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "correlation_id": self.correlation_id,
            "correlation_type": self.correlation_type,
            "affected_services": self.affected_services,
            "evidence_ids": self.evidence_ids,
            "timeline": self.timeline,
            "explanation": self.explanation,
            "correlation_strength": self.correlation_strength,
            "observed_facts": self.observed_facts,
            "inferred_relationships": self.inferred_relationships,
        }


def _make_corr_id(kind: str, key: str, ev_ids: Sequence[str]) -> str:
    digest = hashlib.sha256(f"{kind}:{key}:{','.join(sorted(ev_ids)[:8])}".encode("utf-8")).hexdigest()[:10].upper()
    return f"COR-{digest}"


def _build_timeline(entries: Sequence[ParsedLogRecord], max_items: int = 10) -> List[Dict[str, Any]]:
    ordered = sorted(entries, key=lambda r: (r.timestamp is None, r.timestamp, r.line_number))
    return [
        {
            "evidence_id": r.evidence_id,
            "timestamp": r.timestamp.isoformat() if r.timestamp else None,
            "service": r.service,
            "level": r.level,
            "message": r.message[:180],
            "correlation_id": r.correlation_id,
        }
        for r in ordered[:max_items]
    ]


def _are_dependent(svc_a: str, svc_b: str) -> Optional[str]:
    if svc_b in SERVICE_DEPENDENCIES.get(svc_a, set()):
        return f"{svc_a} -> {svc_b}"
    if svc_a in SERVICE_DEPENDENCIES.get(svc_b, set()):
        return f"{svc_b} -> {svc_a}"
    return None


def correlate_event_chains(records: Sequence[ParsedLogRecord]) -> List[CorrelationFinding]:
    """
    Build explainable, evidence-backed correlation chains across records using:
    1. Shared request / correlation IDs (strongest observed link).
    2. Service dependency propagation sequences (caller <-> dependency within temporal proximity).
    3. Repeated exception / failure progression sequences.
    4. Tight temporal proximity clusters (explicitly labeled as inferred, not causation).
    """
    relevant = [r for r in records if r.level in ("WARNING", "ERROR", "CRITICAL")]
    if not relevant:
        return []

    findings: List[CorrelationFinding] = []
    seen_sets: Set[Tuple[str, ...]] = set()

    # 1. Shared request / correlation ID chains
    by_cid: Dict[str, List[ParsedLogRecord]] = defaultdict(list)
    for rec in relevant:
        if rec.correlation_id:
            by_cid[rec.correlation_id].append(rec)

    for cid, grp in by_cid.items():
        if len(grp) < 2:
            continue
        services = sorted({r.service for r in grp})
        if len(services) < 2 and len([r for r in grp if r.level in ("ERROR", "CRITICAL")]) < 2:
            continue
        ordered = sorted(grp, key=lambda r: (r.timestamp is None, r.timestamp, r.line_number))
        ev_ids = [r.evidence_id for r in ordered]
        key_tuple = tuple(sorted(ev_ids))
        if key_tuple in seen_sets:
            continue
        seen_sets.add(key_tuple)

        dep_edges = []
        for i in range(len(services)):
            for j in range(i + 1, len(services)):
                edge = _are_dependent(services[i], services[j])
                if edge:
                    dep_edges.append(edge)

        first = ordered[0]
        last = ordered[-1]
        observed = [
            f"All {len(grp)} events share exact correlation_id='{cid}'.",
            f"Observed across services: {', '.join(services)}.",
            f"First recorded event: {first.service} [{first.level}] ({first.evidence_id}).",
        ]
        inferred = []
        if dep_edges:
            inferred.append(
                f"Known dependency path ({', '.join(dep_edges)}) suggests error propagation from {first.service} to {last.service}."
            )
        elif len(services) >= 2:
            inferred.append(
                f"Shared request context indicates {first.service} and {last.service} likely participated in the same failing transaction."
            )

        strength = 0.92 if dep_edges else 0.85
        findings.append(
            CorrelationFinding(
                correlation_id=_make_corr_id("shared_correlation_id", cid, ev_ids),
                correlation_type="shared_correlation_id",
                affected_services=services,
                evidence_ids=ev_ids,
                timeline=_build_timeline(ordered),
                explanation=(
                    f"Shared correlation ID '{cid}' links {len(grp)} events across {', '.join(services)} "
                    f"from {first.service} to {last.service}."
                ),
                correlation_strength=strength,
                observed_facts=observed,
                inferred_relationships=inferred,
            )
        )

    # 2. Failure sequence progression (WARNING -> ERROR -> CRITICAL within same scenario window)
    ordered_all = sorted(
        [r for r in relevant if r.timestamp is not None],
        key=lambda r: (r.timestamp, r.line_number),  # type: ignore[arg-type,return-value]
    )
    warns = [r for r in ordered_all if r.level == "WARNING"]
    errs = [r for r in ordered_all if r.level == "ERROR"]
    crits = [r for r in ordered_all if r.level == "CRITICAL"]

    if warns and errs and crits:
        first_warn = warns[0]
        first_err = next((e for e in errs if e.timestamp and first_warn.timestamp and e.timestamp >= first_warn.timestamp), None)
        first_crit = next((c for c in crits if first_err and c.timestamp and first_err.timestamp and c.timestamp >= first_err.timestamp), None)
        if first_warn and first_err and first_crit:
            chain = [first_warn, first_err, first_crit]
            services = sorted({r.service for r in chain})
            ev_ids = [r.evidence_id for r in chain]
            delta_sec = (first_crit.timestamp - first_warn.timestamp).total_seconds()  # type: ignore[operator]
            if delta_sec <= 300:
                findings.append(
                    CorrelationFinding(
                        correlation_id=_make_corr_id("repeated_failure_sequence", "escalation", ev_ids),
                        correlation_type="repeated_failure_sequence",
                        affected_services=services,
                        evidence_ids=ev_ids,
                        timeline=_build_timeline(chain),
                        explanation=(
                            f"Escalation sequence observed over {int(delta_sec)}s: WARNING on {first_warn.service} "
                            f"-> ERROR on {first_err.service} -> CRITICAL on {first_crit.service}."
                        ),
                        correlation_strength=0.78,
                        observed_facts=[
                            f"WARNING logged at {first_warn.timestamp.isoformat() if first_warn.timestamp else '?'} on {first_warn.service} ({first_warn.evidence_id}).",
                            f"ERROR logged at {first_err.timestamp.isoformat() if first_err.timestamp else '?'} on {first_err.service} ({first_err.evidence_id}).",
                            f"CRITICAL logged at {first_crit.timestamp.isoformat() if first_crit.timestamp else '?'} on {first_crit.service} ({first_crit.evidence_id}).",
                        ],
                        inferred_relationships=[
                            "Chronological escalation suggests early pressure preceded the critical failure; verify whether shared upstream resources link these stages."
                        ],
                    )
                )

    # 3. Cross-service dependency + temporal proximity (excluding pairs already covered by shared CID)
    err_only = [r for r in ordered_all if r.level in ("ERROR", "CRITICAL")]
    dep_clusters: Dict[str, List[ParsedLogRecord]] = defaultdict(list)
    for i, rec_a in enumerate(err_only):
        for rec_b in err_only[i + 1 :]:
            if rec_a.service == rec_b.service:
                continue
            if rec_a.correlation_id and rec_a.correlation_id == rec_b.correlation_id:
                continue
            if not rec_a.timestamp or not rec_b.timestamp:
                continue
            diff = (rec_b.timestamp - rec_a.timestamp).total_seconds()
            if diff > TEMPORAL_WINDOW_SECONDS:
                break
            edge = _are_dependent(rec_a.service, rec_b.service)
            if edge:
                dep_clusters[edge].extend([rec_a, rec_b])

    for edge, recs in dep_clusters.items():
        unique = list({r.evidence_id: r for r in recs}.values())
        if len(unique) < 3:
            continue
        unique.sort(key=lambda r: (r.timestamp is None, r.timestamp))
        ev_ids = [r.evidence_id for r in unique[:12]]
        services = sorted({r.service for r in unique})
        findings.append(
            CorrelationFinding(
                correlation_id=_make_corr_id("service_dependency_chain", edge, ev_ids),
                correlation_type="service_dependency_chain",
                affected_services=services,
                evidence_ids=ev_ids,
                timeline=_build_timeline(unique, max_items=8),
                explanation=(
                    f"Temporal dependency cluster ({edge}) grouped {len(unique)} errors occurring within "
                    f"{TEMPORAL_WINDOW_SECONDS}s windows."
                ),
                correlation_strength=0.68,
                observed_facts=[
                    f"{len(unique)} ERROR/CRITICAL events observed across {', '.join(services)} within {TEMPORAL_WINDOW_SECONDS}s windows.",
                ],
                inferred_relationships=[
                    f"Known service edge ({edge}) makes propagation plausible, but temporal proximity alone does not prove causation for events without matching correlation IDs."
                ],
            )
        )

    # 4. Repeated exception pattern across services (e.g., same DB pool failure across order-service & billing-service)
    pattern_keywords = [
        ("db_pool_exhaustion", re.compile(r"pool exhausted|hikaripool|too many connections|connection slots", re.I)),
        ("jwt_signature_failure", re.compile(r"invalidsignature|invalid token signature|kid=key-", re.I)),
        ("upstream_timeout_cascade", re.compile(r"timed out|504 gateway|circuit breaker open", re.I)),
    ]
    for label, regex in pattern_keywords:
        matched = [r for r in ordered_all if r.level in ("ERROR", "CRITICAL") and regex.search(f"{r.message} {r.exception_details or ''}")]
        services = sorted({r.service for r in matched})
        if len(matched) >= 3 and len(services) >= 2:
            ev_ids = [r.evidence_id for r in matched[:12]]
            findings.append(
                CorrelationFinding(
                    correlation_id=_make_corr_id("repeated_failure_sequence", label, ev_ids),
                    correlation_type="temporal_proximity",
                    affected_services=services,
                    evidence_ids=ev_ids,
                    timeline=_build_timeline(matched, max_items=8),
                    explanation=(
                        f"Shared failure pattern '{label.replace('_', ' ')}' impacted {len(services)} services "
                        f"({', '.join(services)}) across {len(matched)} events."
                    ),
                    correlation_strength=0.74,
                    observed_facts=[
                        f"Matching error pattern detected {len(matched)} times across {', '.join(services)}.",
                    ],
                    inferred_relationships=[
                        "Multiple services experiencing the same signature concurrently suggests a shared downstream dependency or common configuration issue."
                    ],
                )
            )

    findings.sort(key=lambda f: f.correlation_strength, reverse=True)
    return findings[:12]


def _infer_incident_title(service: str, entries: List[ParsedLogRecord]) -> tuple[str, str]:
    combined = " ".join(f"{e.message} {e.exception_details or ''}" for e in entries).lower()

    if any(k in combined for k in ("pool exhausted", "too many connections", "sqlexception", "hikaripool", "postgres")):
        return (
            f"Database Connection Failure in {service}",
            "Repeated database connection pool exhaustion and acquisition timeouts coincided with upstream HTTP 500 errors. Inspect active/idle-in-transaction PostgreSQL sessions, batch pool sharing, and max_connections limits.",
        )
    if any(k in combined for k in ("invalid credentials", "401 unauthorized", "jwt", "invalidsignature", "brute-force", "brute force", "invalidpasswordhash")):
        return (
            f"Authentication Failure Spike in {service}",
            "Concentrated 401 credential rejections and/or JWT signature failures triggered rate limiting. Separate external brute-force traffic from stale JWKS signing key errors during rotation.",
        )
    if any(k in combined for k in ("timed out", "timeout", "504 gateway", "circuit breaker", "stripe-proxy", "service degradation")):
        return (
            f"API Timeout & Service Degradation in {service}",
            "Progressive downstream latency warnings escalated into read timeouts, 504 gateway errors, and circuit breaker openings. Review dependency latency, retry amplification, and timeout budgets.",
        )
    if any(k in combined for k in ("out of memory", "oom", "heap space")):
        return (
            f"Memory Exhaustion Alert in {service}",
            "Memory limits were exceeded under load. Profile allocations, verify container limits, and inspect recent payload size spikes.",
        )

    return (
        f"Elevated Error Activity in {service}",
        "Correlated warning/error events detected on this service. Review the linked log evidence and matched runbooks to isolate the failing dependency.",
    )


def _compute_severity(entries: List[ParsedLogRecord], error_count: int) -> str:
    if any(e.level == "CRITICAL" for e in entries):
        return "critical"
    if error_count >= 4:
        return "high"
    if error_count >= 2:
        return "medium"
    return "low"


def correlate_into_incidents(
    records: List[ParsedLogRecord],
    anomalies: Dict[str, str],
    file_hash: str,
    group_by_file: bool = False,
) -> List[CorrelatedIncidentDraft]:
    """
    Group anomaly-backed events into reproducible incident drafts.
    Isolated non-anomalous single ERROR logs do NOT spawn noisy incidents.
    """
    actionable = [r for r in records if r.evidence_id in anomalies]
    if not actionable:
        # Fallback: only create an incident if there are >= 2 ERROR/CRITICAL records
        errs = [r for r in records if r.level in ("ERROR", "CRITICAL")]
        if len(errs) >= 2:
            actionable = errs
        else:
            return []

    buckets: Dict[str, List[ParsedLogRecord]] = defaultdict(list)

    if group_by_file:
        # Include the actionable events plus nearby warning context sharing CIDs or preceding errors
        actionable_cids = {r.correlation_id for r in actionable if r.correlation_id}
        contextual = [
            r
            for r in records
            if r.evidence_id in anomalies
            or r.level in ("CRITICAL",)
            or (r.correlation_id and r.correlation_id in actionable_cids)
        ]
        # Preserve original order and keep isolated benign errors OUT if not in anomalies
        buckets[f"file:{file_hash[:12]}"] = contextual or actionable
    else:
        for rec in actionable:
            buckets[rec.service].append(rec)

    drafts: List[CorrelatedIncidentDraft] = []
    for key, entries in buckets.items():
        error_entries = [e for e in entries if e.level in ("ERROR", "CRITICAL")]
        if not error_entries and len(entries) < 2:
            continue

        service_counts = Counter(e.service for e in (error_entries or entries))
        primary_service = service_counts.most_common(1)[0][0]
        timestamps = [e.timestamp for e in entries if e.timestamp is not None]
        started_at = min(timestamps) if timestamps else None
        ended_at = max(timestamps) if timestamps else None

        title, root_cause_hint = _infer_incident_title(primary_service, entries)
        severity = _compute_severity(entries, len(error_entries))

        services_list = sorted({e.service for e in entries})
        summary = (
            f"Detected {len(error_entries)} error/critical events and {len(entries) - len(error_entries)} "
            f"correlated warnings across {', '.join(services_list)}."
        )

        # Keep up to 60 evidence entries chronologically so investigation has full picture
        ordered_entries = sorted(entries, key=lambda r: (r.timestamp is None, r.timestamp, r.line_number))
        evidence_ids = [e.evidence_id for e in ordered_entries[:60]]
        notes: Dict[str, str] = {}
        for e in ordered_entries[:60]:
            if e.evidence_id in anomalies:
                notes[e.evidence_id] = anomalies[e.evidence_id]
            elif e.level == "CRITICAL":
                notes[e.evidence_id] = "Critical failure event"
            elif e.level == "ERROR":
                notes[e.evidence_id] = "Correlated error evidence"
            else:
                notes[e.evidence_id] = "Supporting context event"

        corr_key = f"inc-{file_hash[:10]}-{primary_service}-{key.replace(':', '-')}"[:150]
        drafts.append(
            CorrelatedIncidentDraft(
                correlation_key=corr_key,
                title=title,
                severity=severity,
                affected_service=primary_service,
                summary=summary,
                root_cause_hint=root_cause_hint,
                log_count=len(entries),
                error_count=len(error_entries),
                started_at=started_at,
                ended_at=ended_at,
                evidence_ids=evidence_ids,
                relevance_notes=notes,
            )
        )

    return drafts
