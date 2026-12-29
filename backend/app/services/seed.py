from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT
from app.models.entities import Incident, IncidentAnalysis, IncidentChatMessage, KnowledgeDocument, LogFile
from app.services.ingestion import DuplicateFileError, ingest_log_bytes

logger = logging.getLogger(__name__)

DEMO_SCENARIOS = [
    ("db_connection_failure", "01_database_connection_failure.log"),
    ("auth_failure_spike", "02_auth_failure_spike.json"),
    ("api_timeout_degradation", "03_api_timeout_degradation.csv"),
]

SEED_KNOWLEDGE_DOCS = [
    {
        "title": "PostgreSQL Connection Pool Exhaustion Runbook",
        "category": "runbook",
        "filename": "postgres-pool-exhaustion.md",
        "tags": "database,postgresql,hikari,connection-pool,sqlexception,order-service,billing-service",
        "content_type": "markdown",
        "content": (
            "# PostgreSQL Connection Pool Exhaustion\n\n"
            "## Symptoms\n"
            "- `SQLException: HikariPool-1 - Connection is not available, request timed out`\n"
            "- `OperationalError: FATAL: remaining connection slots are reserved` or `too many connections for role`\n"
            "- Rising pool utilization warnings (`active=18/20`, `waiting > 0`) preceding errors.\n\n"
            "## Common Causes\n"
            "- Batch reconciliation jobs holding long-running `idle in transaction` connections.\n"
            "- Unindexed or slow queries keeping checked-out connections busy beyond timeout budgets.\n"
            "- Shared connection pools between background workers and latency-sensitive checkout APIs.\n\n"
            "## Investigation Steps\n"
            "1. Inspect `pg_stat_activity` for `idle in transaction` sessions blocking pool release.\n"
            "2. Correlate slow query warnings (`duration_ms > 2000`) immediately preceding pool saturation.\n"
            "3. Verify pool `max_size`, `connection_timeout`, and leak detection thresholds.\n"
            "4. Check whether upstream HTTP 500s share `correlation_id` values with database acquisition failures.\n\n"
            "## Preventive Measures\n"
            "- Enforce `idle_in_transaction_session_timeout` and `statement_timeout`.\n"
            "- Isolate batch workloads into dedicated read replicas or separate connection pools.\n"
            "- Deploy PgBouncer transaction pooling for bursty microservices.\n"
        ),
    },
    {
        "title": "Database Connectivity Failure & Failover Troubleshooting",
        "category": "runbook",
        "filename": "database-connectivity-failures.md",
        "tags": "database,connectivity,postgres,readiness,failover,network,db-prod-01",
        "content_type": "markdown",
        "content": (
            "# Database Connectivity Failure & Failover Troubleshooting\n\n"
            "## Symptoms\n"
            "- Readiness probes failing to connect to primary database host/port (e.g., `db-prod-01:5432`).\n"
            "- `ConnectionRefusedError`, DNS lookup errors, or TLS handshake failures on DB connections.\n"
            "- API gateway fallback routing triggered due to unhealthy upstream services.\n\n"
            "## Investigation Steps\n"
            "1. Verify primary DB host health, listener port status, and CPU/I/O saturation.\n"
            "2. Check firewall/security group rules, VPC peering, and recent certificate rotations.\n"
            "3. Confirm whether replication lag or superuser slot exhaustion is blocking client roles.\n"
            "4. Inspect service readiness probe thresholds so healthy nodes are not prematurely evicted.\n\n"
            "## Preventive Measures\n"
            "- Configure automated read-replica promotion tests and connection retry jitter.\n"
            "- Alert early at 75% `max_connections` utilization before saturation occurs.\n"
        ),
    },
    {
        "title": "Authentication Failure Spike & JWT Key Rotation Guide",
        "category": "security",
        "filename": "auth-spike-jwt-rotation.md",
        "tags": "auth,security,401,jwt,invalid-signature,brute-force,rate-limit,429,auth-service",
        "content_type": "markdown",
        "content": (
            "# Authentication Failure Spike & JWT Key Rotation Guide\n\n"
            "## Symptoms\n"
            "- Burst of `401 Unauthorized` and `AuthError: InvalidPasswordHash` errors from concentrated IPs.\n"
            "- `InvalidSignatureError: Signature verification failed` referencing an older signing key ID (`kid`).\n"
            "- `api-gateway` emitting `429 Too Many Requests` and brute-force threshold alerts.\n\n"
            "## Common Causes\n"
            "- Credential stuffing or brute-force login attempts targeting privileged service accounts.\n"
            "- Premature removal of a previous JWT signing key from JWKS during key rotation.\n"
            "- Clock skew across authentication servers invalidating short-lived tokens.\n\n"
            "## Investigation Steps\n"
            "1. Group `401` rejections by `source_ip`, targeted usernames, and `correlation_id`.\n"
            "2. Separate external credential failures from internal `InvalidSignatureError` events.\n"
            "3. Confirm JWKS cache serves both active and grace-window signing keys.\n"
            "4. Validate WAF rate-limiting, temporary IP blocking, and NTP sync across nodes.\n\n"
            "## Preventive Measures\n"
            "- Maintain a 24h+ JWKS grace period for rotated keys.\n"
            "- Enforce adaptive rate limiting, MFA on privileged accounts, and bot mitigation.\n"
        ),
    },
    {
        "title": "HTTP 500 Internal Server Error Triage Playbook",
        "category": "playbook",
        "filename": "http-500-triage-playbook.md",
        "tags": "http-500,500,api-gateway,upstream,internal-server-error,order-service,billing-service",
        "content_type": "markdown",
        "content": (
            "# HTTP 500 Internal Server Error Triage Playbook\n\n"
            "## Symptoms\n"
            "- Sudden increase in `HTTP 500` responses logged by `api-gateway`.\n"
            "- `UpstreamServiceException` correlating with database, auth, or runtime errors on downstream APIs.\n\n"
            "## Investigation Steps\n"
            "1. Follow `correlation_id` from `api-gateway` into the owning backend service.\n"
            "2. Identify the earliest non-gateway exception (often DB acquisition failure or unhandled error).\n"
            "3. Verify whether the HTTP 500 spike aligns with a recent deployment, schema change, or traffic burst.\n"
            "4. Differentiate isolated bad-input errors from systemic dependency failures.\n\n"
            "## Preventive Measures\n"
            "- Return structured problem details with trace IDs while keeping internal stack traces private.\n"
            "- Guard endpoints with circuit breakers and graceful degradation fallbacks.\n"
        ),
    },
    {
        "title": "API Timeout Cascade & Circuit Breaker Recovery",
        "category": "runbook",
        "filename": "api-timeout-circuit-breaker.md",
        "tags": "timeout,504,503,latency,circuit-breaker,retry-storm,api-gateway,payment-service,stripe-proxy",
        "content_type": "markdown",
        "content": (
            "# API Timeout Cascade & Circuit Breaker Recovery\n\n"
            "## Symptoms\n"
            "- Progressive `p95` latency warnings (`duration_ms > 2000`) ahead of hard timeouts.\n"
            "- Repeated `TimeoutError: Read timed out` calling downstream proxies (e.g., `stripe-proxy`).\n"
            "- `504 Gateway Timeout`, `503 Service Unavailable`, and `CircuitBreakerOpenError: Failing fast`.\n"
            "- SLA error budget burn alerts on `api-gateway`.\n\n"
            "## Investigation Steps\n"
            "1. Compare gateway timeout vs downstream read timeout budgets so retries fit cleanly.\n"
            "2. Check if aggressive client/gateway retries amplified load on a slow dependency (retry storm).\n"
            "3. Inspect worker queue depth and thread pool saturation during degraded mode.\n"
            "4. Verify canary probe latency in `half-open` state before fully closing the circuit breaker.\n\n"
            "## Preventive Measures\n"
            "- Apply exponential backoff with jitter and strict retry caps.\n"
            "- Queue non-blocking checkout requests asynchronously during downstream processor slowdowns.\n"
        ),
    },
    {
        "title": "Memory Pressure, OOMKilled & Heap Exhaustion Guide",
        "category": "runbook",
        "filename": "memory-pressure-oom-guide.md",
        "tags": "memory,oom,oomkilled,heap,gc,latency,container,degradation",
        "content_type": "markdown",
        "content": (
            "# Memory Pressure, OOMKilled & Heap Exhaustion Guide\n\n"
            "## Symptoms\n"
            "- `OutOfMemoryError`, `OOMKilled`, excessive GC pause warnings, or rising RSS/heap usage.\n"
            "- Sudden worker restarts coinciding with elevated request latency or dropped requests.\n\n"
            "## Investigation Steps\n"
            "1. Compare container memory limits against peak RSS prior to restart events.\n"
            "2. Inspect large payload endpoints, unbounded in-memory caches, or batch jobs.\n"
            "3. Capture heap dumps or memory profiles in staging before increasing resource limits blindly.\n\n"
            "## Preventive Measures\n"
            "- Bound cache TTLs and batch chunk sizes.\n"
            "- Alert at 80% memory utilization and monitor GC pause time percentiles.\n"
        ),
    },
    {
        "title": "Service Dependency Failure & Blast-Radius Analysis",
        "category": "architecture",
        "filename": "service-dependency-failures.md",
        "tags": "dependency,propagation,blast-radius,gateway,order-service,payment-service,auth-service,degradation",
        "content_type": "markdown",
        "content": (
            "# Service Dependency Failure & Blast-Radius Analysis\n\n"
            "## Typical Service Topology\n"
            "- `api-gateway` -> `order-service`, `billing-service`, `payment-service`, `auth-service`\n"
            "- `order-service` -> `inventory-service`, `payment-service`, `auth-service`, PostgreSQL (`db-prod-01`)\n"
            "- `payment-service` -> `stripe-proxy` (external processor)\n\n"
            "## Investigation Steps\n"
            "1. Trace shared `correlation_id` chains to distinguish root dependency failures from caller symptoms.\n"
            "2. Order events chronologically to verify whether upstream gateway 500/504 errors follow downstream faults.\n"
            "3. Avoid confusing temporal coincidence with causation—require correlation IDs, matching dependency links, or repeating error sequences.\n\n"
            "## Preventive Measures\n"
            "- Add bulkheads, strict timeouts, and dependency health dashboards.\n"
        ),
    },
    {
        "title": "Application Exception Handling & Incident Triage Checklist",
        "category": "playbook",
        "filename": "exception-handling-triage.md",
        "tags": "exception,triage,sre,postmortem,evidence,correlation,logging,stacktrace",
        "content_type": "markdown",
        "content": (
            "# Application Exception Handling & Incident Triage Checklist\n\n"
            "## Separating Noise from Incidents\n"
            "- Isolated single-user validation or optional-field errors (e.g., invalid coupon header, SMS opt-out) rarely represent systemic outages.\n"
            "- Escalate when repeated exception signatures, sudden error bursts, critical probes, or cascading dependency timeouts appear.\n\n"
            "## Triage Checklist\n"
            "1. Identify the first anomalous warning or burst onset preceding critical events.\n"
            "2. Follow `correlation_id` across gateway, application, and data-layer services.\n"
            "3. Preserve malformed or truncated lines as potential crash artifacts.\n"
            "4. Distinguish observed facts from inferred hypotheses.\n"
            "5. Record verified Evidence IDs (`EV-...`) in the final postmortem timeline.\n"
        ),
    },
]


def seed_demo_data_if_empty(db: Session) -> dict[str, int]:
    """Seed reproducible demo scenarios and all missing seeded knowledge runbooks."""
    seeded_files = 0
    seeded_docs = 0

    existing_filenames = {
        fn for fn in db.execute(select(KnowledgeDocument.filename).where(KnowledgeDocument.source_type == "seed")).scalars().all() if fn
    }
    for item in SEED_KNOWLEDGE_DOCS:
        if item["filename"] in existing_filenames:
            continue
        content = item["content"]
        db.add(
            KnowledgeDocument(
                title=item["title"],
                category=item["category"],
                filename=item["filename"],
                tags=item["tags"],
                content=content,
                content_type=item["content_type"],
                file_size=len(content.encode("utf-8")),
                source_type="seed",
            )
        )
        seeded_docs += 1
    if seeded_docs:
        db.commit()

    existing_files = db.execute(select(func.count(LogFile.id))).scalar() or 0
    if existing_files == 0:
        sample_dir = PROJECT_ROOT / "sample_logs"
        for scenario_key, filename in DEMO_SCENARIOS:
            path = sample_dir / filename
            if not path.exists():
                logger.warning("Sample log file missing: %s", path)
                continue
            try:
                raw_bytes = path.read_bytes()
                ingest_log_bytes(
                    db,
                    filename=filename,
                    raw_bytes=raw_bytes,
                    source_type="demo",
                    scenario_key=scenario_key,
                    group_incident_by_file=True,
                )
                seeded_files += 1
            except DuplicateFileError:
                pass
            except Exception as exc:
                logger.exception("Failed seeding demo scenario %s: %s", filename, exc)

    return {"seeded_files": seeded_files, "seeded_docs": seeded_docs}


def reset_demo_data(db: Session) -> dict[str, int]:
    """Replace seeded demo scenarios and refresh seeded knowledge runbooks cleanly."""
    for model in (IncidentChatMessage, IncidentAnalysis, Incident, LogFile):
        for row in db.execute(select(model)).scalars().all():
            db.delete(row)
    for doc in db.execute(select(KnowledgeDocument).where(KnowledgeDocument.source_type == "seed")).scalars().all():
        db.delete(doc)
    db.commit()
    return seed_demo_data_if_empty(db)


def load_demo_scenario(db: Session, scenario_key: str) -> LogFile:
    """Explicitly ingest one of the reproducible sample log files if not already loaded."""
    sample_dir = PROJECT_ROOT / "sample_logs"
    mapping = dict(DEMO_SCENARIOS)
    if scenario_key not in mapping:
        raise ValueError(f"Unknown scenario '{scenario_key}'. Valid options: {', '.join(mapping.keys())}")
    path = sample_dir / mapping[scenario_key]
    if not path.exists():
        raise FileNotFoundError(f"Demo log file not found: {path.name}")
    log_file, _, _ = ingest_log_bytes(
        db,
        filename=path.name,
        raw_bytes=path.read_bytes(),
        source_type="demo",
        scenario_key=scenario_key,
        group_incident_by_file=True,
    )
    return log_file
