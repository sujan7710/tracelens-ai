# TraceLens AI — Milestone 5B: Vercel + Render Free Deployment Preparation Report

**Status:** **PREPARED & VERIFIED LOCALLY — AWAITING REVIEW BEFORE DEPLOYMENT**  
**Target Stack:** Vercel Hobby (Free) + Render Free Web Service + External Groq API (**₹0/month**)  
**Suggested Public URLs (with `sujan`):**
- Frontend: `https://tracelens-ai-sujan.vercel.app`
- Backend: `https://tracelens-ai-sujan-api.onrender.com`

**Actions NOT Performed (Per Stop Condition):**
- No Vercel or Render services were created.
- No deployment was triggered.
- No Git commit or push was executed.
- No GitHub visibility, CAREEROS, or AWS resources were touched.

---

## 1. Files Created or Modified

### Created
- [`render.yaml`](../render.yaml) — Render Free Web Service Blueprint running from repo root so `sample_logs/` is always available.
- [`frontend/vercel.json`](../frontend/vercel.json) — Vite SPA rewrite fallback (supports refreshes & direct `?page=&incident=&tab=` links) and security headers.
- [`frontend/.env.example`](../frontend/.env.example) — Documents `VITE_API_BASE_URL` with zero secrets or hardcoded URLs.
- [`backend/app/core/rate_limit.py`](../backend/app/core/rate_limit.py) — Thread-safe, zero-dependency per-IP sliding-window rate limiter supporting `X-Forwarded-For`.
- [`backend/tests/test_deployment_safety.py`](../backend/tests/test_deployment_safety.py) — Tests security headers, CORS restrictions, destructive endpoint guards, rate limiting, and idempotent demo seeding.
- [`docs/MILESTONE_5B_DEPLOYMENT_PREPARATION.md`](MILESTONE_5B_DEPLOYMENT_PREPARATION.md) — This report.

### Modified
- [`backend/app/core/config.py`](../backend/app/core/config.py) — Updated default `groq_model` to `openai/gpt-oss-120b`; added `ephemeral_storage`, `demo_protect_destructive`, `demo_admin_token`, `rate_limit_ai_per_minute`, and `rate_limit_write_per_minute` (safe local defaults preserved).
- [`backend/app/core/security.py`](../backend/app/core/security.py) — Added `require_destructive_access()` using constant-time `hmac.compare_digest`.
- [`backend/app/schemas/common.py`](../backend/app/schemas/common.py) & [`backend/app/api/health.py`](../backend/app/api/health.py) — Exposed `ephemeral_storage` and `demo_protect_destructive` booleans (never exposes admin token or Groq key).
- [`backend/app/main.py`](../backend/app/main.py) — Added safe startup summary logging (no secrets), tightened CORS methods/headers (disables `allow_credentials` if `*` is ever used), added security response headers, and added a safe global `500` exception handler (never leaks tracebacks or filesystem paths).
- [`backend/app/api/logs.py`](../backend/app/api/logs.py), [`backend/app/api/knowledge.py`](../backend/app/api/knowledge.py), [`backend/app/api/incidents.py`](../backend/app/api/incidents.py), [`backend/app/api/llm.py`](../backend/app/api/llm.py) — Wired `require_destructive_access` on delete/reset endpoints, per-IP rate limiting on AI/upload/reset endpoints, and prevented anonymous `force=true` RCA spam in public demo mode.
- [`.env.example`](../.env.example) — Documented new optional deployment safeguard variables.
- [`frontend/src/types/index.ts`](../frontend/src/types/index.ts) & [`frontend/src/App.tsx`](../frontend/src/App.tsx) — Added optional `ephemeral_storage` handling displaying a dismissible Free Demo notice banner **only** when `ephemeral_storage=true` (hidden locally).
- [`README.md`](../README.md) — Added complete Vercel + Render Free deployment guide with `sujan` URLs and free-tier caveats.

---

## 2. Render Configuration (`render.yaml`)

- **Service Name:** `tracelens-ai-sujan-api` → `https://tracelens-ai-sujan-api.onrender.com`
- **Plan:** `free` (zero paid disks or databases)
- **Runtime:** Python `3.12.0`
- **Root Directory:** *(repo root — guarantees `sample_logs/` resolves cleanly)*
- **Build Command:** `pip install --no-cache-dir -r backend/requirements.txt`
- **Start Command:** `uvicorn --app-dir backend app.main:app --host 0.0.0.0 --port $PORT --workers 1`
- **Health Check Path:** `/api/health`
- **Reload:** Disabled in production (`--workers 1`, no `--reload`)

---

## 3. Vercel Configuration (`frontend/vercel.json`)

- **Project Name:** `tracelens-ai-sujan` → `https://tracelens-ai-sujan.vercel.app`
- **Root Directory:** `frontend`
- **Framework:** `vite`
- **Build Command:** `npm run build`
- **Output Directory:** `dist`
- **SPA Rewrite:** All non-asset paths rewrite to `/index.html` so browser refreshes and deep links work cleanly.
- **Security Headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`.

---

## 4. Required Environment Variables

### Render Backend (Dashboard)
| Variable | Value / Guidance | Secret? |
| :--- | :--- | :--- |
| `PYTHON_VERSION` | `3.12.0` | No |
| `APP_ENV` | `production` | No |
| `LLM_PROVIDER` | `groq` | No |
| `GROQ_API_KEY` | Paste in Render Dashboard (`sync: false`) | **YES** |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | No |
| `GROQ_TIMEOUT_SECONDS` | `25` | No |
| `DATABASE_URL` | `sqlite:////tmp/tracelens/tracelens.db` | No |
| `EPHEMERAL_STORAGE` | `true` | No |
| `AUTO_SEED_DEMO_DATA` | `true` | No |
| `MAX_UPLOAD_SIZE_MB` | `5` | No |
| `MAX_LOG_ENTRIES_PER_FILE` | `5000` | No |
| `DEMO_PROTECT_DESTRUCTIVE` | `true` | No |
| `DEMO_ADMIN_TOKEN` | Optional strong random token (`sync: false`). If blank, delete/reset endpoints return `403`. | **YES** |
| `RATE_LIMIT_AI_PER_MINUTE` | `8` | No |
| `RATE_LIMIT_WRITE_PER_MINUTE` | `10` | No |
| `CORS_ORIGINS` | `https://tracelens-ai-sujan.vercel.app` *(exact origin, no trailing slash)* | No |

### Vercel Frontend (Dashboard)
| Variable | Value | Secret? |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | `https://tracelens-ai-sujan-api.onrender.com` *(no trailing slash)* | No |

*(Never set `GROQ_API_KEY` or `DEMO_ADMIN_TOKEN` in Vercel.)*

---

## 5. Database & Ephemeral Storage Strategy

- **Local Development:** Unchanged — uses `backend/data/tracelens.db` (`EPHEMERAL_STORAGE=false`).
- **Render Free:** Uses `sqlite:////tmp/tracelens/tracelens.db` (`EPHEMERAL_STORAGE=true`). No paid persistent disk is attached.
- **Startup Safety:** On boot, `init_db()` creates missing parent dirs and tables safely; `seed_demo_data_if_empty()` runs **idempotently** (skips existing seeded runbooks and skips seeding scenarios if `log_files` is non-empty — never duplicates incidents or erases a populated DB).
- **Honest User Notice:** When `health.ephemeral_storage === true`, the React UI renders a dismissible amber banner explaining that uploads, saved RCA history, and chat threads are temporary and may reset after restarts/sleep/redeploys.

---

## 6. Public Demo Security Measures

- **Protected Destructive Endpoints:** When `DEMO_PROTECT_DESTRUCTIVE=true`, `DELETE /api/logs/files/{id}`, `DELETE /api/knowledge/{id}`, and `POST /api/logs/demo/reset` require `X-Demo-Admin-Token` (constant-time compare) or return `403 Forbidden` if no token is configured.
- **Groq Quota Protection:** Per-IP sliding-window rate limits (`8/min` AI, `10/min` write) and disabling anonymous `force=true` RCA re-runs when `DEMO_PROTECT_DESTRUCTIVE=true`.
- **Upload Safety:** Stricter public caps (`5 MB`, `5,000` entries), existing extension allow-list, binary null-byte check, path-traversal filename sanitization, and control-byte stripping.
- **Error Hygiene:** Global FastAPI exception handler returns generic `{"detail": "Internal server error."}` without exposing tracebacks, paths, or secrets.
- **HTTP Headers & CORS:** Security headers on both Render and Vercel; strict origin allow-list via `CORS_ORIGINS`.

---

## 7. Test & Verification Results

- **Backend pytest** (`.\.venv\Scripts\python.exe -m pytest -v`): **39 passed, 0 failed** (2.14s) — includes 5 new deployment safety tests (security headers, CORS allow/deny, `DEMO_PROTECT_DESTRUCTIVE` + `X-Demo-Admin-Token`, `429` sliding-window rate limiter, and idempotent demo seeding).
- **Render Production Startup Smoke Test** (`uvicorn --app-dir backend app.main:app --host 0.0.0.0 --port 8019 --workers 1` with temp SQLite DB, `EPHEMERAL_STORAGE=true`, `DEMO_PROTECT_DESTRUCTIVE=true`, `APP_ENV=production`):
  - Clean startup log without exposing secrets (`groq_configured=True`)
  - Auto-seeded `3 log files, 8 knowledge docs` (`logs=175, incidents=3`)
  - `GET /api/health` → `200 OK` (`ephemeral_storage=True`, `demo_protect_destructive=True`)
  - `POST /api/logs/demo/reset` → **`403 Forbidden`** (protected as expected)
- **Frontend Vitest** (`npm test`): **7 test files passed, 12 tests passed, 0 failed** (5.92s).
- **Frontend Production Build** (`VITE_API_BASE_URL=https://tracelens-ai-sujan-api.onrender.com npm run build`): **0 TypeScript errors** (`index.js`: **35.67 kB** gzip **10.53 kB**).
- **Bundle URL Verification:**
  - `PASS: Zero hardcoded localhost API URLs in frontend/dist.`
  - `VITE_API_BASE_URL embedded cleanly: True`

---

## 8. Exact Deployment Dashboard Instructions (When Approved)

1. Review the local diff and approve pushing these Milestone 5B files to `https://github.com/sujan7710/tracelens-ai`.
2. In **Render**: create a Free Web Service from `sujan7710/tracelens-ai` (or Blueprint using `render.yaml`), name it **`tracelens-ai-sujan-api`**, enter `GROQ_API_KEY`, optional `DEMO_ADMIN_TOKEN`, and `CORS_ORIGINS=https://tracelens-ai-sujan.vercel.app`.
3. In **Vercel**: import `sujan7710/tracelens-ai`, set project name **`tracelens-ai-sujan`**, Root Directory **`frontend`**, env var `VITE_API_BASE_URL=https://tracelens-ai-sujan-api.onrender.com`, and deploy.
4. Confirm exact Vercel URL matches `CORS_ORIGINS` on Render (update Render env var if Vercel assigns a different suffix).
5. Verify live: `/api/health`, `/api/llm/status?verify=true` (Settings → Test Groq Connection), Incidents RCA, AI Chat, Log Upload, and ephemeral-storage notice banner.

---

## 9. Remaining Manual Steps

- Push Milestone 5B changes to GitHub after your review/approval.
- Create the Render Free Web Service and paste `GROQ_API_KEY` in the Render dashboard.
- Create the Vercel Hobby project and set `VITE_API_BASE_URL`.
- Verify live CORS and first wake-up behavior.

---

## 10. Known Limitations

- **Render Free cold start:** ~50–60s wake-up after 15 minutes of inactivity.
- **Ephemeral filesystem:** SQLite and uploaded files in `/tmp` reset on sleep/restart/redeploy (auto-seeded demo data restores automatically).
- **In-memory rate limiter:** Effective for `--workers 1`; resets on restart (not shared across multi-node clusters).
- **Groq free-tier limits:** Back-to-back calls may trigger `429` retries or automatic deterministic fallback.
- **Recharts vendor chunk:** Isolated 571.57 kB chunk (gzip 161 kB); initial app entry stays ~35 kB.
