from __future__ import annotations

from typing import List

from pydantic import BaseModel

from app.schemas.incidents import IncidentRead


class ErrorTrendPoint(BaseModel):
    bucket: str
    errors: int
    warnings: int
    info: int
    total: int


class SeveritySlice(BaseModel):
    level: str
    count: int


class ServiceActivityItem(BaseModel):
    service: str
    total: int
    errors: int
    warnings: int
    anomalies: int


class OverviewAnalyticsResponse(BaseModel):
    logs_processed: int
    errors_count: int
    critical_count: int
    warnings_count: int
    info_count: int
    debug_count: int
    anomalies_count: int
    malformed_count: int
    files_count: int
    incidents_count: int
    open_incidents_count: int
    knowledge_docs_count: int
    error_trend: List[ErrorTrendPoint]
    severity_distribution: List[SeveritySlice]
    service_activity: List[ServiceActivityItem]
    recent_incidents: List[IncidentRead]
