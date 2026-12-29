from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    category: str
    filename: Optional[str] = None
    tags: List[str]
    content_type: str
    file_size: int
    source_type: str
    preview: str
    score: Optional[float] = None
    created_at: datetime
    updated_at: datetime


class KnowledgeDocumentDetail(KnowledgeDocumentRead):
    content: str


class KnowledgeListResponse(BaseModel):
    items: List[KnowledgeDocumentRead]
    total: int


class KnowledgeCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    category: str = Field(default="runbook", max_length=80)
    tags: List[str] = Field(default_factory=list)
    content: str = Field(..., min_length=10)
    content_type: str = Field(default="markdown", max_length=40)
