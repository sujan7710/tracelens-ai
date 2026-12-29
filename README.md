# TraceLens AI

**Understand incidents. Find root causes. Resolve faster.**

TraceLens AI is an AI-powered application log analysis and automated root cause investigation platform built with **FastAPI**, **React + TypeScript**, **SQLite**, **chunked TF-IDF RAG**, and **Groq LLM** (with transparent deterministic fallback).

![TraceLens AI Overview Dashboard](docs/screenshots/01_overview_desktop.png)

---

## Problem Statement

During production outages, engineers spend critical minutes manually sifting through noisy, multi-format logs across distributed services to reconstruct failure timelines and pinpoint root causes. Naive keyword alerts flag every `ERROR` line equally, hiding real bursts and cascading dependency failures.

## Solution Overview

TraceLens AI ingests multi-format application logs, assigns deterministic **Evidence IDs (`EV-...`)**, detects **pattern-level anomalies** (ignoring isolated benign errors), builds **explainable cross-service correlations**, retrieves relevant troubleshooting guides via **chunked TF-IDF RAG**, and generates **Pydantic-validated structured Root Cause Analysis (RCA)** using **Groq (`openai/gpt-oss-120b`)** — with every cited Evidence ID verified against SQLite and a **deterministic fallback** when Groq is unavailable.

---

## Key Capabilities

- **Multi-format Log Ingestion:** `.log`, `.txt`, `.csv`, `.json`, `.jsonl` with extension/size/binary validation, SHA-256 deduplication, multi-line stack-trace folding, and preserved malformed lines.
- **Stable Evidence IDs:** Deterministic `EV-<12-hex>` identifiers linked directly to original raw log records.
- **Pattern Anomaly Detection:** Error burst detection, repeated exception signature grouping, service degradation ratios, and critical outage thresholds (`ANM-...`).
- **Explainable Event Correlation:** Shared `correlation_id`, escalation sequences, repeated cross-service patterns, and dependency-aware temporal clusters (`COR-...`) explicitly separating **observed facts** from **inferred relationships**.
- **Chunked TF-IDF Knowledge Retrieval (RAG):** Pure-Python smoothed TF-IDF over 8 internal troubleshooting guides (plus user uploads) returning focused excerpts and lexical relevance scores.
- **Groq Structured RCA + Verification:** Hardened prompts treating logs as untrusted data, strict Pydantic schema validation, automatic stripping of unknown/hallucinated Evidence IDs, and persisted versioned analyses.
- **Scoped Incident AI Chat:** Per-incident persisted investigation assistant with clickable Evidence ID citations and zero cross-incident leakage.
- **Deterministic Fallback:** Seamless degradation on missing keys, inactive models, rate limits (`429`), timeouts, or invalid JSON — always clearly badged as `GROQ LLM` vs `DETERMINISTIC FALLBACK`.
- **Premium Observability UI:** Responsive dark-mode React dashboard with collapsible sidebar, 4 Recharts visualizations, global clickable Evidence Modal, and interactive demo scenarios.

---

## Screenshots

| Overview Dashboard | Incidents & RCA Report |
| :---: | :---: |
| ![Overview](docs/screenshots/01_overview_desktop.png) | ![Incidents RCA](docs/screenshots/02_incidents_rca.png) |

| Log Explorer | Knowledge Base | Settings & Groq Diagnostics |
| :---: | :---: | :---: |
| ![Log Explorer](docs/screenshots/03_log_explorer.png) | ![Knowledge Base](docs/screenshots/04_knowledge_base.png) | ![Settings](docs/screenshots/05_settings.png) |

---

## Architecture

```mermaid
flowchart LR
    UI["React + TypeScript\n(Vite, Tailwind, Recharts)"]
    API["FastAPI Backend\n(/api/*)"]
    DB[("SQLite\n(SQLAlchemy ORM)")]
    P["Log Parser &\nEvidence IDs"]
    ANM["Anomaly\nDetector"]
    COR["Event\nCorrelator"]
    RAG["Chunked TF-IDF\nRetriever"]
    GROQ["Groq LLM\n(openai/gpt-oss-120b)"]
    FB["Deterministic\nFallback"]

    UI <-->|"REST API"| API
    API --> P --> ANM --> COR --> DB
    API <--> DB
    API --> RAG --> DB
    API --> GROQ
    GROQ -. "Error / Offline" .-> FB
    GROQ -->|"Validated RCA"| DB
    FB --> DB
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for detailed sequence and data-flow diagrams.

---

## Technology Stack

- **Backend:** Python 3.12, FastAPI, Uvicorn, Pydantic v2, pydantic-settings, SQLAlchemy 2.0, Pandas, SQLite (WAL + Foreign Keys), `groq` official Python SDK, Pytest, HTTPX.
- **Frontend:** React 18, TypeScript, Vite (with `React.lazy()` code splitting), Tailwind CSS, Recharts, Lucide React, Vitest, React Testing Library.

---

## Installation (Windows PowerShell)

```powershell
# 1. Clone the repository
git clone https://github.com/<your-username>/tracelens-ai.git
cd tracelens-ai

# 2. Backend virtual environment & dependencies
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# 3. Frontend dependencies
cd ..\frontend
npm install

# 4. Environment configuration (optional for Groq)
cd ..
Copy-Item .env.example .env
```

The SQLite database (`backend/data/tracelens.db`) and **3 reproducible demo scenarios** + **8 internal troubleshooting guides** initialize automatically on first backend startup.

---

## Configuration (`.env`)

```env
LLM_PROVIDER=groq
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-120b
```

- `GROQ_API_KEY` is read **exclusively on the backend** and is never returned in API responses or bundled into the frontend.
- Verify which models are active on your Groq account via **Settings → Test Groq Connection** (calls `GET /api/llm/status?verify=true`).
- **Running without Groq:** Leave `GROQ_API_KEY=` blank. TraceLens AI runs cleanly in **Deterministic Fallback** mode using real anomalies, correlations, and TF-IDF runbooks.

---

## Running Locally

Start both servers in separate PowerShell terminals:

```powershell
# Terminal 1 — Backend (http://127.0.0.1:8000)
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2 — Frontend (http://127.0.0.1:5173)
cd frontend
npm run dev
```

Open **http://127.0.0.1:5173** in your browser. Interactive OpenAPI docs are available at **http://127.0.0.1:8000/docs**.

---

## Usage Guide

1. **Overview:** Inspect live KPIs, log volume over time, incident severity, anomaly types, service impact, and the 3 interactive demo scenarios.
2. **Load / Reset Demos:** Use **Reset Demo Data** (confirmed dialog) on Overview or Settings to restore the clean 3 synthetic scenarios.
3. **Log Explorer:** Upload custom `.log`/`.txt`/`.csv`/`.json` files, search/filter/sort records, and click any `EV-...` ID to inspect raw content and parsed metadata.
4. **Incidents & Investigation:** Open any incident to browse **RCA Report**, **Timeline**, **Anomalies**, **Correlations**, **Evidence**, **Knowledge**, and **AI Chat**. Click **Investigate** / **Re-run RCA** to run Groq analysis.
5. **Knowledge Base:** Search or upload internal markdown/text/JSON troubleshooting guides used by TF-IDF RAG.
6. **Settings:** Verify live Groq model availability, inspect backend/DB status, and manage demo resets.

---

## Main API Endpoints

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Backend, SQLite, record counts, and safe LLM config summary |
| `GET` | `/api/llm/status?verify=false` | Groq provider status; live model verification when `verify=true` |
| `POST` | `/api/logs/upload` | Validate, parse, detect anomalies, persist, and correlate logs |
| `GET` | `/api/logs` | Paginated search, filter, and sort over parsed/malformed logs |
| `GET` / `DELETE` | `/api/logs/files` / `/{id}` | Manage ingested source files |
| `POST` | `/api/logs/demo/reset` | Restore the 3 reproducible demo scenarios and 8 runbooks |
| `GET` | `/api/analytics/overview` | Real SQLite-backed metrics and chart series |
| `GET` / `PATCH` | `/api/incidents` / `/{id}` | List/filter incidents and update status/severity |
| `GET` | `/api/incidents/{id}` | Incident detail with linked evidence and TF-IDF runbooks |
| `POST` / `GET` | `/api/incidents/{id}/analyze` / `/analysis` | Run (or fetch persisted) structured RCA |
| `GET` | `/api/incidents/{id}/anomalies` | Pattern-level anomaly findings (`ANM-...`) |
| `GET` | `/api/incidents/{id}/correlations` | Explainable correlation chains (`COR-...`) |
| `GET` / `POST` | `/api/incidents/{id}/chat` | Per-incident persisted investigation chat |
| `GET` / `POST` / `DELETE` | `/api/knowledge` | Search (TF-IDF), upload, read, or delete runbooks |

---

## Testing

```powershell
# Backend tests (34 tests)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend tests (12 tests) & production build
cd frontend
npm test
npm run build
```

---

## Documentation

- [Architecture & Data Flow](docs/ARCHITECTURE.md)
- [5–7 Minute Internship Demo Guide](docs/DEMO_GUIDE.md)
- [Technical Interview Preparation (21 Q&As)](docs/TECHNICAL_INTERVIEW_PREP.md)
- [Sample Log Scenarios](sample_logs/README.md)

---

## Honest Limitations

- **Heuristic anomaly detection:** Uses static thresholds (sliding window bursts, signature repetition, error ratios) rather than adaptive ML baselines.
- **Correlation ≠ causation:** Temporal proximity and shared dependency edges indicate plausible propagation, not proven causality without distributed trace spans.
- **TF-IDF retrieval:** Lexical matching excels at exact error tokens (`HikariPool`, `504`, `InvalidSignatureError`) but does not capture semantic synonyms like dense embeddings.
- **LLM reliability & rate limits:** Outputs are validated by Pydantic and Evidence ID checks, but Groq free-tier TPM limits can trigger retries or deterministic fallback.
- **Synthetic demo data:** Built-in scenarios are reproducible synthetic logs designed for demonstration rather than live production streams.
- **No automated remediation:** Recommendations are read-only; TraceLens AI never executes LLM-generated commands.

## License

Released under the [MIT License](LICENSE).
