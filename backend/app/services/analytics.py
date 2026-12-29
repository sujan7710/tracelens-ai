from __future__ import annotations

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.log_parser.normalizer import STANDARD_LEVELS
from app.models.entities import Incident, IncidentEvidence, KnowledgeDocument, LogEntry, LogFile
from app.schemas.analytics import (
    ErrorTrendPoint,
    OverviewAnalyticsResponse,
    ServiceActivityItem,
    SeveritySlice,
)
from app.schemas.incidents import IncidentRead


def build_overview_analytics(db: Session) -> OverviewAnalyticsResponse:
    """Compute real overview metrics and chart series from persisted SQLite data."""
    entries = db.execute(select(LogEntry)).scalars().all()
    files_count = db.execute(select(func.count(LogFile.id))).scalar() or 0
    incidents_all = db.execute(select(Incident).order_by(Incident.created_at.desc(), Incident.id.desc())).scalars().all()
    knowledge_docs_count = db.execute(select(func.count(KnowledgeDocument.id))).scalar() or 0

    if not entries:
        return OverviewAnalyticsResponse(
            logs_processed=0,
            errors_count=0,
            critical_count=0,
            warnings_count=0,
            info_count=0,
            debug_count=0,
            anomalies_count=0,
            malformed_count=0,
            files_count=files_count,
            incidents_count=len(incidents_all),
            open_incidents_count=sum(1 for i in incidents_all if i.status != "resolved"),
            knowledge_docs_count=knowledge_docs_count,
            error_trend=[],
            severity_distribution=[SeveritySlice(level=lvl, count=0) for lvl in STANDARD_LEVELS],
            service_activity=[],
            recent_incidents=[],
        )

    df = pd.DataFrame(
        [
            {
                "timestamp": e.timestamp,
                "level": e.level,
                "service": e.service,
                "is_anomaly": bool(e.is_anomaly),
                "parse_status": e.parse_status,
            }
            for e in entries
        ]
    )

    level_counts = df["level"].value_counts().to_dict()
    errors_only = int(level_counts.get("ERROR", 0))
    critical_count = int(level_counts.get("CRITICAL", 0))
    warnings_count = int(level_counts.get("WARNING", 0))
    info_count = int(level_counts.get("INFO", 0))
    debug_count = int(level_counts.get("DEBUG", 0))

    severity_distribution = [
        SeveritySlice(level=lvl, count=int(level_counts.get(lvl, 0)))
        for lvl in STANDARD_LEVELS
    ]

    # Service activity summary
    service_rows: list[ServiceActivityItem] = []
    for svc, grp in df.groupby("service"):
        service_rows.append(
            ServiceActivityItem(
                service=str(svc),
                total=int(len(grp)),
                errors=int(grp["level"].isin(["ERROR", "CRITICAL"]).sum()),
                warnings=int((grp["level"] == "WARNING").sum()),
                anomalies=int(grp["is_anomaly"].sum()),
            )
        )
    service_rows.sort(key=lambda r: (r.errors, r.total), reverse=True)

    # Time-bucketed error trend (uses minute/hour bucket dynamically depending on span)
    ts_df = df.dropna(subset=["timestamp"]).copy()
    error_trend: list[ErrorTrendPoint] = []
    if not ts_df.empty:
        ts_df["ts"] = pd.to_datetime(ts_df["timestamp"], utc=True)
        span_seconds = (ts_df["ts"].max() - ts_df["ts"].min()).total_seconds()
        if span_seconds <= 7200:
            ts_df["bucket_dt"] = ts_df["ts"].dt.floor("15min")
            fmt = "%H:%M"
        elif span_seconds <= 86400 * 2:
            ts_df["bucket_dt"] = ts_df["ts"].dt.floor("1h")
            fmt = "%H:%M"
        else:
            ts_df["bucket_dt"] = ts_df["ts"].dt.floor("1d")
            fmt = "%b %d"

        for bucket_dt, grp in ts_df.groupby("bucket_dt"):
            error_trend.append(
                ErrorTrendPoint(
                    bucket=bucket_dt.strftime(fmt),
                    errors=int(grp["level"].isin(["ERROR", "CRITICAL"]).sum()),
                    warnings=int((grp["level"] == "WARNING").sum()),
                    info=int(grp["level"].isin(["INFO", "DEBUG"]).sum()),
                    total=int(len(grp)),
                )
            )
        error_trend = error_trend[-24:]

    # Map evidence counts in a single query
    ev_counts = dict(
        db.execute(
            select(IncidentEvidence.incident_id, func.count(IncidentEvidence.id))
            .group_by(IncidentEvidence.incident_id)
        ).all()
    )

    recent_incidents = [
        IncidentRead(
            id=inc.id,
            title=inc.title,
            severity=inc.severity,
            status=inc.status,
            affected_service=inc.affected_service,
            summary=inc.summary,
            root_cause_hint=inc.root_cause_hint,
            analysis_source=inc.analysis_source,
            correlation_key=inc.correlation_key,
            log_count=inc.log_count,
            error_count=inc.error_count,
            started_at=inc.started_at,
            ended_at=inc.ended_at,
            created_at=inc.created_at,
            updated_at=inc.updated_at,
            evidence_count=int(ev_counts.get(inc.id, 0)),
        )
        for inc in incidents_all[:6]
    ]

    return OverviewAnalyticsResponse(
        logs_processed=int(len(df)),
        errors_count=errors_only + critical_count,
        critical_count=critical_count,
        warnings_count=warnings_count,
        info_count=info_count,
        debug_count=debug_count,
        anomalies_count=int(df["is_anomaly"].sum()),
        malformed_count=int((df["parse_status"] == "malformed").sum()),
        files_count=int(files_count),
        incidents_count=len(incidents_all),
        open_incidents_count=sum(1 for i in incidents_all if i.status != "resolved"),
        knowledge_docs_count=int(knowledge_docs_count),
        error_trend=error_trend,
        severity_distribution=severity_distribution,
        service_activity=service_rows[:8],
        recent_incidents=recent_incidents,
    )
