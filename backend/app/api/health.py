from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import __version__
from app.core.config import get_settings
from app.core.database import get_db
from app.models.entities import Incident, KnowledgeDocument, LogEntry, LogFile
from app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    settings = get_settings()
    db_status = "healthy"
    counts = {"files": 0, "logs": 0, "incidents": 0, "knowledge_docs": 0}
    try:
        db.execute(text("SELECT 1"))
        counts = {
            "files": int(db.execute(select(func.count(LogFile.id))).scalar() or 0),
            "logs": int(db.execute(select(func.count(LogEntry.id))).scalar() or 0),
            "incidents": int(db.execute(select(func.count(Incident.id))).scalar() or 0),
            "knowledge_docs": int(db.execute(select(func.count(KnowledgeDocument.id))).scalar() or 0),
        }
    except Exception:
        db_status = "unhealthy"

    return HealthResponse(
        status="ok" if db_status == "healthy" else "degraded",
        service=settings.app_name,
        version=__version__,
        environment=settings.app_env,
        database=db_status,
        timestamp=datetime.now(timezone.utc),
        counts=counts,
        llm_provider=settings.llm_provider,
        llm_configured=settings.groq_key_configured,
        llm_model=settings.groq_model,
        max_upload_size_mb=settings.max_upload_size_mb,
        ephemeral_storage=settings.ephemeral_storage,
        demo_protect_destructive=settings.demo_protect_destructive,
        version_note="TraceLens AI v0.1 — Demo Ready",
    )
