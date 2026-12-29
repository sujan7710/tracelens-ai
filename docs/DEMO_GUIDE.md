# TraceLens AI — Internship Demonstration Guide (5–7 Minutes)

## Quick Introductions

### 30-Second Pitch
> "TraceLens AI is an intelligent application log analysis and root cause investigation platform. Instead of manually grepping thousands of raw log lines during an outage, engineers upload logs in `.log`, `.txt`, `.csv`, or JSON format. TraceLens AI parses and assigns stable Evidence IDs, detects pattern-level anomalies, correlates cross-service failure chains, retrieves relevant troubleshooting guides via TF-IDF RAG, and generates structured, evidence-verified Root Cause Analysis using Groq LLM — with a deterministic fallback whenever the API is unavailable."

### 2-Minute Overview
> "When a production service degrades, engineers lose critical minutes searching noisy logs across multiple services to connect symptoms to causes. I built TraceLens AI using React, TypeScript, FastAPI, SQLite, and Groq. First, logs pass through a validation and normalization pipeline that extracts timestamps, levels, services, trace IDs, and multi-line stack traces while preserving malformed lines and assigning deterministic SHA-256 Evidence IDs (`EV-...`). Next, a pattern-based anomaly detector flags real bursts, repeated exceptions, and service degradation — intentionally avoiding false positives on isolated single errors. An event correlator then links events via shared correlation IDs, escalation sequences, and service dependencies while explicitly separating observed facts from inferred relationships. Finally, a chunked TF-IDF retriever supplies relevant troubleshooting runbooks to Groq (`openai/gpt-oss-120b`), whose JSON output is validated by Pydantic and checked so any hallucinated Evidence ID is stripped before persisting and displaying. Everything works locally with a transparent deterministic fallback when Groq is offline."

---

## 7-Minute Live Demo Script

### Minute 1 — Overview Dashboard (Problem & Context)
1. Open **http://127.0.0.1:5173** on the **Overview** page.
2. Point out the 6 live KPI cards (`175` logs, `3` incidents, `3` critical, `23` pattern anomalies, `3` affected services, `Groq Ready`) and the 4 Recharts visualizations.
3. **Say:** *"Every number on this screen comes straight from SQLite via FastAPI — nothing is hardcoded. Notice the header shows Backend Online and Groq Ready, and loading this dashboard makes zero LLM calls to avoid unnecessary API usage."*

### Minute 2 — Log Explorer & Multi-Format Ingestion
1. Navigate to **Log Explorer**.
2. Show the source files button (`.log`, `.json`, `.csv` — three different formats ingested through one parser).
3. Filter by `ERROR`, search `HikariPool`, and click any `EV-...` ID to open the **Evidence Modal**.
4. **Say:** *"Each parsed record keeps its original raw line, extracted exception trace, correlation ID, and a deterministic `EV-` Evidence ID. Malformed lines aren't silently dropped — they're preserved for inspection."*

### Minute 3 — Pattern Anomaly Detection & Correlation
1. Open **Incidents** → select **Database Connection Failure in order-service**.
2. Click the **Anomalies** tab, then the **Correlations** tab.
3. **Say:** *"Notice TraceLens AI doesn't mark every error log as an anomaly — isolated errors like an optional coupon parse failure are ignored. Instead it detects error bursts, repeated exceptions, and service degradation. In Correlations, we explicitly separate **Observed Facts** (shared `correlation_id`) from **Inferred Relationships**, because temporal proximity does not prove causation."*

### Minute 4 — Groq Structured RCA & Evidence Validation
1. Switch to the **RCA Report** tab.
2. Show the `GROQ LLM` badge + `openai/gpt-oss-120b`, Executive Summary, Probable Root Causes with qualitative confidence bars, Recommended Remediation, Preventive Measures, and `verified evidence IDs` count (`0 unverified stripped`).
3. Click an `EV-...` citation chip inside a root cause to open the exact underlying log record.
4. **Say:** *"The backend sends a compact, bounded context to Groq with a hardened prompt treating logs as untrusted data. Every returned Evidence ID is validated against SQLite — hallucinated IDs are stripped automatically."*

### Minute 5 — Knowledge Base & TF-IDF RAG
1. Click the **Knowledge** tab on the incident, then briefly open the **Knowledge Base** sidebar page.
2. Search `hikari` to show the PostgreSQL runbook ranking at the top.
3. **Say:** *"Rather than adding a heavy external vector database for a compact project, I implemented chunked TF-IDF cosine similarity in pure Python. We clearly label the score as lexical relevance, not a probability."*

### Minute 6 — Contextual Incident AI Chat
1. Return to **Incidents** → open the **AI Chat** tab.
2. Click a suggested prompt like *"What happened before this failure?"* or type *"Which services were affected and which logs prove it?"*.
3. Click a cited `EV-...` chip in the assistant's reply.
4. **Say:** *"Chat history is persisted in SQLite and strictly isolated per incident, so context from a database outage never leaks into an auth incident."*

### Minute 7 — Architecture, Settings & Fallback
1. Open **Settings**. Show `Backend Online`, `Database healthy`, `GROQ_MODEL=openai/gpt-oss-120b`, and click **Test Groq Connection** if needed (never exposes the API key).
2. **Say:** *"If the Groq key is removed, rate-limited, or times out, TraceLens AI seamlessly switches to a deterministic rule-based fallback and labels the badge clearly so the user always knows whether output came from an LLM or deterministic analysis."*

---

## Common Reviewer Questions & Short Answers

- **Q: Is the confidence score statistically calibrated?**  
  A: No — it's a qualitative LLM estimate (or rule heuristic in fallback mode), explicitly labeled in both the API schema and UI.
- **Q: Why didn't you use a vector DB like Pinecone/Chroma?**  
  A: For a compact single-node app with ~8–50 runbooks, pure-Python chunked TF-IDF is fast, zero-cost, transparent, deterministic, and easy to unit-test. The retriever interface is isolated so embeddings can be swapped in later.
- **Q: Does TraceLens AI automatically fix production issues?**  
  A: No. It provides evidence-backed recommendations only and never executes LLM-generated commands.
