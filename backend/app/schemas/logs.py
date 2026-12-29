from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class LogFileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    file_format: str
    file_size: int
    total_lines: int
    parsed_count: int
    malformed_count: int
    error_count: int
    warning_count: int
    source_type: str
    scenario_key: Optional[str] = None
    uploaded_at: datetime


class LogEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    evidence_id: str
    log_file_id: int
    filename: Optional[str] = None
    line_number: int
    timestamp: Optional[datetime] = None
    timestamp_raw: Optional[str] = None
    level: str
    level_raw: Optional[str] = None
    service: str
    message: str
    exception_details: Optional[str] = None
    correlation_id: Optional[str] = None
    raw_content: str
    parse_status: str
    is_anomaly: bool
    anomaly_reason: Optional[str] = None
    extra_metadata: Optional[str] = None
    created_at: datetime


class LogListResponse(BaseModel):
    items: List[LogEntryRead]
    total: int
    page: int
    page_size: int
    total_pages: int


class LogUploadResponse(BaseModel):
    file: LogFileRead
    anomalies_detected: int
    incidents_created: int
    message: str
