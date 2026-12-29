import { useState } from "react";
import {
  CheckCircle2,
  Cpu,
  Database,
  Loader2,
  RefreshCw,
  RotateCcw,
  Server,
  ShieldCheck,
  TriangleAlert,
} from "lucide-react";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { ErrorBanner } from "../components/FeedbackStates";
import { PageHeader } from "../components/PageHeader";
import type { HealthResponse, LLMStatusResponse } from "../types";
import { formatTimestamp } from "../utils/format";

interface SettingsPageProps {
  health: HealthResponse | null;
  llmStatus: LLMStatusResponse | null;
  onRefreshStatus: (verifyLLM?: boolean) => Promise<void>;
  onResetDemos: () => Promise<void>;
  onNotify: (tone: "success" | "error", text: string) => void;
}

const ENV_TEMPLATE = `# Place in tracelens-ai/.env (backend only — never commit)
LLM_PROVIDER=groq
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-120b`;

export function SettingsPage({
  health,
  llmStatus,
  onRefreshStatus,
  onResetDemos,
  onNotify,
}: SettingsPageProps) {
  const [testing, setTesting] = useState(false);
  const [lastTestedAt, setLastTestedAt] = useState<string | null>(null);
  const [testError, setTestError] = useState<string | null>(null);
  const [confirmResetOpen, setConfirmResetOpen] = useState(false);
  const [resetting, setResetting] = useState(false);

  const handleTestGroq = async () => {
    setTesting(true);
    setTestError(null);
    try {
      await onRefreshStatus(true);
      setLastTestedAt(new Date().toISOString());
      onNotify("success", "Groq provider verification completed.");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to verify Groq provider.";
      setTestError(msg);
      onNotify("error", msg);
    } finally {
      setTesting(false);
    }
  };

  const handleConfirmReset = async () => {
    setResetting(true);
    try {
      await onResetDemos();
      setConfirmResetOpen(false);
    } finally {
      setResetting(false);
    }
  };

  const backendOk = health?.status === "ok";
  const groqConfigured = llmStatus?.api_key_status === "configured";
  const groqReady = llmStatus?.mode === "groq" && llmStatus?.available;

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb="Settings"
        title="Settings & Diagnostics"
        subtitle="Verify Groq LLM connectivity, inspect backend health, and manage reproducible demo datasets."
        actions={
          <button
            onClick={() => onRefreshStatus(false)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-surface-borderStrong bg-surface-card px-3.5 py-2 text-xs font-medium text-slate-200 hover:bg-surface-elevated"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh Status
          </button>
        }
      />

      {testError && <ErrorBanner message={testError} />}

      <div className="grid gap-5 lg:grid-cols-2">
        {/* AI Provider */}
        <div className="panel-card space-y-4 p-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-surface-border pb-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-indigo-500/30 bg-indigo-500/10 text-indigo-300">
                <Cpu className="h-4 w-4" />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-slate-100">AI Provider (Groq)</h2>
                <p className="text-xs text-slate-400">API key stays strictly on the backend</p>
              </div>
            </div>
            <button
              onClick={handleTestGroq}
              disabled={testing}
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-400/40 bg-indigo-500/20 px-3 py-1.5 text-xs font-semibold text-indigo-100 hover:bg-indigo-500/30 disabled:opacity-50"
            >
              {testing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
              Test Groq Connection
            </button>
          </div>

          <dl className="grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-lg border border-surface-border bg-surface-base/70 p-3">
              <dt className="text-slate-400">Provider</dt>
              <dd className="mt-1 font-mono font-semibold uppercase text-slate-100">
                {llmStatus?.provider || "groq"}
              </dd>
            </div>
            <div className="rounded-lg border border-surface-border bg-surface-base/70 p-3">
              <dt className="text-slate-400">Connection Status</dt>
              <dd
                className={`mt-1 inline-flex items-center gap-1.5 font-semibold ${
                  groqReady ? "text-emerald-300" : "text-amber-300"
                }`}
              >
                {groqReady ? (
                  <>
                    <CheckCircle2 className="h-3.5 w-3.5" /> Connected
                  </>
                ) : (
                  <>
                    <TriangleAlert className="h-3.5 w-3.5" /> {groqConfigured ? "Fallback active" : "Not configured"}
                  </>
                )}
              </dd>
            </div>
            <div className="rounded-lg border border-surface-border bg-surface-base/70 p-3">
              <dt className="text-slate-400">Verification</dt>
              <dd className="mt-1 font-medium text-slate-200">
                {llmStatus?.verified
                  ? llmStatus.model_found
                    ? "Verified (model available)"
                    : "Verified (issue detected)"
                  : "Not verified yet"}
              </dd>
            </div>
            <div className="rounded-lg border border-surface-border bg-surface-base/70 p-3">
              <dt className="text-slate-400">Last Checked</dt>
              <dd className="mt-1 font-mono text-slate-200">
                {lastTestedAt ? formatTimestamp(lastTestedAt, false) : "—"}
              </dd>
            </div>
            <div className="col-span-2 rounded-lg border border-surface-border bg-surface-base/70 p-3">
              <dt className="text-slate-400">Configured Model</dt>
              <dd className="mt-1 font-mono font-semibold text-indigo-300">
                {llmStatus?.model || "—"}
              </dd>
            </div>
            <div className="col-span-2 rounded-lg border border-surface-border bg-surface-base/70 p-3">
              <dt className="text-slate-400">Details</dt>
              <dd className="mt-1 leading-relaxed text-slate-200">
                {llmStatus?.message || "Checking provider status..."}
              </dd>
            </div>
          </dl>

          {llmStatus && llmStatus.available_models_sample.length > 0 && (
            <div className="text-xs">
              <p className="mb-1.5 text-slate-400">Sample available account models:</p>
              <div className="flex flex-wrap gap-1.5">
                {llmStatus.available_models_sample.map((m) => (
                  <span
                    key={m}
                    className="rounded border border-surface-borderStrong bg-surface-base px-2 py-0.5 font-mono text-[10px] text-slate-300"
                  >
                    {m}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Application Section */}
        <div className="panel-card space-y-4 p-5">
          <div className="flex items-center justify-between border-b border-surface-border pb-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
                <Server className="h-4 w-4" />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-slate-100">Application & Database</h2>
                <p className="text-xs text-slate-400">FastAPI + SQLite runtime status</p>
              </div>
            </div>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${
                backendOk
                  ? "border-emerald-500/35 bg-emerald-500/10 text-emerald-300"
                  : "border-red-500/35 bg-red-500/10 text-red-300"
              }`}
            >
              <span className={`h-1.5 w-1.5 rounded-full ${backendOk ? "bg-emerald-400" : "bg-red-400"}`} />
              {backendOk ? "Online" : "Offline"}
            </span>
          </div>

          <dl className="grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-lg border border-surface-border bg-surface-base/70 p-3">
              <dt className="text-slate-400">Application</dt>
              <dd className="mt-1 font-semibold text-slate-100">{health?.service || "TraceLens AI"}</dd>
            </div>
            <div className="rounded-lg border border-surface-border bg-surface-base/70 p-3">
              <dt className="text-slate-400">Version</dt>
              <dd className="mt-1 font-mono font-semibold text-slate-100">{health?.version || "—"}</dd>
            </div>
            <div className="rounded-lg border border-surface-border bg-surface-base/70 p-3">
              <dt className="text-slate-400">Database</dt>
              <dd className="mt-1 inline-flex items-center gap-1.5 font-mono font-semibold capitalize text-emerald-300">
                <Database className="h-3.5 w-3.5" />
                {health?.database || "unknown"}
              </dd>
            </div>
            <div className="rounded-lg border border-surface-border bg-surface-base/70 p-3">
              <dt className="text-slate-400">Upload Limit</dt>
              <dd className="mt-1 font-mono font-semibold text-slate-100">
                {health?.max_upload_size_mb ?? 10} MB
              </dd>
            </div>
            <div className="rounded-lg border border-surface-border bg-surface-base/70 p-3">
              <dt className="text-slate-400">Stored Log Records</dt>
              <dd className="mt-1 font-mono font-semibold text-slate-100">{health?.counts.logs ?? 0}</dd>
            </div>
            <div className="rounded-lg border border-surface-border bg-surface-base/70 p-3">
              <dt className="text-slate-400">Knowledge Docs</dt>
              <dd className="mt-1 font-mono font-semibold text-slate-100">
                {health?.counts.knowledge_docs ?? 0}
              </dd>
            </div>
          </dl>

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-amber-500/25 bg-amber-500/5 p-3.5">
            <div>
              <p className="text-xs font-semibold text-amber-200">Reset Demo Datasets</p>
              <p className="mt-0.5 text-[11px] text-slate-400">
                Restores the 3 reproducible scenarios and 8 seeded troubleshooting guides.
              </p>
            </div>
            <button
              onClick={() => setConfirmResetOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-amber-500/35 bg-amber-500/15 px-3 py-1.5 text-xs font-semibold text-amber-100 hover:bg-amber-500/25"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset Demos
            </button>
          </div>
        </div>
      </div>

      {/* Security & Setup */}
      <div className="panel-card space-y-3 p-5">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-100">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          Backend-Only Groq Configuration
        </div>
        <p className="text-xs leading-relaxed text-slate-400">
          TraceLens AI never exposes <code className="font-mono text-indigo-300">GROQ_API_KEY</code> to browser bundles or API responses. Configure it in <code className="font-mono text-indigo-300">tracelens-ai/.env</code> and restart the backend after editing.
        </p>
        <pre className="overflow-x-auto rounded-lg border border-surface-border bg-surface-base p-3.5 font-mono text-[11px] text-indigo-200">
          {ENV_TEMPLATE}
        </pre>
      </div>

      <ConfirmDialog
        open={confirmResetOpen}
        title="Reset Demo Datasets?"
        description="This replaces all ingested log files, incidents, saved RCA reports, and chat histories with the three clean synthetic demo scenarios and eight internal runbooks."
        confirmLabel="Reset Demo Data"
        tone="warning"
        loading={resetting}
        onConfirm={handleConfirmReset}
        onCancel={() => setConfirmResetOpen(false)}
      />
    </div>
  );
}
