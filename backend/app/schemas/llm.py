from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class LLMStatusResponse(BaseModel):
    provider: str
    model: str
    api_key_status: str  # "configured" | "not_configured" (never returns the key)
    available: bool
    mode: str  # "groq" | "deterministic_fallback"
    verified: bool
    model_found: Optional[bool] = None
    available_models_sample: List[str] = Field(default_factory=list)
    message: str
    error_type: Optional[str] = None
    fallback_enabled: bool = True


class StructuredRCAResponse(BaseModel):
    """Pydantic-validated structured RCA output (used by Groq and deterministic fallback)."""

    summary: str
    probable_root_cause: str
    severity: str
    affected_services: List[str]
    evidence_ids: List[str]
    recommended_steps: List[str]
    confidence: float = Field(ge=0.0, le=1.0)
    analysis_source: str  # "groq" | "deterministic_fallback"
    model_used: Optional[str] = None
