# TraceLens AI — Intelligent Log Analysis & Root Cause Investigation Platform

**Understand incidents. Find root causes. Resolve faster.**

TraceLens AI is a full-stack observability and AI-assisted root cause analysis platform built with **React**, **TypeScript**, **FastAPI**, **SQLite**, **chunked TF-IDF RAG**, and **Groq LLM (`openai/gpt-oss-120b`)** — deployed live for **₹0/month** on **Vercel Hobby** and **Render Free**.

### Live Links

| Resource | URL |
| :--- | :--- |
| **Live Frontend (Vercel)** | **https://tracelens-ai-sujan.vercel.app** |
| **Live Backend API (Render)** | **https://tracelens-ai-sujan-api.onrender.com** |
| **API Documentation (Swagger)** | **https://tracelens-ai-sujan-api.onrender.com/docs** |
| **GitHub Repository** | **https://github.com/sujan7710/tracelens-ai** |

> *Note: Render Free spins down after ~15 minutes of inactivity. The first request after idle sleep may take ~50–60 seconds to wake up.*

![TraceLens AI Overview Dashboard](docs/screenshots/01_overview_desktop.png)

---

## Project Overview

When an application fails in production, developers and SRE teams waste critical time manually searching thousands of unstructured logs across multiple services to connect symptoms to root causes. Naive alert tools flag every `ERROR` line equally, burying real outages under noise.

**TraceLens AI** automates the investigation workflow from raw log ingestion to structured, evidence-grounded Root Cause Analysis (RCA) — turning noisy multi-format logs into explainable incident timelines, verified `EV-...` citations, matched troubleshooting runbooks, and actionable remediation steps.

---

## Key Features

- **Intelligent Log Ingestion & Parsing:** Supports `.log`, `.txt`, `.csv`, `.json`, and `.jsonl` with extension/size/binary validation, multi-line stack-trace folding, level/timestamp normalization, and preserved malformed lines.
- **SHA-256 Duplicate Detection:** Rejects re-uploads of identical files (`HTTP 409 Conflict`) and derives stable deterministic `EV-<12-hex>` Evidence IDs for every parsed record.
- **Pattern-Level Anomaly Detection:** Detects `error_burst`, `repeated_exception`, `service_degradation`, and `critical_outage` findings (`ANM-...`) while ignoring isolated benign errors.
- **Explainable Event Correlation:** Links related events (`COR-...`) via shared `correlation_id`, escalation sequences (`WARNING → ERROR → CRITICAL`), repeated cross-service signatures, and dependency topology — explicitly separating **observed facts** from **inferred relationships**.
- **Chunked TF-IDF Retrieval (RAG):** Pure-Python smoothed TF-IDF retriever indexing 8 internal troubleshooting guides (plus user uploads) to return focused excerpts with lexical relevance scores.
- **AI-Powered Root Cause Analysis:** Uses Groq (`openai/gpt-oss-120b`) with hardened prompts, bounded context payloads, Pydantic v2 validation, and automatic stripping of unknown/hallucinated Evidence IDs.
- **Evidence-Grounded Recommendations & Chat:** Displays probable root causes with qualitative confidence estimates, remediation actions, preventive measures, clickable `EV-...` log modals, and a per-incident conversational assistant.
- **Deterministic Fallback:** Seamlessly degrades to rule-based analysis when Groq is missing, rate-limited (`429`), timed out, or returns malformed JSON — always clearly badged as `GROQ LLM` vs `DETERMINISTIC FALLBACK`.
- **Interactive Monitoring Dashboard:** Dark-mode React observability UI with 6 live KPI cards, 4 Recharts visualizations, collapsible sidebar, Log Explorer, Knowledge Base, and Settings diagnostics.

---

## Architecture

```mermaid
flowchart LR
    FE["React + TypeScript\n(Vercel Hobby)"]
    API["FastAPI Backend\n(Render Free)"]
    LP["Log Parser +\nSHA-256 Evidence IDs"]
    ANM["Pattern Anomaly\nDetector (ANM-...)"]
    COR["Event Correlator\n(COR-...)"]
    DB[("SQLite\n(/tmp on Render)")]
    RAG["Chunked TF-IDF\nRAG Retriever"]
    GROQ["Groq API\n(openai/gpt-oss-120b)"]
    FB["Deterministic\nFallback"]

    FE <-->|"HTTPS REST / CORS"| API
    API --> LP --> ANM --> COR --> DB
    API <--> DB
    API --> RAG --> DB
    API --> GROQ
    GROQ -. "Error / Offline" .-> FB
    GROQ -->|"Pydantic + EV-ID\nVerification"| DB
    FB --> DB
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for detailed sequence diagrams and database schema.

---

## Technology Stack

- **Frontend:** React 18, TypeScript, Vite (with `React.lazy()` code splitting), Tailwind CSS, Recharts, Lucide React, Vitest, React Testing Library.
- **Backend:** Python 3.12, FastAPI, Uvicorn, Pydantic v2, pydantic-settings, SQLAlchemy 2.0, Pandas, SQLite (WAL + Foreign Keys), Pytest, HTTPX.
- **AI & Retrieval:** Official `groq` Python SDK (`openai/gpt-oss-120b`), pure-Python chunked TF-IDF RAG.
- **Deployment:** Vercel Hobby (static frontend) + Render Free Web Service (FastAPI backend).

---

## Screenshots

| Overview Dashboard | Incidents & Groq RCA Report |
| :---: | :---: |
| ![Overview](docs/screenshots/01_overview_desktop.png) | ![Incidents RCA](docs/screenshots/02_incidents_rca.png) |

| Correlations (Observed vs Inferred) | Scoped Incident AI Chat |
| :---: | :---: |
| ![Correlations](docs/screenshots/04_incidents_correlations.png) | ![AI Chat](docs/screenshots/05_incidents_chat.png) |

| Log Explorer | Knowledge Base | Settings & Groq Diagnostics |
| :---: | :---: | :---: |
| ![Log Explorer](docs/screenshots/06_log_explorer.png) | ![Knowledge Base](docs/screenshots/07_knowledge_base.png) | ![Settings](docs/screenshots/08_settings.png) |

---

## Demo Instructions (Live App)

1. Open **https://tracelens-ai-sujan.vercel.app** *(allow ~50–60s on first load if Render Free was asleep)*.
2. On **Overview**, review the 6 live KPI cards, 4 charts, and the 3 reproducible demo scenarios:
   - **Database Connection Failure** (`order-service`, `.log`)
   - **Authentication Failure Spike** (`auth-service`, `.json`)
   - **API Timeout & Service Degradation** (`payment-service`, `.csv`)
3. Click **Investigate** on any scenario (or open **Incidents**).
4. Review **RCA Report**, **Timeline**, **Anomalies**, **Correlations**, **Evidence**, and **Knowledge** tabs.
5. Click any **`EV-...`** badge to open the **Evidence Modal** showing the real stored raw log record and metadata.
6. Switch to **AI Chat** to ask incident-scoped follow-up questions (*"What happened before this failure?"*, *"Which logs support this conclusion?"*).
7. Open **Log Explorer** to search, filter by severity/service/file, sort by timestamp, or upload a safe synthetic log file.
8. Open **Settings** to inspect backend/DB health and verify live Groq connectivity (`Test Groq Connection`).

---

## Security & Public Demo Safeguards

- **Server-side API key only:** `GROQ_API_KEY` is read strictly on the FastAPI backend via environment variables and never exposed to the frontend bundle or API responses.
- **Destructive endpoint protection:** On the public deployment (`DEMO_PROTECT_DESTRUCTIVE=true`), `DELETE /api/logs/files/{id}`, `DELETE /api/knowledge/{id}`, and `POST /api/logs/demo/reset` return `HTTP 403` unless a valid `X-Demo-Admin-Token` header is supplied.
- **Rate limiting:** Per-IP sliding-window rate limits protect AI endpoints (`8/min`) and upload/write endpoints (`10/min`).
- **Prompt-injection & XSS defense:** Logs and runbook excerpts are framed strictly as untrusted data; commands are never executed; Markdown renders safely without `dangerouslySetInnerHTML`.
- **Upload & HTTP hygiene:** Extension allow-list, size caps (`5 MB` in production), binary null-byte rejection, path-traversal filename sanitization, strict `CORS_ORIGINS`, safe generic `500` error handler, and security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`).

---

## Deployment Limitations (Free Tier — Honest Disclosure)

- **Cold starts:** Render Free Web Services sleep after ~15 minutes of inactivity; the first request after sleep takes ~50–60 seconds.
- **Ephemeral storage:** Render Free has no persistent disk. SQLite (`/tmp/tracelens/tracelens.db`), uploaded logs, saved RCA history, and chat threads may reset after restarts, sleep, or redeployments. The UI shows a clear hosted-demo notice, and the 3 demo scenarios + 8 runbooks re-seed idempotently on startup.
- **LLM rate limits & fallback:** Free-tier Groq TPM limits or occasional malformed JSON trigger automatic retry or clean deterministic fallback.
- **Heuristic intelligence:** Anomaly thresholds are static rules, correlation strength does not prove causation without distributed tracing spans, and TF-IDF is lexical rather than dense semantic search.
- **Synthetic demo data:** Built-in scenarios are reproducible synthetic logs for portfolio demonstration.

---

## Local Development Setup (Windows PowerShell)

```powershell
# 1. Clone the repository
git clone https://github.com/sujan7710/tracelens-ai.git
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
# Set GROQ_API_KEY in .env (or leave blank to run deterministic fallback)
```

Start both servers in separate terminals:

```powershell
# Terminal 1 — Backend (http://127.0.0.1:8000)
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2 — Frontend (http://127.0.0.1:5173)
cd frontend
npm run dev
```

---

## Testing

```powershell
# Backend (39 tests)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend (12 tests) & production build
cd frontend
npm test
npm run build
```

---

## Free Cloud Deployment Reference (Vercel + Render)

- **Render Blueprint:** [`render.yaml`](render.yaml) — Python `3.12.0`, `plan: free`, repo root context, `pip install --no-cache-dir -r backend/requirements.txt`, `uvicorn --app-dir backend app.main:app --host 0.0.0.0 --port $PORT --workers 1`, health check `/api/health`.
- **Vercel Config:** [`frontend/vercel.json`](frontend/vercel.json) — Root Directory `frontend`, Vite build (`npm run build` → `dist`), SPA rewrite fallback, security headers, `VITE_API_BASE_URL` env var only.
- Detailed step-by-step notes: [docs/MILESTONE_5B_DEPLOYMENT_PREPARATION.md](docs/MILESTONE_5B_DEPLOYMENT_PREPARATION.md).

---

## Additional Documentation

- [Architecture & Data Flow](docs/ARCHITECTURE.md)
- [5–7 Minute Internship Demo Guide](docs/DEMO_GUIDE.md)
- [Technical Interview Preparation](docs/TECHNICAL_INTERVIEW_PREP.md)
- [Sample Log Scenarios](sample_logs/README.md)

## License

Released under the [MIT License](LICENSE).
