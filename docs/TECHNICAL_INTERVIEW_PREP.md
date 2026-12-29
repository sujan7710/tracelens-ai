# TraceLens AI — Technical Interview Preparation

Clear, practical, fresher-friendly explanations grounded strictly in the actual TraceLens AI codebase and live deployment (`https://tracelens-ai-sujan.vercel.app`).

---

### 1. Why was TraceLens AI built?
- **Simple answer:** Debugging production errors by manually reading raw logs is slow and noisy. I built TraceLens AI to automate the journey from raw logs to an evidence-backed root cause summary.
- **Practical example:** In the Database Connection Failure demo (`order-service`), instead of reading 59 log lines manually, TraceLens AI flags the pool exhaustion burst, links upstream gateway `HTTP 500` errors via `correlation_id`, retrieves the PostgreSQL runbook, and generates a structured RCA citing exact log lines (`EV-...`).

### 2. Overall system architecture
- **Simple answer:** A decoupled two-tier web app — a React dashboard calls a FastAPI REST API, which processes logs into SQLite, retrieves relevant runbooks with TF-IDF, and asks Groq LLM for structured JSON root cause analysis (with a deterministic fallback).
- **Flow:** `Vercel (React/TS)` → `Render (FastAPI)` → `Parser & Evidence IDs` → `Anomaly Detector` → `Event Correlator` → `SQLite` → `Chunked TF-IDF RAG` → `Groq (openai/gpt-oss-120b)` → `Pydantic + Evidence Verification` → `Dashboard`.

### 3. Log ingestion pipeline
- **Simple answer:** Users upload `.log`, `.txt`, `.csv`, `.json`, or `.jsonl` files. The backend validates them, extracts structured fields, folds multi-line stack traces onto the parent record, and saves everything — including malformed lines — in SQLite.
- **Key implementation (`backend/app/log_parser/`):** Validates extension allow-list, size cap (`10 MB` local / `5 MB` on Render), UTF-8/Latin-1 decoding, and rejects binary null-byte files. Normalizes levels into `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`.

### 4. SHA-256 duplicate detection & Evidence IDs
- **Simple answer:** Every uploaded file is hashed with SHA-256; uploading the exact same content twice returns `HTTP 409 Conflict` instead of creating duplicate incidents. Every parsed log row also gets a deterministic Evidence ID like `EV-61A6A8AB83AB`.
- **Implementation:** `compute_content_hash()` hashes file bytes for deduplication; `generate_evidence_id()` hashes `content_hash:line_number:raw_content` and prefixes the first 12 uppercase hex characters with `EV-`.

### 5. Anomaly detection
- **Simple answer:** Instead of treating every `ERROR` line as an outage, TraceLens AI looks for *patterns* — error bursts, repeated exceptions, service degradation, and critical failures.
- **Practical example:** All three demo scenarios include one isolated benign error (e.g., optional coupon parse failure, SMS opt-out, BMP thumbnail decode error). Our detector intentionally marks those `is_anomaly = False` to avoid false positives.
- **Implementation (`app/anomaly/detector.py`):** Sliding 60-second burst windows, canonicalized exception signature grouping (≥ 3x), service error ratio/dependency signal checks, and `CRITICAL` event thresholds.

### 6. Event correlation
- **Simple answer:** It groups related events across services into explainable chains (`COR-...`) so you can see *how* a failure spread.
- **How it works (`app/correlation/correlator.py`):** Uses shared `correlation_id` (strongest observed link), chronological escalation (`WARNING → ERROR → CRITICAL`), repeated cross-service signatures, and known caller → dependency topology within 30s windows.
- **Important distinction:** Every chain separates **observed facts** from **inferred relationships** because events happening close in time does **not** prove causation.

### 7. TF-IDF retrieval and RAG
- **Simple answer:** **RAG** (Retrieval-Augmented Generation) means looking up relevant documentation *before* asking the AI to answer, so its response stays grounded in real runbooks. **TF-IDF** scores chunks higher when they share rare technical words (`HikariPool`, `InvalidSignatureError`, `504`) with the incident.
- **Why TF-IDF instead of a vector database?** For ~8–50 internal troubleshooting guides, pure-Python chunked TF-IDF (420-char chunks, 60-char overlap) is free, fast, deterministic, easy to explain, and requires zero extra infrastructure. Similarity scores are clearly labeled as **lexical relevance, not probabilities**.

### 8. Groq integration
- **Simple answer:** The backend calls Groq's official Python SDK using a server-side `GROQ_API_KEY` from environment variables.
- **Model & settings (`app/llm/groq_provider.py`):** Verified live on **`openai/gpt-oss-120b`** with JSON mode (`response_format={"type": "json_object"}`), low temperature (`0.1` for RCA, `0.15` for chat), reasoning-friendly token limits (`2500` RCA / `1200` chat), and live model-list verification (`GET /api/llm/status?verify=true`).

### 9. Structured RCA generation & evidence validation
- **Simple answer:** Instead of displaying an unstructured AI wall of text, TraceLens AI enforces a strict JSON schema using **Pydantic v2** (`StructuredRCAReport`), then checks every single cited `EV-...` ID against real rows in SQLite.
- **Why this matters:** LLMs can hallucinate IDs or drop fields. `validate_and_filter_evidence_ids()` strips any unverified ID before saving and records it in `rejected_evidence_ids`. Confidence scores are explicitly shown as **qualitative estimates, not calibrated probabilities**.

### 10. Deterministic fallback
- **Simple answer:** If Groq is missing a key, hits a free-tier `429` rate limit, times out, or returns malformed JSON, the app does not crash — it switches cleanly to rule-based analysis (`app/llm/fallback.py`).
- **Real example:** During validation, one malformed JSON response triggered automatic fallback, returning a verified RCA with 9 real Evidence IDs, 3 recommended actions, and 3 preventive measures — clearly labeled **`DETERMINISTIC FALLBACK`**.

### 11. FastAPI backend
- **Simple answer:** A modern Python web framework that gives automatic type validation (via Pydantic), clean dependency injection (`Depends(get_db)`), async support, and interactive Swagger docs at `/docs`.
- **Implementation:** Modular routers in `backend/app/api/` (`health`, `logs`, `analytics`, `incidents`, `knowledge`, `llm`), SQLAlchemy ORM sessions, global safe `500` handler, and `lifespan` startup seeding.

### 12. React frontend
- **Simple answer:** A single-page dark-mode observability dashboard built with React 18, TypeScript, Vite, Tailwind CSS, and Recharts.
- **Performance & UX:** Uses `React.lazy()` code splitting so the initial entry chunk is only ~35 kB (Recharts is isolated in its own chunk), a global clickable `EvidenceModal`, custom safe `MarkdownView` (no `dangerouslySetInnerHTML`), skeleton loaders, and toast feedback.

### 13. SQLite and ephemeral storage
- **Simple answer:** Locally, SQLite gives zero-setup relational persistence (`backend/data/tracelens.db`, WAL mode + foreign keys). On Render Free, there is no persistent disk, so the hosted app runs SQLite in `/tmp/tracelens/tracelens.db` (`EPHEMERAL_STORAGE=true`).
- **Honest trade-off:** Uploaded logs, saved RCAs, and chats may reset when Render sleeps, restarts, or redeploys. We handle this transparently with a hosted-demo banner and **idempotent auto-seeding** that restores the 3 demo scenarios and 8 runbooks cleanly on every startup without duplicating rows.

### 14. CORS and API security
- **Simple answer:** Several lightweight layers keep the public demo safe without paid auth services:
  - **CORS:** `CORS_ORIGINS` strictly allows only `https://tracelens-ai-sujan.vercel.app` (verified untrusted origins receive `HTTP 400`).
  - **Destructive Guards:** On Render (`DEMO_PROTECT_DESTRUCTIVE=true`), `DELETE` and `demo/reset` endpoints require `X-Demo-Admin-Token` (constant-time `hmac.compare_digest`) or return `HTTP 403`.
  - **Rate Limiting:** In-memory per-IP sliding-window limiter (`8/min` AI, `10/min` write).
  - **Prompt Injection Defense:** Logs and runbooks are treated as untrusted data; commands are never executed.
  - **HTTP Headers & Secrets:** `nosniff`, `DENY`, `strict-origin-when-cross-origin`; `GROQ_API_KEY` never leaves the backend.

### 15. Vercel and Render deployment
- **Simple answer:** Zero-cost split deployment: **Vercel Hobby** serves the static compiled React app from a global CDN (`frontend/vercel.json` handles SPA rewrites so refreshing `/incidents` never 404s), and **Render Free Web Service** runs FastAPI via `render.yaml` (`uvicorn --app-dir backend app.main:app --host 0.0.0.0 --port $PORT --workers 1`).
- **Caveat to mention confidently in interviews:** Render Free sleeps after ~15 min idle (~50–60s cold start), so I warm it up before live demos and keep the architecture ready to move to PostgreSQL + `pgvector` + Docker Compose when scaling to production.
