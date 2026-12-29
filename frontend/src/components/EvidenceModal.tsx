import { useEffect, useState } from "react";
import { AlertCircle, Check, Copy, Loader2, Sparkles, X } from "lucide-react";
import { api } from "../services/api";
import type { LogEntryRead } from "../types";
import { formatTimestamp } from "../utils/format";
import { LevelBadge } from "./SeverityBadge";

interface EvidenceModalProps {
  evidenceId: string | null;
  onClose: () => void;
}

export function EvidenceModal({ evidenceId, onClose }: EvidenceModalProps) {
  const [entry, setEntry] = useState<LogEntryRead | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!evidenceId) {
      setEntry(null);
      setError(null);
      return;
    }

    let active = true;
    setLoading(true);
    setError(null);
    setEntry(null);

    api
      .getLogs({ q: evidenceId, page_size: 5 })
      .then((resp) => {
        if (!active) return;
        const exact = resp.items.find((item) => item.evidence_id === evidenceId);
        if (!exact) {
          setError(`No stored log record matches Evidence ID '${evidenceId}'.`);
        } else {
          setEntry(exact);
        }
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load evidence record.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [evidenceId]);

  if (!evidenceId) return null;

  const copyId = () => {
    navigator.clipboard?.writeText(evidenceId).catch(() => {});
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div
      className="fixed inset-0 z-[65] flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="evidence-modal-title"
      onClick={onClose}
    >
      <div
        className="panel-card w-full max-w-2xl overflow-hidden border-surface-borderStrong bg-surface-card"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-surface-border px-5 py-4">
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 id="evidence-modal-title" className="text-sm font-semibold text-slate-100">
              Evidence Record
            </h2>
            <button
              onClick={copyId}
              className="inline-flex items-center gap-1 rounded border border-indigo-400/35 bg-indigo-500/10 px-2 py-0.5 font-mono text-xs text-indigo-200 hover:bg-indigo-500/20"
            >
              {evidenceId}
              {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
            </button>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-surface-elevated hover:text-slate-200"
            aria-label="Close evidence viewer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="max-h-[75vh] space-y-4 overflow-y-auto p-5 text-xs">
          {loading && (
            <div className="flex items-center justify-center gap-2 py-10 text-slate-400">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-400" />
              Fetching actual stored log record from SQLite...
            </div>
          )}

          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-red-500/35 bg-red-500/10 p-3.5 text-red-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
              <span>{error}</span>
            </div>
          )}

          {entry && (
            <>
              <div className="flex flex-wrap items-center gap-2.5">
                <LevelBadge level={entry.level} />
                <span className="font-mono text-indigo-300">{entry.service}</span>
                <span className="text-slate-500">·</span>
                <span className="font-mono text-slate-400">
                  {entry.timestamp ? formatTimestamp(entry.timestamp) : entry.timestamp_raw || "unparsed"}
                </span>
                {entry.is_anomaly && (
                  <span className="inline-flex items-center gap-1 rounded border border-amber-500/35 bg-amber-500/10 px-2 py-0.5 text-[10px] font-medium text-amber-200">
                    <Sparkles className="h-3 w-3" />
                    Anomaly Signal
                  </span>
                )}
              </div>

              {entry.anomaly_reason && (
                <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-amber-200">
                  {entry.anomaly_reason}
                </div>
              )}

              <div>
                <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Parsed Message
                </p>
                <div className="rounded-lg border border-surface-border bg-surface-base p-3 font-mono text-xs leading-relaxed text-slate-100">
                  {entry.message}
                </div>
              </div>

              {entry.exception_details && (
                <div>
                  <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-red-300">
                    Exception Details
                  </p>
                  <pre className="overflow-x-auto rounded-lg border border-red-500/25 bg-red-950/25 p-3 font-mono text-[11px] leading-relaxed text-red-200">
                    {entry.exception_details}
                  </pre>
                </div>
              )}

              <dl className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                <div className="rounded-lg border border-surface-border bg-surface-base/70 p-2.5">
                  <dt className="text-[10px] uppercase tracking-wider text-slate-500">Correlation ID</dt>
                  <dd className="mt-1 truncate font-mono text-[11px] text-slate-200">
                    {entry.correlation_id || "—"}
                  </dd>
                </div>
                <div className="rounded-lg border border-surface-border bg-surface-base/70 p-2.5">
                  <dt className="text-[10px] uppercase tracking-wider text-slate-500">Source File</dt>
                  <dd className="mt-1 truncate font-mono text-[11px] text-slate-200">
                    {entry.filename || `File #${entry.log_file_id}`}
                  </dd>
                </div>
                <div className="rounded-lg border border-surface-border bg-surface-base/70 p-2.5">
                  <dt className="text-[10px] uppercase tracking-wider text-slate-500">Line</dt>
                  <dd className="mt-1 font-mono text-[11px] text-slate-200">{entry.line_number}</dd>
                </div>
                <div className="rounded-lg border border-surface-border bg-surface-base/70 p-2.5">
                  <dt className="text-[10px] uppercase tracking-wider text-slate-500">Parse Status</dt>
                  <dd className="mt-1 capitalize text-[11px] text-slate-200">{entry.parse_status}</dd>
                </div>
              </dl>

              {entry.extra_metadata && (
                <div>
                  <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Parsed Metadata
                  </p>
                  <pre className="overflow-x-auto rounded-lg border border-surface-border bg-surface-base p-2.5 font-mono text-[11px] text-slate-300">
                    {entry.extra_metadata}
                  </pre>
                </div>
              )}

              <div>
                <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Original Raw Log Line
                </p>
                <pre className="overflow-x-auto whitespace-pre-wrap break-all rounded-lg border border-surface-border bg-surface-base p-3 font-mono text-[11px] leading-relaxed text-slate-300">
                  {entry.raw_content}
                </pre>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
