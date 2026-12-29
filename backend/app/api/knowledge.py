from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import get_client_ip, rate_limiter
from app.core.security import require_destructive_access, sanitize_filename
from app.log_parser.validators import FileValidationError, validate_knowledge_upload
from app.models.entities import KnowledgeDocument
from app.rag.retriever import rank_documents_tfidf
from app.schemas.common import MessageResponse
from app.schemas.knowledge import (
    KnowledgeCreateRequest,
    KnowledgeDocumentDetail,
    KnowledgeDocumentRead,
    KnowledgeListResponse,
)
from app.services.knowledge_service import to_knowledge_detail, to_knowledge_read

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.get("", response_model=KnowledgeListResponse)
def list_knowledge_docs(
    q: Optional[str] = Query(default=None, description="Semantic TF-IDF search query"),
    category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> KnowledgeListResponse:
    stmt = select(KnowledgeDocument)
    if category and category.strip() and category.lower() != "all":
        stmt = stmt.where(KnowledgeDocument.category == category.strip().lower())
    docs = db.execute(stmt.order_by(desc(KnowledgeDocument.created_at), desc(KnowledgeDocument.id))).scalars().all()

    if q and q.strip():
        results = rank_documents_tfidf(q.strip(), docs, top_k=20, min_score=0.01)
        items = [to_knowledge_read(r.document, score=r.score, snippet=r.snippet) for r in results]
    else:
        items = [to_knowledge_read(d) for d in docs]

    return KnowledgeListResponse(items=items, total=len(items))


@router.get("/{doc_id}", response_model=KnowledgeDocumentDetail)
def get_knowledge_doc(doc_id: int, db: Session = Depends(get_db)) -> KnowledgeDocumentDetail:
    doc = db.get(KnowledgeDocument, doc_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge document not found.")
    return to_knowledge_detail(doc)


@router.post("/upload", response_model=KnowledgeDocumentRead, status_code=status.HTTP_201_CREATED)
async def upload_knowledge_doc(
    request: Request,
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    category: str = Form(default="runbook"),
    tags: str = Form(default=""),
    db: Session = Depends(get_db),
) -> KnowledgeDocumentRead:
    settings = get_settings()
    rate_limiter.check(f"write:{get_client_ip(request)}", settings.rate_limit_write_per_minute)
    raw_bytes = await file.read()
    safe_name = sanitize_filename(file.filename or "document.md")
    try:
        content_type, decoded = validate_knowledge_upload(safe_name, raw_bytes, settings.max_upload_size_bytes)
    except FileValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    doc_title = (title or safe_name.rsplit(".", 1)[0].replace("_", " ").replace("-", " ").title()).strip()[:200]
    normalized_tags = ",".join([t.strip().lower() for t in tags.split(",") if t.strip()])

    doc = KnowledgeDocument(
        title=doc_title,
        category=(category or "runbook").strip().lower()[:80],
        filename=safe_name,
        tags=normalized_tags,
        content=decoded,
        content_type=content_type,
        file_size=len(raw_bytes),
        source_type="upload",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return to_knowledge_read(doc)


@router.post("", response_model=KnowledgeDocumentRead, status_code=status.HTTP_201_CREATED)
def create_knowledge_doc(
    payload: KnowledgeCreateRequest,
    db: Session = Depends(get_db),
) -> KnowledgeDocumentRead:
    normalized_tags = ",".join([t.strip().lower() for t in payload.tags if t.strip()])
    doc = KnowledgeDocument(
        title=payload.title.strip(),
        category=payload.category.strip().lower(),
        filename=None,
        tags=normalized_tags,
        content=payload.content,
        content_type=payload.content_type,
        file_size=len(payload.content.encode("utf-8")),
        source_type="upload",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return to_knowledge_read(doc)


@router.delete("/{doc_id}", response_model=MessageResponse)
def delete_knowledge_doc(
    request: Request,
    doc_id: int,
    db: Session = Depends(get_db),
) -> MessageResponse:
    require_destructive_access(request)
    doc = db.get(KnowledgeDocument, doc_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge document not found.")
    title = doc.title
    db.delete(doc)
    db.commit()
    return MessageResponse(message=f"Deleted knowledge document '{title}'.")
