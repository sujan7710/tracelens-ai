from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class LogFile(Base):
    """Represents an uploaded or demo log file ingested by TraceLens AI."""

    __tablename__ = "log_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_format: Mapped[str] = mapped_column(String(20), nullable=False)  # log, txt, csv, json, jsonl
    file_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    total_lines: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    parsed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    malformed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warning_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False, default="upload")  # upload | demo
    scenario_key: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, unique=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    entries: Mapped[List["LogEntry"]] = relationship(
        "LogEntry",
        back_populates="log_file",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class LogEntry(Base):
    """A single parsed (or preserved malformed) application log record."""

    __tablename__ = "log_entries"
    __table_args__ = (
        Index("ix_log_entries_level_service", "level", "service"),
        Index("ix_log_entries_timestamp", "timestamp"),
        Index("ix_log_entries_correlation_id", "correlation_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    evidence_id: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    log_file_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("log_files.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    timestamp_raw: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    level: Mapped[str] = mapped_column(String(16), nullable=False, default="INFO", index=True)
    level_raw: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    service: Mapped[str] = mapped_column(String(120), nullable=False, default="unknown-service", index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    exception_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    correlation_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    raw_content: Mapped[str] = mapped_column(Text, nullable=False)
    parse_status: Mapped[str] = mapped_column(String(20), nullable=False, default="parsed")  # parsed | partial | malformed
    is_anomaly: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    anomaly_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    extra_metadata: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    log_file: Mapped["LogFile"] = relationship("LogFile", back_populates="entries")
    evidence_links: Mapped[List["IncidentEvidence"]] = relationship(
        "IncidentEvidence",
        back_populates="log_entry",
        cascade="all, delete-orphan",
    )


class Incident(Base):
    """A correlated cluster of abnormal or error log events."""

    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium", index=True)  # low | medium | high | critical
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open", index=True)  # open | investigating | resolved
    affected_service: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    root_cause_hint: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    analysis_source: Mapped[str] = mapped_column(String(32), nullable=False, default="deterministic_fallback")
    correlation_key: Mapped[Optional[str]] = mapped_column(String(160), nullable=True, unique=True)
    log_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        nullable=False,
    )

    evidence: Mapped[List["IncidentEvidence"]] = relationship(
        "IncidentEvidence",
        back_populates="incident",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    analyses: Mapped[List["IncidentAnalysis"]] = relationship(
        "IncidentAnalysis",
        back_populates="incident",
        cascade="all, delete-orphan",
    )
    chat_messages: Mapped[List["IncidentChatMessage"]] = relationship(
        "IncidentChatMessage",
        back_populates="incident",
        cascade="all, delete-orphan",
    )


class IncidentEvidence(Base):
    """Links an incident to supporting log entry evidence records."""

    __tablename__ = "incident_evidence"
    __table_args__ = (
        UniqueConstraint("incident_id", "log_entry_id", name="uq_incident_log_entry"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("incidents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    log_entry_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("log_entries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    evidence_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    relevance_note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    incident: Mapped["Incident"] = relationship("Incident", back_populates="evidence")
    log_entry: Mapped["LogEntry"] = relationship("LogEntry", back_populates="evidence_links")


class KnowledgeDocument(Base):
    """Troubleshooting runbooks, postmortems, and architecture notes for RAG retrieval."""

    __tablename__ = "knowledge_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="runbook", index=True)
    filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    tags: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_type: Mapped[str] = mapped_column(String(40), nullable=False, default="markdown")
    file_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False, default="upload")  # upload | seed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        nullable=False,
    )


class IncidentAnalysis(Base):
    """Persisted structured RCA investigation result for an incident."""

    __tablename__ = "incident_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("incidents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    analysis_source: Mapped[str] = mapped_column(String(32), nullable=False)  # "groq" | "deterministic_fallback"
    model_used: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    report_json: Mapped[str] = mapped_column(Text, nullable=False)
    anomalies_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    correlations_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    rejected_evidence_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    fallback_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    incident: Mapped["Incident"] = relationship("Incident", back_populates="analyses")


class IncidentChatMessage(Base):
    """Conversation turn scoped strictly to a single incident investigation."""

    __tablename__ = "incident_chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("incidents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # "user" | "assistant"
    content: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    analysis_source: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    model_used: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    incident: Mapped["Incident"] = relationship("Incident", back_populates="chat_messages")
