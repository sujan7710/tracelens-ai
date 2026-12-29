from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.log_parser.parser import ParsedLogRecord

# Thresholds configurable for unit testing and tuning
BURST_WINDOW_SECONDS = 60
MIN_BURST_ERRORS = 3
BURST_BASELINE_MULTIPLIER = 2.5
MIN_REPEATED_EXCEPTION = 3
MIN_DEGRADATION_FAILURES = 3
DEGRADATION_ERROR_RATIO = 0.25


@dataclass
class AnomalyFinding:
    """Structured pattern-level anomaly detected from a set of log records."""

    anomaly_id: str
    anomaly_type: str  # error_burst | repeated_exception | service_degradation | critical_outage
    severity: str  # LOW | MEDIUM | HIGH | CRITICAL
    affected_service: str
    time_window_start: Optional[datetime]
    time_window_end: Optional[datetime]
    explanation: str
    evidence_ids: List[str]
    detection_method: str
    metrics: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "anomaly_id": self.anomaly_id,
            "anomaly_type": self.anomaly_type,
            "severity": self.severity,
            "affected_service": self.affected_service,
            "time_window_start": self.time_window_start.isoformat() if self.time_window_start else None,
            "time_window_end": self.time_window_end.isoformat() if self.time_window_end else None,
            "explanation": self.explanation,
            "evidence_ids": self.evidence_ids,
            "detection_method": self.detection_method,
            "metrics": self.metrics,
        }


def _make_anomaly_id(anomaly_type: str, service: str, key: str, evidence_ids: Sequence[str]) -> str:
    seed = f"{anomaly_type}:{service}:{key}:{','.join(sorted(evidence_ids)[:10])}"
    digest = hashlib.sha256(seed.encode("utf-8", errors="ignore")).hexdigest()[:10].upper()
    return f"ANM-{digest}"


def _extract_exception_signature(rec: ParsedLogRecord) -> str:
    """Extract a canonical, reproducible exception signature for grouping."""
    exc = (rec.exception_details or "").strip()
    if exc:
        first_line = exc.splitlines()[0].strip()
        # Normalize variable tokens (numbers, hex, emails, IPs, quotes)
        sig = re.sub(r"\b\d+\b", "<N>", first_line)
        sig = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", "<USER>", sig)
        sig = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "<IP>", sig)
        return sig[:110]

    msg = rec.message.strip()
    # Group known structured failure categories
    norm = re.sub(r"\b\d+\b", "<N>", msg)
    norm = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", "<USER>", norm)
    norm = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "<IP>", norm)
    return norm[:100]


def _classify_exception_domain(signature: str) -> str:
    lower = signature.lower()
    if any(k in lower for k in ("hikaripool", "sqlexception", "psqlexception", "too many connections", "database", "operationalerror")):
        return "database_failure"
    if any(k in lower for k in ("autherror", "invalidsignature", "unauthorized", "401", "bruteforce", "ratelimit", "429")):
        return "authentication_failure"
    if any(k in lower for k in ("timeouterror", "gatewaytimeout", "504", "circuitbreaker", "503", "dependencytimeout")):
        return "api_dependency_failure"
    if any(k in lower for k in ("oom", "outofmemory", "heap")):
        return "memory_pressure"
    return "application_exception"


def _severity_from_count(count: int, has_critical: bool = False, ratio: float = 0.0) -> str:
    if has_critical or count >= 8 or ratio >= 0.65:
        return "CRITICAL"
    if count >= 5 or ratio >= 0.45:
        return "HIGH"
    if count >= 3 or ratio >= 0.25:
        return "MEDIUM"
    return "LOW"


def detect_anomaly_findings(
    records: Sequence[ParsedLogRecord],
    burst_window_seconds: int = BURST_WINDOW_SECONDS,
    min_burst_errors: int = MIN_BURST_ERRORS,
    min_repeated_exception: int = MIN_REPEATED_EXCEPTION,
) -> List[AnomalyFinding]:
    """
    Detect pattern-level anomalies rather than flagging every ERROR log individually.

    Detection families:
    1. Error Burst Detection: sliding/fixed time-window spike vs service baseline rate.
    2. Repeated Exception Detection: recurring canonical exception signatures (>= 3x).
    3. Service Degradation & Dependency Failure: elevated failure concentration,
       repeated timeouts, circuit breaker openings, or high error-to-total ratio.
    4. Critical Outage Event: CRITICAL health/readiness/SLA breach events.

    Single isolated ERROR logs (e.g., optional coupon parse failure or SMS opt-out)
    are intentionally NOT flagged as anomalies.
    """
    if not records:
        return []

    findings: List[AnomalyFinding] = []
    by_service: Dict[str, List[ParsedLogRecord]] = defaultdict(list)
    for rec in records:
        by_service[rec.service].append(rec)

    # 1. Error Burst Detection per service (comparing time windows against service baseline)
    for service, svc_records in by_service.items():
        timed = sorted([r for r in svc_records if r.timestamp is not None], key=lambda r: r.timestamp)  # type: ignore[arg-type,return-value]
        err_recs = [r for r in timed if r.level in ("ERROR", "CRITICAL")]
        if len(err_recs) < min_burst_errors:
            continue

        # Compute total time span and baseline errors per window
        t_min = timed[0].timestamp
        t_max = timed[-1].timestamp
        if not t_min or not t_max:
            continue
        span_sec = max((t_max - t_min).total_seconds(), float(burst_window_seconds))
        num_windows = max(span_sec / float(burst_window_seconds), 1.0)
        baseline_rate = len(err_recs) / num_windows

        # Group error records into non-overlapping burst buckets via greedy window scan
        i = 0
        while i < len(err_recs):
            win_start = err_recs[i].timestamp
            assert win_start is not None
            win_end = win_start + timedelta(seconds=burst_window_seconds)
            cluster: List[ParsedLogRecord] = []
            j = i
            while j < len(err_recs) and err_recs[j].timestamp is not None and err_recs[j].timestamp <= win_end:  # type: ignore[operator]
                cluster.append(err_recs[j])
                j += 1

            is_spike = len(cluster) >= min_burst_errors and (
                num_windows <= 1.5 or len(cluster) >= max(min_burst_errors, baseline_rate * BURST_BASELINE_MULTIPLIER * 0.6)
            )
            if is_spike:
                ev_ids = [r.evidence_id for r in cluster]
                has_crit = any(r.level == "CRITICAL" for r in cluster)
                actual_end = cluster[-1].timestamp or win_end
                ratio = round(len(cluster) / max(baseline_rate, 0.1), 2)
                severity = _severity_from_count(len(cluster), has_critical=has_crit)
                findings.append(
                    AnomalyFinding(
                        anomaly_id=_make_anomaly_id("error_burst", service, win_start.isoformat(), ev_ids),
                        anomaly_type="error_burst",
                        severity=severity,
                        affected_service=service,
                        time_window_start=win_start,
                        time_window_end=actual_end,
                        explanation=(
                            f"Error burst on {service}: {len(cluster)} ERROR/CRITICAL events within "
                            f"{burst_window_seconds}s ({ratio}x baseline window average of {baseline_rate:.2f})."
                        ),
                        evidence_ids=ev_ids[:20],
                        detection_method="sliding_window_error_burst",
                        metrics={
                            "window_seconds": burst_window_seconds,
                            "burst_error_count": len(cluster),
                            "baseline_errors_per_window": round(baseline_rate, 2),
                            "spike_multiplier": ratio,
                        },
                    )
                )
                i = j
            else:
                i += 1

    # 2. Repeated Exception Signature Detection
    sig_groups: Dict[Tuple[str, str], List[ParsedLogRecord]] = defaultdict(list)
    for rec in records:
        if rec.level in ("ERROR", "CRITICAL"):
            sig = _extract_exception_signature(rec)
            sig_groups[(rec.service, sig)].append(rec)

    for (service, sig), grp in sig_groups.items():
        if len(grp) < min_repeated_exception:
            continue
        domain = _classify_exception_domain(sig)
        timestamps = [r.timestamp for r in grp if r.timestamp is not None]
        ev_ids = [r.evidence_id for r in grp]
        has_crit = any(r.level == "CRITICAL" for r in grp)
        severity = _severity_from_count(len(grp), has_critical=has_crit)
        findings.append(
            AnomalyFinding(
                anomaly_id=_make_anomaly_id("repeated_exception", service, sig, ev_ids),
                anomaly_type="repeated_exception",
                severity=severity,
                affected_service=service,
                time_window_start=min(timestamps) if timestamps else None,
                time_window_end=max(timestamps) if timestamps else None,
                explanation=(
                    f"Recurring {domain.replace('_', ' ')} signature on {service} "
                    f"occurred {len(grp)} times: {sig}"
                ),
                evidence_ids=ev_ids[:20],
                detection_method="canonical_exception_signature_grouping",
                metrics={
                    "occurrence_count": len(grp),
                    "failure_domain": domain,
                    "signature": sig,
                },
            )
        )

    # 3. Service Degradation / Dependency Timeout & High Error Ratio
    for service, svc_records in by_service.items():
        total = len(svc_records)
        err_recs = [r for r in svc_records if r.level in ("ERROR", "CRITICAL")]
        warn_recs = [r for r in svc_records if r.level == "WARNING"]
        if len(err_recs) < MIN_DEGRADATION_FAILURES:
            continue

        ratio = len(err_recs) / max(total, 1)
        timeout_or_dep = [
            r
            for r in (err_recs + warn_recs)
            if re.search(
                r"(timeout|timed out|504|503|circuit breaker|pool exhausted|too many connections|latency elevated|degraded|rate limit|429)",
                f"{r.message} {r.exception_details or ''}",
                re.I,
            )
        ]

        if ratio >= DEGRADATION_ERROR_RATIO or len(timeout_or_dep) >= 3:
            supporting = sorted(
                {r.evidence_id: r for r in (timeout_or_dep or err_recs)}.values(),
                key=lambda r: (r.timestamp is None, r.timestamp),
            )
            timestamps = [r.timestamp for r in supporting if r.timestamp is not None]
            has_crit = any(r.level == "CRITICAL" for r in err_recs)
            severity = _severity_from_count(len(err_recs), has_critical=has_crit, ratio=ratio)
            ev_ids = [r.evidence_id for r in supporting]

            # Summarize detected degradation signals truthfully
            signal_tags = Counter()
            for r in supporting:
                txt = f"{r.message} {r.exception_details or ''}".lower()
                if "timeout" in txt or "timed out" in txt or "504" in txt:
                    signal_tags["timeouts"] += 1
                if "circuit breaker" in txt or "503" in txt:
                    signal_tags["circuit_breaker"] += 1
                if "pool" in txt or "too many connections" in txt:
                    signal_tags["db_pool_saturation"] += 1
                if "latency" in txt or "slow query" in txt:
                    signal_tags["latency_elevation"] += 1
                if "429" in txt or "rate limit" in txt:
                    signal_tags["rate_limiting"] += 1
                if "401" in txt or "invalid credentials" in txt or "invalidsignature" in txt:
                    signal_tags["auth_rejections"] += 1

            signals_str = ", ".join(f"{k}={v}" for k, v in signal_tags.most_common(4)) or "elevated_failure_rate"
            findings.append(
                AnomalyFinding(
                    anomaly_id=_make_anomaly_id("service_degradation", service, signals_str, ev_ids),
                    anomaly_type="service_degradation",
                    severity=severity,
                    affected_service=service,
                    time_window_start=min(timestamps) if timestamps else None,
                    time_window_end=max(timestamps) if timestamps else None,
                    explanation=(
                        f"Service degradation on {service}: {len(err_recs)}/{total} records ({ratio * 100:.0f}%) "
                        f"failed with signals [{signals_str}]."
                    ),
                    evidence_ids=ev_ids[:20],
                    detection_method="service_failure_ratio_and_dependency_signals",
                    metrics={
                        "total_service_logs": total,
                        "error_count": len(err_recs),
                        "warning_count": len(warn_recs),
                        "error_ratio": round(ratio, 3),
                        "signals": dict(signal_tags),
                    },
                )
            )

    # 4. Critical Outage / SLA / Readiness Probe Signatures
    for rec in records:
        if rec.level != "CRITICAL":
            continue
        findings.append(
            AnomalyFinding(
                anomaly_id=_make_anomaly_id("critical_outage", rec.service, rec.evidence_id, [rec.evidence_id]),
                anomaly_type="critical_outage",
                severity="CRITICAL",
                affected_service=rec.service,
                time_window_start=rec.timestamp,
                time_window_end=rec.timestamp,
                explanation=f"CRITICAL event on {rec.service}: {rec.message[:180]}",
                evidence_ids=[rec.evidence_id],
                detection_method="critical_severity_threshold",
                metrics={"level": rec.level, "correlation_id": rec.correlation_id},
            )
        )

    # Order deterministically by severity then earliest timestamp
    sev_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    findings.sort(
        key=lambda f: (
            sev_rank.get(f.severity, 9),
            f.time_window_start is None,
            f.time_window_start.isoformat() if f.time_window_start else "",
        )
    )
    return findings


def detect_anomalies(records: List[ParsedLogRecord]) -> Dict[str, str]:
    """
    Compatibility wrapper returning evidence_id -> concise primary anomaly reason.
    Only records directly supporting a pattern-level AnomalyFinding are flagged,
    preventing isolated single ERROR logs from generating false positives.
    """
    findings = detect_anomaly_findings(records)
    reason_map: Dict[str, str] = {}
    sev_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    assigned_sev: Dict[str, int] = {}

    for finding in findings:
        f_rank = sev_rank.get(finding.severity, 9)
        short_reason = f"[{finding.severity} {finding.anomaly_type}] {finding.explanation}"[:250]
        for ev_id in finding.evidence_ids:
            if ev_id not in assigned_sev or f_rank < assigned_sev[ev_id]:
                assigned_sev[ev_id] = f_rank
                reason_map[ev_id] = short_reason

    return reason_map
