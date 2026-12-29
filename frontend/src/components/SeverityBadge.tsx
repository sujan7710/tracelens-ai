import type { IncidentSeverity, IncidentStatus, LogLevel } from "../types";

const LEVEL_STYLES: Record<LogLevel, string> = {
  DEBUG: "border-slate-600/50 bg-slate-500/10 text-slate-300",
  INFO: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
  WARNING: "border-amber-500/35 bg-amber-500/10 text-amber-300",
  ERROR: "border-red-500/35 bg-red-500/10 text-red-300",
  CRITICAL: "border-rose-500/50 bg-rose-500/15 text-rose-200 ring-1 ring-rose-500/20",
};

const LEVEL_DOT: Record<LogLevel, string> = {
  DEBUG: "bg-slate-400",
  INFO: "bg-emerald-400",
  WARNING: "bg-amber-400",
  ERROR: "bg-red-400",
  CRITICAL: "bg-rose-400 animate-pulse",
};

export function LevelBadge({ level }: { level: LogLevel | string }) {
  const key = (level?.toUpperCase() || "INFO") as LogLevel;
  const style = LEVEL_STYLES[key] || LEVEL_STYLES.INFO;
  const dot = LEVEL_DOT[key] || LEVEL_DOT.INFO;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 font-mono text-[11px] font-medium tracking-wide ${style}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />
      {key}
    </span>
  );
}

const SEVERITY_STYLES: Record<IncidentSeverity, string> = {
  low: "border-slate-500/40 bg-slate-500/10 text-slate-300",
  medium: "border-amber-500/35 bg-amber-500/10 text-amber-300",
  high: "border-orange-500/40 bg-orange-500/10 text-orange-300",
  critical: "border-rose-500/50 bg-rose-500/15 text-rose-200",
};

export function IncidentSeverityBadge({ severity }: { severity: IncidentSeverity | string }) {
  const key = (severity?.toLowerCase() || "medium") as IncidentSeverity;
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wider ${
        SEVERITY_STYLES[key] || SEVERITY_STYLES.medium
      }`}
    >
      {key}
    </span>
  );
}

const STATUS_STYLES: Record<IncidentStatus, string> = {
  open: "border-red-500/30 bg-red-500/10 text-red-300",
  investigating: "border-sky-500/35 bg-sky-500/10 text-sky-300",
  resolved: "border-emerald-500/35 bg-emerald-500/10 text-emerald-300",
};

export function IncidentStatusBadge({ status }: { status: IncidentStatus | string }) {
  const key = (status?.toLowerCase() || "open") as IncidentStatus;
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium capitalize ${
        STATUS_STYLES[key] || STATUS_STYLES.open
      }`}
    >
      {key}
    </span>
  );
}
