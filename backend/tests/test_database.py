from __future__ import annotations

import pytest
from sqlalchemy import select

from app.models.entities import Incident, IncidentEvidence, KnowledgeDocument, LogEntry, LogFile
from app.rag.retriever import rank_documents_tfidf
from app.services.ingestion import DuplicateFileError, ingest_log_bytes


def test_database_ingestion_and_cascade_delete(db_session):
    sample = (
        "2026-12-29T08:10:00Z | ERROR | order-service | Database connection pool exhausted | correlation_id=req-1\n"
        "2026-12-29T08:10:02Z | ERROR | order-service | Database connection pool exhausted | correlation_id=req-2\n"
        "2026-12-29T08:10:05Z | CRITICAL | order-service | Primary DB unreachable | correlation_id=req-3\n"
    ).encode("utf-8")

    log_file, anomalies_count, incidents_created = ingest_log_bytes(
        db_session,
        filename="db_test.log",
        raw_bytes=sample,
        source_type="upload",
    )

    assert log_file.parsed_count == 3
    assert anomalies_count >= 1
    assert incidents_created == 1

    # Duplicate upload should be rejected cleanly
    with pytest.raises(DuplicateFileError):
        ingest_log_bytes(db_session, filename="db_test_copy.log", raw_bytes=sample)

    # Deleting LogFile cascades to LogEntry and IncidentEvidence
    db_session.delete(log_file)
    db_session.commit()

    assert db_session.execute(select(LogFile)).scalars().all() == []
    assert db_session.execute(select(LogEntry)).scalars().all() == []
    assert db_session.execute(select(IncidentEvidence)).scalars().all() == []
    assert len(db_session.execute(select(Incident)).scalars().all()) == 1


def test_tfidf_retriever_ranks_relevant_runbook_first(db_session):
    db_doc = KnowledgeDocument(
        title="PostgreSQL Pool Runbook",
        category="runbook",
        tags="postgres,hikari,pool",
        content="Investigate HikariPool connection exhausted and too many connections in postgres.",
        content_type="markdown",
        file_size=80,
        source_type="seed",
    )
    auth_doc = KnowledgeDocument(
        title="JWT Authentication Guide",
        category="security",
        tags="jwt,auth,401",
        content="Check InvalidSignatureError and rotated signing keys for auth-service.",
        content_type="markdown",
        file_size=70,
        source_type="seed",
    )
    db_session.add_all([db_doc, auth_doc])
    db_session.commit()

    hits = rank_documents_tfidf("postgres connection pool exhausted", [db_doc, auth_doc], top_k=2)
    assert len(hits) >= 1
    assert hits[0].document.title == "PostgreSQL Pool Runbook"
    assert hits[0].score > 0
