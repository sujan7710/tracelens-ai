from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    database: str
    timestamp: datetime
    counts: dict[str, int]
    llm_provider: str
    llm_configured: bool
    llm_model: str
    max_upload_size_mb: int
    ephemeral_storage: bool = False
    demo_protect_destructive: bool = False
    version_note: Optional[str] = None


class MessageResponse(BaseModel):
    message: str
    model_config = ConfigDict(from_attributes=True)
