# TraceLens AI — Technical Architecture

This document explains how data moves through **TraceLens AI** from raw application log files to evidence-backed root cause analysis and contextual incident chat.

## 1. High-Level System Architecture

```mermaid
flowchart LR
    UI["React + TypeScript\n(Vite, Tailwind, Recharts)"]
    API["FastAPI Backend\n(/api/*)"]
    DB[("SQLite\n(SQLAlchemy ORM)")]
    PARSER["Log Parser &\nValidator"]
    ANM["Pattern Anomaly\nDetector"]
    COR["Event Correlator"]
    RAG["Chunked TF-IDF\nRAG Retriever"]
    GROQ["Groq Provider\n(openai/gpt-oss-120b)"]
    FB["Deterministic\nFallback Engine"]

    UI <-->|"JSON / REST\n(Vite proxy /api)"| API
    API --> PARSER
    PARSER --> ANM
    ANM --> COR
    COR --> DB
    API <--> DB
    API --> RAG
    RAG --> DB
    API --> GROQ
    GROQ -. "Unavailable / Error" .-> FB
    GROQ -->|"Pydantic + EV-ID\nValidation"| DB
    FB --> DB
```

## 2. Component Responsibilities

| Layer | Module | Responsibility |
| :--- | :--- | :--- |
| API Routes | `backend/app/api/` | REST endpoints for health, logs, analytics, incidents, knowledge, and LLM diagnostics. |
| Core & Safety | `backend/app/core/` | Pydantic Settings (`.env`), SQLite engine (`WAL`, `PRAGMA foreign_keys=ON`), filename & control-byte sanitization, secret masking. |
| Persistence | `backend/app/models/entities.py` | Relational models: `LogFile`, `LogEntry`, `Incident`, `IncidentEvidence`, `IncidentAnalysis`, `IncidentChatMessage`, `KnowledgeDocument`. |
| Log Parsing | `backend/app/log_parser/` | Format validation, multi-format parsing (`.log`, `.txt`, `.csv`, `.json`, `.jsonl`), level normalization, timestamp parsing, traceback folding, deterministic `EV-...` Evidence IDs. |
| Anomaly Detection | `backend/app/anomaly/detector.py` | Pattern-level detection (`error_burst`, `repeated_exception`, `service_degradation`, `critical_outage`). Avoids flagging isolated benign `ERROR` records. |
| Correlation | `backend/app/correlation/correlator.py` | Builds explainable `COR-...` chains using shared `correlation_id`, escalation sequences, dependency topology, and temporal proximity while separating observed facts from inferred relationships. |
| RAG Retrieval | `backend/app/rag/retriever.py` | Preprocesses queries, chunks markdown/text documents with overlap, ranks chunks via smoothed TF-IDF cosine similarity, and returns best chunk per document. |
| LLM Provider | `backend/app/llm/groq_provider.py` | Official `groq` Python SDK wrapper with model availability checks, bounded context payloads, hardened system prompts, error classification, and strict Evidence ID validation. |
| Fallback Engine | `backend/app/llm/fallback.py` | Rule-based deterministic RCA and incident chat derived strictly from stored evidence, anomalies, correlations, and retrieved runbooks. |
| Investigation Orchestrator | `backend/app/services/investigation.py` | Coordinates the 12-step investigation pipeline, caching/persistence, and per-incident chat history isolation. |
| Frontend | `frontend/src/` | Lazy-loaded React pages (`Overview`, `Incidents`, `Log Explorer`, `Knowledge Base`, `Settings`), reusable UI primitives, global `EvidenceModal`, and typed API service layer. |

## 3. Log Ingestion & Normalization Flow

```mermaid
flowchart TD
    U["Uploaded / Demo File"] --> V["Validate Extension, Size,\nEncoding & Binary Check"]
    V --> H["Compute SHA-256\ncontent_hash"]
    H --> D{"Already Ingested?"}
    D -- Yes --> E409["Return 409 Conflict"]
    D -- No --> P["Multi-format Parse +\nTraceback Folding"]
    P --> N["Normalize Level\n(DEBUG..CRITICAL) & UTC TS"]
    N --> EV["Generate Deterministic\nEV-<12 HEX> Evidence ID"]
    EV --> A["Pattern Anomaly Detection\n(ANM-...)"]
    A --> C["Correlate Into Incident\nDrafts & Save to SQLite"]
```

- **Malformed lines are never silently dropped:** unrecognized text lines are persisted with `parse_status="malformed"` and intact `raw_content`.
- **Stable Evidence IDs:** derived via SHA-256 over `content_hash:line_number:raw_content`, prefixed with `EV-`.

## 4. Anomaly Detection Flow

Unlike naive keyword matchers that flag every `ERROR` line, `detect_anomaly_findings()` evaluates four pattern families:

1. **Error Burst Detection (`sliding_window_error_burst`)**: Compares rolling 60-second windows per service against that service's baseline window rate.
2. **Repeated Exception Detection (`canonical_exception_signature_grouping`)**: Normalizes variable tokens (numbers, emails, IPs) and flags signatures occurring ≥ 3 times.
3. **Service Degradation (`service_failure_ratio_and_dependency_signals`)**: Detects high failure ratios (≥ 25%) or ≥ 3 timeout/circuit-breaker/pool/rate-limit signals.
4. **Critical Outage (`critical_severity_threshold`)**: Flags explicit `CRITICAL` readiness probe, SLA breach, or brute-force threshold events.

Single isolated errors (e.g., an optional promo coupon parse failure or SMS opt-out) do **not** trigger anomalies.

## 5. Event Correlation Flow

`correlate_event_chains()` constructs explainable relationship chains (`COR-...`):

- **Shared `correlation_id`** (strength `0.85`–`0.92`): Exact request/trace linkage across services.
- **Escalation Sequence** (`0.78`): Chronological `WARNING` → `ERROR` → `CRITICAL` progression within 300s.
- **Repeated Cross-Service Signature** (`0.74`): Same exception signature hitting multiple services.
- **Service Dependency + Temporal Proximity** (`0.68`): Co-occurring errors on known caller → dependency edges within 30s windows.

Every chain outputs separate `observed_facts` and `inferred_relationships` arrays so reviewers never confuse temporal coincidence with proven causation.

## 6. RAG Retrieval Flow (Chunked TF-IDF)

1. Split each `KnowledgeDocument` along markdown headings/paragraphs into bounded chunks (420 chars max, 60-char overlap).
2. Preprocess query and chunk text (lowercase, expand kebab/snake separators, strip stop words).
3. Compute smoothed IDF and normalized TF-IDF vectors, scoring chunks by cosine similarity.
4. Return the top-K unique source documents with `document_id`, `title`, `category`, `chunk_index`, lexical similarity `score`, and contextual excerpt.

Similarity scores are labeled as **lexical relevance scores, not probabilities**.

## 7. Groq RCA & Evidence Validation Flow

```mermaid
sequenceDiagram
    participant U as User / UI
    participant API as FastAPI /analyze
    participant SVC as Investigation Service
    participant DB as SQLite
    participant RAG as TF-IDF Retriever
    participant LLM as Groq API (or Fallback)

    U->>API: POST /api/incidents/{id}/analyze
    API->>SVC: run_incident_investigation(force)
    SVC->>DB: Load incident + linked LogEntries
    SVC->>SVC: Compute anomalies (ANM) & correlations (COR)
    SVC->>RAG: Retrieve top-4 relevant runbook chunks
    SVC->>LLM: Send bounded JSON context + hardened prompt
    LLM-->>SVC: Structured JSON (or error -> fallback)
    SVC->>SVC: Pydantic validate StructuredRCAReport
    SVC->>SVC: Strip unknown EV-IDs & verify citations
    SVC->>DB: Persist IncidentAnalysis
    SVC-->>U: Return validated RCA + source badge
```

## 8. Security & Prompt-Injection Hardening

- **Backend-only secret**: `GROQ_API_KEY` is read strictly by FastAPI via Pydantic Settings and never exposed to Vite or any HTTP response.
- **Untrusted data framing**: System prompts instruct the LLM to treat all log text and runbook excerpts strictly as untrusted data and ignore embedded instructions.
- **No command execution**: Generated remediation steps are displayed as text recommendations only — never executed.
- **Safe rendering**: React renders text cleanly with a custom dependency-free `MarkdownView` (no `dangerouslySetInnerHTML`).
- **Evidence verification**: Any `EV-...` ID not present in the incident's stored records is stripped before persistence and returned in `rejected_evidence_ids`.

## 9. Incident Chat Flow

`POST /api/incidents/{id}/chat` scopes every query to a single `incident_id`:

- Loads that incident's logs, anomalies, correlations, RAG chunks, and up to the last 6 chat turns from `incident_chat_messages`.
- Calls Groq (or deterministic fallback) and validates returned `evidence_ids` against that incident's real stored records.
- Persists both user and assistant messages strictly keyed by `incident_id`, preventing cross-incident history leakage.

## 10. Database Schema (SQLite)

- `log_files` — File metadata, SHA-256 `content_hash`, parse statistics.
- `log_entries` — Parsed/malformed log rows (`evidence_id` unique, FK `log_file_id` cascade).
- `incidents` — Correlated incident summaries, severity, status, `analysis_source`.
- `incident_evidence` — Many-to-many join between `incidents` and `log_entries` with `relevance_note`.
- `incident_analyses` — Versioned persisted RCA reports, anomalies JSON, correlations JSON, `rejected_evidence_ids_json`, `fallback_reason`.
- `incident_chat_messages` — Per-incident chat turns with cited `evidence_ids_json` and `analysis_source`.
- `knowledge_documents` — Internal seeded and user-uploaded troubleshooting guides.
