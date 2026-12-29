from __future__ import annotations

import json
from typing import List, Optional, Tuple

from sqlalchemy import asc, desc, select
from sqlalchemy.orm import Session

from app.anomaly.detector import AnomalyFinding, detect_anomaly_findings
from app.correlation.correlator import CorrelationFinding, correlate_event_chains
from app.llm.provider import get_llm_provider
from app.log_parser.parser import ParsedLogRecord
from app.models.entities import (
    Incident,
    IncidentAnalysis,
    IncidentChatMessage,
    IncidentEvidence,
    KnowledgeDocument,
    LogEntry,
)
from app.rag.retriever import rank_documents_tfidf
from app.schemas.investigation import (
    AnomalyFindingRead,
    CorrelationFindingRead,
    InvestigationChatMessageRead,
    InvestigationChatResponse,
    InvestigationResponse,
    KnowledgeSourceRef,
    StructuredRCAReport,
)


def _entry_to_parsed(entry: LogEntry) -> ParsedLogRecord:
    return ParsedLogRecord(
        line_number=entry.line_number,
        evidence_id=entry.evidence_id,
        timestamp=entry.timestamp,
        timestamp_raw=entry.timestamp_raw,
        level=entry.level,
        level_raw=entry.level_raw,
        service=entry.service,
        message=entry.message,
        exception_details=entry.exception_details,
        correlation_id=entry.correlation_id,
        raw_content=entry.raw_content,
        parse_status=entry.parse_status,
        extra_metadata={},
    )


def _load_incident_evidence(db: Session, incident_id: int) -> Tuple[List[LogEntry], List[ParsedLogRecord]]:
    rows = db.execute(
        select(LogEntry)
        .join(IncidentEvidence, IncidentEvidence.log_entry_id == LogEntry.id)
        .where(IncidentEvidence.incident_id == incident_id)
        .order_by(asc(LogEntry.timestamp.is_(None)), asc(LogEntry.timestamp), asc(LogEntry.id))
    ).scalars().all()
    return list(rows), [_entry_to_parsed(e) for e in rows]


def _serialize_evidence_records(entries: List[LogEntry]) -> List[dict]:
    return [
        {
            "evidence_id": e.evidence_id,
            "timestamp": e.timestamp.isoformat() if e.timestamp else None,
            "level": e.level,
            "service": e.service,
            "correlation_id": e.correlation_id,
            "message": e.message,
            "exception_details": e.exception_details,
        }
        for e in entries
    ]


def _retrieve_incident_knowledge(
    db: Session,
    incident: Incident,
    entries: List[LogEntry],
    anomalies: List[AnomalyFinding],
    top_k: int = 4,
) -> List[KnowledgeSourceRef]:
    docs = db.execute(select(KnowledgeDocument)).scalars().all()
    if not docs:
        return []

    query_parts = [incident.title, incident.affected_service, incident.summary]
    query_parts.extend(a.explanation for a in anomalies[:4])
    query_parts.extend(
        f"{e.message} {e.exception_details or ''}"
        for e in entries[:10]
        if e.level in ("WARNING", "ERROR", "CRITICAL")
    )
    query = " ".join(query_parts)
    hits = rank_documents_tfidf(query, docs, top_k=top_k)
    return [
        KnowledgeSourceRef(
            document_id=h.document.id,
            title=h.document.title,
            category=h.document.category,
            chunk_index=h.chunk_index,
            score=h.score,
            excerpt=h.snippet,
        )
        for h in hits
    ]


def compute_incident_anomalies(db: Session, incident: Incident) -> List[AnomalyFinding]:
    _entries, parsed = _load_incident_evidence(db, incident.id)
    return detect_anomaly_findings(parsed)


def compute_incident_correlations(db: Session, incident: Incident) -> List[CorrelationFinding]:
    _entries, parsed = _load_incident_evidence(db, incident.id)
    return correlate_event_chains(parsed)


def _analysis_to_response(row: IncidentAnalysis) -> InvestigationResponse:
    report = StructuredRCAReport.model_validate_json(row.report_json)
    anomalies = [AnomalyFindingRead.model_validate(a) for a in json.loads(row.anomalies_json or "[]")]
    correlations = [CorrelationFindingRead.model_validate(c) for c in json.loads(row.correlations_json or "[]")]
    rejected = json.loads(row.rejected_evidence_ids_json or "[]")
    verified_count = len({s.evidence_id for s in report.supporting_evidence} | {eid for c in report.probable_root_causes for eid in c.evidence_ids})
    return InvestigationResponse(
        id=row.id,
        incident_id=row.incident_id,
        analysis_source=row.analysis_source,
        model_used=row.model_used,
        fallback_reason=row.fallback_reason,
        verified_evidence_count=verified_count,
        rejected_evidence_ids=rejected,
        report=report,
        anomalies=anomalies,
        correlations=correlations,
        created_at=row.created_at,
    )


def get_latest_analysis(db: Session, incident_id: int) -> Optional[InvestigationResponse]:
    row = db.execute(
        select(IncidentAnalysis)
        .where(IncidentAnalysis.incident_id == incident_id)
        .order_by(desc(IncidentAnalysis.created_at), desc(IncidentAnalysis.id))
        .limit(1)
    ).scalar_one_or_none()
    if row is None:
        return None
    return _analysis_to_response(row)


def run_incident_investigation(
    db: Session,
    incident: Incident,
    force: bool = False,
) -> InvestigationResponse:
    """
    Execute the complete 12-step TraceLens AI investigation pipeline:
    evidence -> anomalies -> correlations -> TF-IDF RAG -> Groq (or deterministic fallback)
    -> Pydantic validation -> evidence ID verification -> SQLite persistence.
    """
    if not force:
        existing = get_latest_analysis(db, incident.id)
        if existing is not None:
            return existing

    entries, parsed = _load_incident_evidence(db, incident.id)
    anomalies = detect_anomaly_findings(parsed)
    correlations = correlate_event_chains(parsed)
    knowledge_sources = _retrieve_incident_knowledge(db, incident, entries, anomalies, top_k=4)

    evidence_records = _serialize_evidence_records(entries)
    anomalies_dicts = [a.to_dict() for a in anomalies]
    correlations_dicts = [c.to_dict() for c in correlations]

    provider = get_llm_provider()
    report, analysis_source, model_used, fallback_reason, rejected = provider.investigate_incident(
        title=incident.title,
        affected_service=incident.affected_service,
        severity=incident.severity,
        summary=incident.summary,
        root_cause_hint=incident.root_cause_hint or incident.summary,
        evidence_records=evidence_records,
        anomalies=anomalies_dicts,
        correlations=correlations_dicts,
        knowledge_sources=knowledge_sources,
    )

    # Update parent incident metadata so list view reflects latest investigation source & hint
    incident.analysis_source = analysis_source
    if report.probable_root_causes:
        incident.root_cause_hint = report.probable_root_causes[0].cause
    if incident.status == "open":
        incident.status = "investigating"

    analysis_row = IncidentAnalysis(
        incident_id=incident.id,
        analysis_source=analysis_source,
        model_used=model_used,
        severity=report.severity,
        report_json=report.model_dump_json(),
        anomalies_json=json.dumps(anomalies_dicts, ensure_ascii=False),
        correlations_json=json.dumps(correlations_dicts, ensure_ascii=False),
        rejected_evidence_ids_json=json.dumps(rejected, ensure_ascii=False),
        fallback_reason=fallback_reason,
    )
    db.add(analysis_row)
    db.commit()
    db.refresh(analysis_row)
    return _analysis_to_response(analysis_row)


def _msg_to_read(msg: IncidentChatMessage) -> InvestigationChatMessageRead:
    return InvestigationChatMessageRead(
        id=msg.id,
        incident_id=msg.incident_id,
        role=msg.role,
        content=msg.content,
        evidence_ids=json.loads(msg.evidence_ids_json or "[]"),
        analysis_source=msg.analysis_source,
        model_used=msg.model_used,
        created_at=msg.created_at,
    )


def get_incident_chat_history(db: Session, incident_id: int) -> List[InvestigationChatMessageRead]:
    rows = db.execute(
        select(IncidentChatMessage)
        .where(IncidentChatMessage.incident_id == incident_id)
        .order_by(asc(IncidentChatMessage.id))
    ).scalars().all()
    return [_msg_to_read(r) for r in rows]


def ask_incident_chat(db: Session, incident: Incident, question: str) -> InvestigationChatResponse:
    entries, parsed = _load_incident_evidence(db, incident.id)
    anomalies = detect_anomaly_findings(parsed)
    correlations = correlate_event_chains(parsed)
    knowledge_sources = _retrieve_incident_knowledge(db, incident, entries, anomalies, top_k=3)

    prior_rows = db.execute(
        select(IncidentChatMessage)
        .where(IncidentChatMessage.incident_id == incident.id)
        .order_by(asc(IncidentChatMessage.id))
    ).scalars().all()
    prior_history = [{"role": r.role, "content": r.content} for r in prior_rows]

    user_msg = IncidentChatMessage(
        incident_id=incident.id,
        role="user",
        content=question.strip(),
        evidence_ids_json="[]",
    )
    db.add(user_msg)
    db.flush()

    provider = get_llm_provider()
    answer, cites, source, model_used = provider.answer_incident_question(
        question=question.strip(),
        title=incident.title,
        affected_service=incident.affected_service,
        severity=incident.severity,
        evidence_records=_serialize_evidence_records(entries),
        anomalies=[a.to_dict() for a in anomalies],
        correlations=[c.to_dict() for c in correlations],
        knowledge_sources=knowledge_sources,
        recent_history=prior_history,
    )

    assistant_msg = IncidentChatMessage(
        incident_id=incident.id,
        role="assistant",
        content=answer,
        evidence_ids_json=json.dumps(cites, ensure_ascii=False),
        analysis_source=source,
        model_used=model_used,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    full_history = get_incident_chat_history(db, incident.id)
    return InvestigationChatResponse(
        user_message=_msg_to_read(user_msg),
        assistant_message=_msg_to_read(assistant_msg),
        history=full_history,
    )
