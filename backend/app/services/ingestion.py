from __future__ import annotations

import json
from typing import Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.anomaly.detector import detect_anomalies
from app.core.config import get_settings
from app.core.security import sanitize_filename
from app.correlation.correlator import correlate_into_incidents
from app.log_parser.normalizer import compute_content_hash
from app.log_parser.parser import parse_logs
from app.log_parser.validators import validate_log_upload
from app.models.entities import Incident, IncidentEvidence, LogEntry, LogFile


class DuplicateFileError(ValueError):
    """Raised when a file with identical content hash has already been ingested."""


def ingest_log_bytes(
    db: Session,
    filename: str,
    raw_bytes: bytes,
    source_type: str = "upload",
    scenario_key: Optional[str] = None,
    group_incident_by_file: bool = False,
) -> Tuple[LogFile, int, int]:
    """
    Validate, parse, analyze anomalies, persist to SQLite, and correlate incidents.
    Returns (log_file, anomalies_detected, incidents_created).
    """
    settings = get_settings()
    safe_name = sanitize_filename(filename)
    file_format, decoded_text = validate_log_upload(safe_name, raw_bytes, settings.max_upload_size_bytes)
    content_hash = compute_content_hash(raw_bytes)

    existing = db.execute(select(LogFile).where(LogFile.content_hash == content_hash)).scalar_one_or_none()
    if existing is not None:
        raise DuplicateFileError(
            f"A file with identical contents was already ingested as '{existing.filename}' (id={existing.id})."
        )

    parse_result = parse_logs(
        decoded_text,
        file_format=file_format,
        content_hash=content_hash,
        max_entries=settings.max_log_entries_per_file,
    )
    anomalies = detect_anomalies(parse_result.records)

    error_count = sum(1 for r in parse_result.records if r.level in ("ERROR", "CRITICAL"))
    warning_count = sum(1 for r in parse_result.records if r.level == "WARNING")

    log_file = LogFile(
        filename=safe_name,
        file_format=file_format,
        file_size=len(raw_bytes),
        content_hash=content_hash,
        total_lines=parse_result.total_lines,
        parsed_count=parse_result.parsed_count,
        malformed_count=parse_result.malformed_count,
        error_count=error_count,
        warning_count=warning_count,
        source_type=source_type,
        scenario_key=scenario_key,
    )
    db.add(log_file)
    db.flush()

    evidence_to_entry: dict[str, LogEntry] = {}
    for rec in parse_result.records:
        anomaly_reason = anomalies.get(rec.evidence_id)
        entry = LogEntry(
            evidence_id=rec.evidence_id,
            log_file_id=log_file.id,
            line_number=rec.line_number,
            timestamp=rec.timestamp,
            timestamp_raw=rec.timestamp_raw,
            level=rec.level,
            level_raw=rec.level_raw,
            service=rec.service,
            message=rec.message,
            exception_details=rec.exception_details,
            correlation_id=rec.correlation_id,
            raw_content=rec.raw_content,
            parse_status=rec.parse_status,
            is_anomaly=anomaly_reason is not None,
            anomaly_reason=anomaly_reason,
            extra_metadata=json.dumps(rec.extra_metadata, ensure_ascii=False) if rec.extra_metadata else None,
        )
        db.add(entry)
        evidence_to_entry[rec.evidence_id] = entry

    db.flush()

    incident_drafts = correlate_into_incidents(
        parse_result.records,
        anomalies=anomalies,
        file_hash=content_hash,
        group_by_file=group_incident_by_file,
    )

    incidents_created = 0
    for draft in incident_drafts:
        existing_inc = db.execute(
            select(Incident).where(Incident.correlation_key == draft.correlation_key)
        ).scalar_one_or_none()
        if existing_inc is not None:
            continue

        incident = Incident(
            title=draft.title,
            severity=draft.severity,
            status="open",
            affected_service=draft.affected_service,
            summary=draft.summary,
            root_cause_hint=draft.root_cause_hint,
            analysis_source="deterministic_fallback",
            correlation_key=draft.correlation_key,
            log_count=draft.log_count,
            error_count=draft.error_count,
            started_at=draft.started_at,
            ended_at=draft.ended_at,
        )
        db.add(incident)
        db.flush()

        for ev_id in draft.evidence_ids:
            entry = evidence_to_entry.get(ev_id)
            if entry is None:
                continue
            db.add(
                IncidentEvidence(
                    incident_id=incident.id,
                    log_entry_id=entry.id,
                    evidence_id=ev_id,
                    relevance_note=draft.relevance_notes.get(ev_id),
                )
            )
        incidents_created += 1

    db.commit()
    db.refresh(log_file)
    return log_file, len(anomalies), incidents_created
