from __future__ import annotations

from typing import List

from app.models.entities import KnowledgeDocument
from app.schemas.knowledge import KnowledgeDocumentDetail, KnowledgeDocumentRead


def parse_tags(raw_tags: str) -> List[str]:
    if not raw_tags:
        return []
    return [t.strip() for t in raw_tags.split(",") if t.strip()]


def build_preview(content: str, max_len: int = 180) -> str:
    clean = " ".join((content or "").split())
    if len(clean) <= max_len:
        return clean
    return clean[:max_len].rstrip() + "..."


def to_knowledge_read(doc: KnowledgeDocument, score: float | None = None, snippet: str | None = None) -> KnowledgeDocumentRead:
    return KnowledgeDocumentRead(
        id=doc.id,
        title=doc.title,
        category=doc.category,
        filename=doc.filename,
        tags=parse_tags(doc.tags),
        content_type=doc.content_type,
        file_size=doc.file_size,
        source_type=doc.source_type,
        preview=snippet if snippet else build_preview(doc.content),
        score=score,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


def to_knowledge_detail(doc: KnowledgeDocument) -> KnowledgeDocumentDetail:
    return KnowledgeDocumentDetail(
        id=doc.id,
        title=doc.title,
        category=doc.category,
        filename=doc.filename,
        tags=parse_tags(doc.tags),
        content_type=doc.content_type,
        file_size=doc.file_size,
        source_type=doc.source_type,
        preview=build_preview(doc.content),
        score=None,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        content=doc.content,
    )
