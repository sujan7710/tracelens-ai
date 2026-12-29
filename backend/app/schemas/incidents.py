from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


IncidentStatus = Literal["open", "investigating", "resolved"]
IncidentSeverity = Literal["low", "medium", "high", "critical"]


class IncidentEvidenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    log_entry_id: int
    evidence_id: str
    relevance_note: Optional[str] = None
    timestamp: Optional[datetime] = None
    level: Optional[str] = None
    service: Optional[str] = None
    message: Optional[str] = None
    exception_details: Optional[str] = None
    correlation_id: Optional[str] = None


class RelatedKnowledgeHit(BaseModel):
    id: int
    title: str
    category: str
    tags: List[str]
    score: float
    snippet: str


class IncidentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    severity: str
    status: str
    affected_service: str
    summary: str
    root_cause_hint: Optional[str] = None
    analysis_source: str
    correlation_key: Optional[str] = None
    log_count: int
    error_count: int
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    evidence_count: int = 0


class IncidentDetailRead(IncidentRead):
    evidence: List[IncidentEvidenceRead] = Field(default_factory=list)
    related_knowledge: List[RelatedKnowledgeHit] = Field(default_factory=list)


class IncidentListResponse(BaseModel):
    items: List[IncidentRead]
    total: int


class IncidentUpdateRequest(BaseModel):
    status: Optional[IncidentStatus] = None
    severity: Optional[IncidentSeverity] = None
