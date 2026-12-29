from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import get_client_ip, rate_limiter
from app.models.entities import Incident, IncidentEvidence, KnowledgeDocument, LogEntry
from app.rag.retriever import rank_documents_tfidf
from app.schemas.incidents import (
    IncidentDetailRead,
    IncidentEvidenceRead,
    IncidentListResponse,
    IncidentRead,
    IncidentUpdateRequest,
    RelatedKnowledgeHit,
)
from app.schemas.investigation import (
    AnomalyFindingRead,
    CorrelationFindingRead,
    InvestigationChatMessageRead,
    InvestigationChatRequest,
    InvestigationChatResponse,
    InvestigationResponse,
)
from app.services.investigation import (
    ask_incident_chat,
    compute_incident_anomalies,
    compute_incident_correlations,
    get_incident_chat_history,
    get_latest_analysis,
    run_incident_investigation,
)
from app.services.knowledge_service import parse_tags

router = APIRouter(prefix="/incidents", tags=["incidents"])


def _to_incident_read(inc: Incident, ev_count: int) -> IncidentRead:
    return IncidentRead(
        id=inc.id,
        title=inc.title,
        severity=inc.severity,
        status=inc.status,
        affected_service=inc.affected_service,
        summary=inc.summary,
        root_cause_hint=inc.root_cause_hint,
        analysis_source=inc.analysis_source,
        correlation_key=inc.correlation_key,
        log_count=inc.log_count,
        error_count=inc.error_count,
        started_at=inc.started_at,
        ended_at=inc.ended_at,
        created_at=inc.created_at,
        updated_at=inc.updated_at,
        evidence_count=ev_count,
    )


def _get_incident_or_404(db: Session, incident_id: int) -> Incident:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return inc


@router.get("", response_model=IncidentListResponse)
def list_incidents(
    q: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    severity: Optional[str] = Query(default=None),
    service: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> IncidentListResponse:
    stmt = select(Incident)
    if q and q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Incident.title.ilike(pat),
                Incident.summary.ilike(pat),
                Incident.affected_service.ilike(pat),
            )
        )
    if status_filter and status_filter.strip() and status_filter.lower() != "all":
        stmt = stmt.where(Incident.status == status_filter.strip().lower())
    if severity and severity.strip() and severity.lower() != "all":
        stmt = stmt.where(Incident.severity == severity.strip().lower())
    if service and service.strip() and service.lower() != "all":
        stmt = stmt.where(Incident.affected_service == service.strip())

    incidents = db.execute(stmt.order_by(desc(Incident.created_at), desc(Incident.id))).scalars().all()
    ev_counts = dict(
        db.execute(
            select(IncidentEvidence.incident_id, func.count(IncidentEvidence.id))
            .group_by(IncidentEvidence.incident_id)
        ).all()
    )
    items = [_to_incident_read(inc, int(ev_counts.get(inc.id, 0))) for inc in incidents]
    return IncidentListResponse(items=items, total=len(items))


@router.get("/{incident_id}", response_model=IncidentDetailRead)
def get_incident_detail(incident_id: int, db: Session = Depends(get_db)) -> IncidentDetailRead:
    inc = _get_incident_or_404(db, incident_id)

    ev_rows = db.execute(
        select(IncidentEvidence, LogEntry)
        .join(LogEntry, IncidentEvidence.log_entry_id == LogEntry.id)
        .where(IncidentEvidence.incident_id == incident_id)
        .order_by(LogEntry.timestamp.asc(), LogEntry.id.asc())
    ).all()

    evidence = [
        IncidentEvidenceRead(
            id=ev.id,
            log_entry_id=ev.log_entry_id,
            evidence_id=ev.evidence_id,
            relevance_note=ev.relevance_note,
            timestamp=entry.timestamp,
            level=entry.level,
            service=entry.service,
            message=entry.message,
            exception_details=entry.exception_details,
            correlation_id=entry.correlation_id,
        )
        for ev, entry in ev_rows
    ]

    docs = db.execute(select(KnowledgeDocument)).scalars().all()
    rag_query = " ".join(
        [inc.title, inc.affected_service, inc.summary, inc.root_cause_hint or ""]
        + [e.message or "" for e in evidence[:10]]
    )
    hits = rank_documents_tfidf(rag_query, docs, top_k=4)
    related_knowledge = [
        RelatedKnowledgeHit(
            id=h.document.id,
            title=h.document.title,
            category=h.document.category,
            tags=parse_tags(h.document.tags),
            score=h.score,
            snippet=h.snippet,
        )
        for h in hits
    ]

    base = _to_incident_read(inc, len(evidence))
    return IncidentDetailRead(**base.model_dump(), evidence=evidence, related_knowledge=related_knowledge)


@router.patch("/{incident_id}", response_model=IncidentRead)
def update_incident(
    incident_id: int,
    payload: IncidentUpdateRequest,
    db: Session = Depends(get_db),
) -> IncidentRead:
    inc = _get_incident_or_404(db, incident_id)

    if payload.status is not None:
        inc.status = payload.status
    if payload.severity is not None:
        inc.severity = payload.severity

    db.commit()
    db.refresh(inc)
    ev_count = int(
        db.execute(
            select(func.count(IncidentEvidence.id)).where(IncidentEvidence.incident_id == incident_id)
        ).scalar()
        or 0
    )
    return _to_incident_read(inc, ev_count)


@router.post("/{incident_id}/analyze", response_model=InvestigationResponse)
def analyze_incident(
    request: Request,
    incident_id: int,
    force: bool = Query(default=False, description="Force a fresh investigation instead of returning latest cached analysis."),
    db: Session = Depends(get_db),
) -> InvestigationResponse:
    settings = get_settings()
    rate_limiter.check(f"ai:{get_client_ip(request)}", settings.rate_limit_ai_per_minute)
    inc = _get_incident_or_404(db, incident_id)
    effective_force = False if (force and settings.demo_protect_destructive) else force
    return run_incident_investigation(db, inc, force=effective_force)


@router.get("/{incident_id}/analysis", response_model=InvestigationResponse)
def get_incident_analysis(
    incident_id: int,
    db: Session = Depends(get_db),
) -> InvestigationResponse:
    _get_incident_or_404(db, incident_id)
    latest = get_latest_analysis(db, incident_id)
    if latest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No investigation analysis has been run for this incident yet.",
        )
    return latest


@router.get("/{incident_id}/anomalies", response_model=List[AnomalyFindingRead])
def get_incident_anomalies(
    incident_id: int,
    db: Session = Depends(get_db),
) -> List[AnomalyFindingRead]:
    inc = _get_incident_or_404(db, incident_id)
    findings = compute_incident_anomalies(db, inc)
    return [AnomalyFindingRead.model_validate(f.to_dict()) for f in findings]


@router.get("/{incident_id}/correlations", response_model=List[CorrelationFindingRead])
def get_incident_correlations(
    incident_id: int,
    db: Session = Depends(get_db),
) -> List[CorrelationFindingRead]:
    inc = _get_incident_or_404(db, incident_id)
    chains = compute_incident_correlations(db, inc)
    return [CorrelationFindingRead.model_validate(c.to_dict()) for c in chains]


@router.get("/{incident_id}/chat", response_model=List[InvestigationChatMessageRead])
def list_incident_chat(
    incident_id: int,
    db: Session = Depends(get_db),
) -> List[InvestigationChatMessageRead]:
    _get_incident_or_404(db, incident_id)
    return get_incident_chat_history(db, incident_id)


@router.post("/{incident_id}/chat", response_model=InvestigationChatResponse)
def post_incident_chat(
    request: Request,
    incident_id: int,
    payload: InvestigationChatRequest,
    db: Session = Depends(get_db),
) -> InvestigationChatResponse:
    settings = get_settings()
    rate_limiter.check(f"ai:{get_client_ip(request)}", settings.rate_limit_ai_per_minute)
    inc = _get_incident_or_404(db, incident_id)
    return ask_incident_chat(db, inc, payload.question)
