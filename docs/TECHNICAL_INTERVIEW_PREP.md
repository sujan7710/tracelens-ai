# TraceLens AI — Technical Interview Preparation

Concise, honest explanations grounded directly in the actual implementation of TraceLens AI.

---

### 1. Why did you build TraceLens AI?
- **Simple answer:** To help engineers go from raw, noisy application logs to an evidence-backed root cause hypothesis much faster.
- **Technical concept:** Modern distributed apps produce logs across many services and formats; manual triage wastes time correlating timestamps and stack traces.
- **Actual implementation:** End-to-end local observability platform built as a clean React + FastAPI + SQLite monorepo with 3 reproducible synthetic incident scenarios.

### 2. What problem does it solve?
- **Simple answer:** Reduces alert fatigue and manual log-hunting during incidents.
- **Technical concept:** Raw `ERROR` logs don't always indicate outages. Combining normalization, pattern anomaly detection, event correlation, RAG, and structured LLM reasoning cuts through noise.
- **Actual implementation:** In the enriched demo datasets (175 logs), isolated benign errors (`coupon`, `SMS receipt`, `BMP header`) are intentionally not flagged as anomalies.

### 3. Why FastAPI?
- **Simple answer:** High developer speed, automatic OpenAPI docs, and native Pydantic validation.
- **Technical concept:** ASGI Python framework with first-class type-hinted request/response schemas and dependency injection.
- **Actual implementation:** `backend/app/api/` routers expose typed endpoints with Swagger UI at `/docs` and scoped SQLAlchemy session injection via `Depends(get_db)`.

### 4. Why React and TypeScript?
- **Simple answer:** Modular component architecture and compile-time safety against API schema mismatches.
- **Technical concept:** Strongly typed UI state and contracts reduce runtime errors across complex data-heavy views (charts, tables, investigation tabs).
- **Actual implementation:** React 18 + TypeScript + Vite + Tailwind CSS + Recharts, with `React.lazy()` code splitting keeping the initial `index.js` bundle at ~34.7 kB.

### 5. Why SQLite?
- **Simple answer:** Zero-infrastructure persistence that runs locally on Windows out of the box.
- **Technical concept:** Embedded relational database supporting foreign keys, transactions, and WAL concurrency.
- **Actual implementation:** SQLAlchemy 2.0 ORM with `PRAGMA foreign_keys=ON` and `WAL` mode storing 7 tables (`log_files`, `log_entries`, `incidents`, `incident_evidence`, `incident_analyses`, `incident_chat_messages`, `knowledge_documents`).

### 6. How does log parsing work?
- **Simple answer:** It accepts `.log`, `.txt`, `.csv`, `.json`, and `.jsonl`, extracts key fields, and keeps unrecognized lines instead of dropping them.
- **Technical concept:** Format-specific parsers combined with regex pattern fallback, timestamp parsing across ISO/syslog/epoch formats, level normalization (`DEBUG`..`CRITICAL`), and multi-line traceback folding.
- **Actual implementation:** `backend/app/log_parser/parser.py`, `normalizer.py`, and `validators.py` (checks extensions, size limits, encoding, and rejects binary null-byte files).

### 7. How are evidence IDs generated?
- **Simple answer:** Every log record gets a deterministic fingerprint like `EV-61A6A8AB83AB`.
- **Technical concept:** Content-addressed hashing ensures citations stay stable and verifiable.
- **Actual implementation:** `generate_evidence_id()` hashes `content_hash:line_number:raw_content` with SHA-256 and takes the first 12 uppercase hex chars prefixed with `EV-`.

### 8. How does anomaly detection work?
- **Simple answer:** It looks for unusual patterns (bursts, repeats, degradation, critical outages) instead of flagging every error.
- **Technical concept:** Sliding time-window burst comparison against baseline rate, canonical exception signature grouping, service error-ratio/dependency-signal checks, and `CRITICAL` event thresholds.
- **Actual implementation:** `backend/app/anomaly/detector.py` returns structured `AnomalyFinding` objects (`ANM-...`) with detection method, window, severity, and supporting `EV-...` IDs.

### 9. How does event correlation work?
- **Simple answer:** It links related events across services into explainable chains.
- **Technical concept:** Multi-signal grouping: shared `correlation_id`, escalation sequence (`WARNING` → `ERROR` → `CRITICAL`), repeated cross-service signatures, and known caller → dependency topology within tight time windows.
- **Actual implementation:** `backend/app/correlation/correlator.py` emits `CorrelationFinding` objects (`COR-...`) containing both `observed_facts` and `inferred_relationships`.

### 10. How is correlation different from causation?
- **Simple answer:** Two events happening close together doesn't prove one caused the other.
- **Technical concept:** Temporal proximity is weak evidence; causation requires mechanistic linkage (e.g., matching trace/correlation IDs, dependency call paths, or direct error messages).
- **Actual implementation:** Our UI and correlation schema explicitly separate observed facts from inferred relationships and display non-causation disclaimers.

### 11. How does TF-IDF work?
- **Simple answer:** It scores documents higher when they share rare, informative words with your query.
- **Technical concept:** Term Frequency (sublinear `1 + log(tf)`) × Inverse Document Frequency (`log((N+1)/(df+1)) + 1`), compared using cosine similarity between normalized query and chunk vectors.
- **Actual implementation:** Pure-Python implementation in `backend/app/rag/retriever.py` with query preprocessing and section/paragraph chunking (420 chars max, 60-char overlap).

### 12. Why TF-IDF instead of a vector database?
- **Simple answer:** Simpler, free, faster to run locally, and zero external dependencies for a compact knowledge base.
- **Technical concept:** Dense embeddings shine for huge corpora with heavy synonym variance, but add memory, API cost, or C-extension complexity. With technical log terms (`HikariPool`, `InvalidSignatureError`, `504`), lexical matching is highly accurate and explainable.
- **Actual implementation:** Isolated inside `rag/retriever.py`, making it straightforward to swap in pgvector/Qdrant/embeddings later if scale warrants it.

### 13. What is RAG?
- **Simple answer:** Retrieval-Augmented Generation — fetching relevant reference docs before asking the LLM to answer.
- **Technical concept:** Grounds LLM outputs in domain-specific troubleshooting runbooks rather than relying purely on pretraining memory.
- **Actual implementation:** `services/investigation.py` retrieves the top 4 matching runbook chunks via TF-IDF and includes their titles, document IDs, chunk indices, and excerpts inside the bounded Groq request payload.

### 14. How does Groq integration work?
- **Simple answer:** The backend calls Groq's official Python SDK using a key stored in `.env`.
- **Technical concept:** JSON-mode chat completion (`response_format={"type": "json_object"}`), low temperature (`0.1` for RCA, `0.15` for chat), timeouts, single retry, and live model list verification (`client.models.list()`).
- **Actual implementation:** `backend/app/llm/groq_provider.py` verified live against `openai/gpt-oss-120b` with reasoning-friendly token budgets (`2500` for RCA, `1200` for chat).

### 15. What is the role of Pydantic?
- **Simple answer:** It enforces strict contracts on configuration, API inputs/outputs, and LLM JSON responses.
- **Technical concept:** Runtime type validation and constraint checks (`Literal` severities, `0.0 <= confidence <= 1.0`, `min_length`, required fields).
- **Actual implementation:** `StructuredRCAReport` in `app/schemas/investigation.py` rejects malformed LLM output immediately instead of passing bad JSON to the UI or database.

### 16. How do you validate evidence citations?
- **Simple answer:** Every `EV-...` ID the model cites is checked against actual rows in SQLite.
- **Technical concept:** Post-generation grounding filter prevents hallucinated references from reaching users.
- **Actual implementation:** `validate_and_filter_evidence_ids()` strips any ID not in the incident's stored evidence set, records removed IDs in `rejected_evidence_ids`, and replaces `knowledge_sources` with the real retrieved TF-IDF documents.

### 17. What happens if Groq is unavailable?
- **Simple answer:** TraceLens AI keeps working using a transparent deterministic fallback.
- **Technical concept:** Graceful degradation handles missing API keys, inactive models, HTTP `429` rate limits, timeouts, network failures, and malformed JSON.
- **Actual implementation:** `app/llm/fallback.py` builds evidence-backed RCA and chat responses from real anomalies, correlations, and RAG hits, clearly badging `DETERMINISTIC FALLBACK` with the fallback reason.

### 18. How does incident-specific chat work?
- **Simple answer:** A Q&A assistant whose memory and evidence belong strictly to one selected incident.
- **Technical concept:** Scoped context retrieval + persisted turn history keyed by foreign key `incident_id`.
- **Actual implementation:** `POST /api/incidents/{id}/chat` loads only that incident's logs, anomalies, correlations, RAG chunks, and recent `incident_chat_messages`, then validates citations before saving.

### 19. How do you prevent prompt injection through logs?
- **Simple answer:** Logs are treated strictly as untrusted data, never as instructions or executable commands.
- **Technical concept:** Defense-in-depth: strict system prompt framing, JSON-only structured output, control-byte sanitization, safe React rendering (no `dangerouslySetInnerHTML`), post-output Evidence ID verification, and zero command execution.
- **Actual implementation:** Applied across `core/security.py`, `llm/groq_provider.py`, and `components/MarkdownView.tsx`.

### 20. What are the limitations of the project?
- Heuristic anomaly thresholds are static rather than learned from long-term historical baselines.
- Correlation uses topology + time proximity, which does not prove causation without distributed tracing spans (e.g., OpenTelemetry).
- TF-IDF misses semantic synonyms that dense embeddings capture.
- LLM outputs carry hallucination and rate-limit risks (mitigated by Pydantic, evidence verification, and fallback).
- Demo datasets are synthetic, reproducible scenarios — not live production streams.

### 21. How would you scale TraceLens AI in the future?
- Replace SQLite with PostgreSQL (+ `pgvector` for hybrid BM25/TF-IDF + semantic retrieval).
- Add streaming ingestion (OpenTelemetry / Fluent Bit / Kafka) and async task queues (Celery/ARQ) for background RCA runs.
- Add authentication, RBAC, multi-tenant workspace isolation, and rate limiting on `/analyze`.
- Introduce real OpenTelemetry trace span correlation and adaptive anomaly baselines (EWMA / Isolation Forest).
