from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


RCASeverity = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


class ProbableRootCause(BaseModel):
    cause: str = Field(..., min_length=3, max_length=300)
    confidence: float = Field(..., ge=0.0, le=1.0, description="Qualitative LLM estimate (not a calibrated probability).")
    reasoning: str = Field(..., min_length=3, max_length=800)
    evidence_ids: List[str] = Field(default_factory=list)


class SupportingEvidenceRef(BaseModel):
    evidence_id: str
    explanation: str = Field(..., min_length=2, max_length=500)


class KnowledgeSourceRef(BaseModel):
    document_id: Optional[int] = None
    title: str
    category: str = "runbook"
    chunk_index: int = 0
    score: float = Field(default=0.0, ge=0.0, le=1.0)
    excerpt: str = ""
    score_note: str = "TF-IDF lexical similarity (not a probability)"


class StructuredRCAReport(BaseModel):
    """Pydantic-validated structured RCA output produced by Groq or deterministic fallback."""

    incident_title: str
    severity: RCASeverity
    summary: str
    probable_root_causes: List[ProbableRootCause] = Field(default_factory=list)
    supporting_evidence: List[SupportingEvidenceRef] = Field(default_factory=list)
    related_events: List[str] = Field(default_factory=list)
    recommended_actions: List[str] = Field(default_factory=list)
    preventive_measures: List[str] = Field(default_factory=list)
    knowledge_sources: List[KnowledgeSourceRef] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)

    @field_validator("severity", mode="before")
    @classmethod
    def _normalize_severity(cls, value: Any) -> str:
        raw = str(value or "MEDIUM").strip().upper()
        if raw in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
            return raw
        return "MEDIUM"


class AnomalyFindingRead(BaseModel):
    anomaly_id: str
    anomaly_type: str
    severity: RCASeverity
    affected_service: str
    time_window_start: Optional[str] = None
    time_window_end: Optional[str] = None
    explanation: str
    evidence_ids: List[str] = Field(default_factory=list)
    detection_method: str
    metrics: Dict[str, Any] = Field(default_factory=dict)


class CorrelationTimelineItem(BaseModel):
    evidence_id: str
    timestamp: Optional[str] = None
    service: str
    level: str
    message: str
    correlation_id: Optional[str] = None


class CorrelationFindingRead(BaseModel):
    correlation_id: str
    correlation_type: str
    affected_services: List[str] = Field(default_factory=list)
    evidence_ids: List[str] = Field(default_factory=list)
    timeline: List[CorrelationTimelineItem] = Field(default_factory=list)
    explanation: str
    correlation_strength: float = Field(..., ge=0.0, le=1.0)
    observed_facts: List[str] = Field(default_factory=list)
    inferred_relationships: List[str] = Field(default_factory=list)


class InvestigationResponse(BaseModel):
    id: int
    incident_id: int
    analysis_source: str  # "groq" | "deterministic_fallback"
    model_used: Optional[str] = None
    fallback_reason: Optional[str] = None
    verified_evidence_count: int
    rejected_evidence_ids: List[str] = Field(default_factory=list)
    report: StructuredRCAReport
    anomalies: List[AnomalyFindingRead] = Field(default_factory=list)
    correlations: List[CorrelationFindingRead] = Field(default_factory=list)
    created_at: datetime


class InvestigationChatRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)


class InvestigationChatMessageRead(BaseModel):
    id: int
    incident_id: int
    role: str
    content: str
    evidence_ids: List[str] = Field(default_factory=list)
    analysis_source: Optional[str] = None
    model_used: Optional[str] = None
    created_at: datetime


class InvestigationChatResponse(BaseModel):
    user_message: InvestigationChatMessageRead
    assistant_message: InvestigationChatMessageRead
    history: List[InvestigationChatMessageRead] = Field(default_factory=list)
