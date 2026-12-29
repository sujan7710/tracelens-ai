from __future__ import annotations

import math
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import get_client_ip, rate_limiter
from app.core.security import require_destructive_access
from app.log_parser.validators import FileValidationError
from app.models.entities import LogEntry, LogFile
from app.schemas.common import MessageResponse
from app.schemas.logs import LogEntryRead, LogFileRead, LogListResponse, LogUploadResponse
from app.services.ingestion import DuplicateFileError, ingest_log_bytes
from app.services.seed import DEMO_SCENARIOS, load_demo_scenario, reset_demo_data

router = APIRouter(prefix="/logs", tags=["logs"])


def _to_entry_read(entry: LogEntry, filename: Optional[str] = None) -> LogEntryRead:
    return LogEntryRead(
        id=entry.id,
        evidence_id=entry.evidence_id,
        log_file_id=entry.log_file_id,
        filename=filename or (entry.log_file.filename if entry.log_file else None),
        line_number=entry.line_number,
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
        is_anomaly=entry.is_anomaly,
        anomaly_reason=entry.anomaly_reason,
        extra_metadata=entry.extra_metadata,
        created_at=entry.created_at,
    )


@router.post("/upload", response_model=LogUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_log_file(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> LogUploadResponse:
    settings = get_settings()
    rate_limiter.check(f"write:{get_client_ip(request)}", settings.rate_limit_write_per_minute)
    raw_bytes = await file.read()
    try:
        log_file, anomalies_detected, incidents_created = ingest_log_bytes(
            db,
            filename=file.filename or "upload.log",
            raw_bytes=raw_bytes,
            source_type="upload",
        )
    except FileValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except DuplicateFileError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return LogUploadResponse(
        file=LogFileRead.model_validate(log_file),
        anomalies_detected=anomalies_detected,
        incidents_created=incidents_created,
        message=(
            f"Ingested {log_file.parsed_count} parsed and {log_file.malformed_count} malformed "
            f"records from '{log_file.filename}'."
        ),
    )


@router.get("/files", response_model=list[LogFileRead])
def list_log_files(db: Session = Depends(get_db)) -> list[LogFileRead]:
    rows = db.execute(select(LogFile).order_by(desc(LogFile.uploaded_at), desc(LogFile.id))).scalars().all()
    return [LogFileRead.model_validate(r) for r in rows]


@router.delete("/files/{file_id}", response_model=MessageResponse)
def delete_log_file(
    request: Request,
    file_id: int,
    db: Session = Depends(get_db),
) -> MessageResponse:
    require_destructive_access(request)
    log_file = db.get(LogFile, file_id)
    if log_file is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Log file not found.")
    name = log_file.filename
    db.delete(log_file)
    db.commit()
    return MessageResponse(message=f"Deleted log file '{name}' and associated entries.")


@router.get("/services", response_model=list[str])
def list_services(db: Session = Depends(get_db)) -> list[str]:
    rows = db.execute(select(LogEntry.service).distinct().order_by(asc(LogEntry.service))).scalars().all()
    return [str(r) for r in rows if r]


@router.get("", response_model=LogListResponse)
def list_logs(
    q: Optional[str] = Query(default=None, description="Search message, exception, service, evidence ID, or correlation ID"),
    level: Optional[str] = Query(default=None, description="Filter by normalized severity level"),
    service: Optional[str] = Query(default=None, description="Filter by service name"),
    file_id: Optional[int] = Query(default=None, description="Filter by source log file ID"),
    anomalies_only: bool = Query(default=False, description="Only return flagged anomalous entries"),
    sort: str = Query(default="timestamp_desc", pattern="^(timestamp_desc|timestamp_asc|line_asc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
) -> LogListResponse:
    stmt = select(LogEntry, LogFile.filename).join(LogFile, LogEntry.log_file_id == LogFile.id)
    count_stmt = select(func.count(LogEntry.id))

    filters = []
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        filters.append(
            or_(
                LogEntry.message.ilike(pattern),
                LogEntry.exception_details.ilike(pattern),
                LogEntry.service.ilike(pattern),
                LogEntry.correlation_id.ilike(pattern),
                LogEntry.evidence_id.ilike(pattern),
                LogEntry.raw_content.ilike(pattern),
            )
        )
    if level and level.strip() and level.upper() != "ALL":
        filters.append(LogEntry.level == level.strip().upper())
    if service and service.strip() and service.upper() != "ALL":
        filters.append(LogEntry.service == service.strip())
    if file_id is not None:
        filters.append(LogEntry.log_file_id == file_id)
    if anomalies_only:
        filters.append(LogEntry.is_anomaly.is_(True))

    if filters:
        stmt = stmt.where(*filters)
        count_stmt = count_stmt.where(*filters)

    total = int(db.execute(count_stmt).scalar() or 0)

    if sort == "timestamp_asc":
        stmt = stmt.order_by(asc(LogEntry.timestamp.is_(None)), asc(LogEntry.timestamp), asc(LogEntry.id))
    elif sort == "line_asc":
        stmt = stmt.order_by(asc(LogEntry.log_file_id), asc(LogEntry.line_number))
    else:
        stmt = stmt.order_by(asc(LogEntry.timestamp.is_(None)), desc(LogEntry.timestamp), desc(LogEntry.id))

    offset = (page - 1) * page_size
    rows = db.execute(stmt.offset(offset).limit(page_size)).all()
    items = [_to_entry_read(entry, filename=fname) for entry, fname in rows]
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1

    return LogListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/demo/scenarios")
def list_demo_scenarios() -> list[dict[str, str]]:
    return [{"scenario_key": key, "filename": fname} for key, fname in DEMO_SCENARIOS]


@router.post("/demo/reset")
def reset_demo_datasets(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Refresh all demo scenarios and seeded knowledge runbooks (useful after scenario updates)."""
    require_destructive_access(request)
    settings = get_settings()
    rate_limiter.check(f"write:{get_client_ip(request)}", settings.rate_limit_write_per_minute)
    return reset_demo_data(db)


@router.post("/demo/{scenario_key}", response_model=LogFileRead, status_code=status.HTTP_201_CREATED)
def ingest_demo_scenario(scenario_key: str, db: Session = Depends(get_db)) -> LogFileRead:
    try:
        log_file = load_demo_scenario(db, scenario_key)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except DuplicateFileError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return LogFileRead.model_validate(log_file)


@router.get("/{entry_id}", response_model=LogEntryRead)
def get_log_entry(entry_id: int, db: Session = Depends(get_db)) -> LogEntryRead:
    entry = db.get(LogEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Log entry not found.")
    return _to_entry_read(entry)
