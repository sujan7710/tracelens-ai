import { useMemo, useState } from "react";
import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  ArrowRight,
  Cpu,
  Database,
  Play,
  RefreshCw,
  RotateCcw,
  ScrollText,
  Server,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { EmptyState, ErrorBanner } from "../components/FeedbackStates";
import { PageHeader } from "../components/PageHeader";
import { IncidentSeverityBadge, IncidentStatusBadge } from "../components/SeverityBadge";
import { OverviewSkeleton } from "../components/Skeletons";
import { StatCard } from "../components/StatCard";
import type {
  AnomalyFindingRead,
  HealthResponse,
  IncidentRead,
  LLMStatusResponse,
  OverviewAnalyticsResponse,
  PageKey,
} from "../types";
import { formatNumber, formatTimestamp } from "../utils/format";
import {
  aggregateAnomaliesByType,
  aggregateIncidentSeverities,
  aggregateIncidentsByService,
  DEMO_SCENARIOS,
} from "../utils/investigation";

interface OverviewPageProps {
  data: OverviewAnalyticsResponse | null;
  incidents: IncidentRead[];
  anomalyMap: Record<number, AnomalyFindingRead[]>;
  health: HealthResponse | null;
  llmStatus: LLMStatusResponse | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  onNavigate: (
    page: PageKey,
    opts?: { level?: string; anomaliesOnly?: boolean; incidentId?: number }
  ) => void;
  onOpenUpload: () => void;
  onResetDemos: () => Promise<void>;
}

const INCIDENT_SEV_COLORS: Record<string, string> = {
  critical: "#EF4444",
  high: "#F97316",
  medium: "#F59E0B",
  low: "#10B981",
};

const ANOMALY_BAR_COLORS = ["#6366F1", "#EF4444", "#F59E0B", "#38BDF8"];

const tooltipStyle = {
  backgroundColor: "#0F172A",
  borderColor: "#334155",
  borderRadius: "10px",
  fontSize: "12px",
  color: "#E2E8F0",
};

export function OverviewPage({
  data,
  incidents,
  anomalyMap,
  health,
  llmStatus,
  loading,
  error,
  onRetry,
  onNavigate,
  onOpenUpload,
  onResetDemos,
}: OverviewPageProps) {
  const [confirmResetOpen, setConfirmResetOpen] = useState(false);
  const [resetting, setResetting] = useState(false);

  const anomalyByType = useMemo(() => aggregateAnomaliesByType(anomalyMap), [anomalyMap]);
  const incidentSevData = useMemo(() => aggregateIncidentSeverities(incidents), [incidents]);
  const serviceIncidentData = useMemo(() => aggregateIncidentsByService(incidents), [incidents]);

  const totalPatternAnomalies = useMemo(
    () => Object.values(anomalyMap).reduce((sum, list) => sum + list.length, 0),
    [anomalyMap]
  );
  const criticalIncidentsCount = useMemo(
    () => incidents.filter((i) => i.severity.toLowerCase() === "critical").length,
    [incidents]
  );
  const affectedServicesCount = useMemo(
    () => new Set(incidents.map((i) => i.affected_service)).size,
    [incidents]
  );

  const handleConfirmReset = async () => {
    setResetting(true);
    try {
      await onResetDemos();
      setConfirmResetOpen(false);
    } finally {
      setResetting(false);
    }
  };

  if (loading && !data) {
    return (
      <div className="space-y-6">
        <PageHeader
          breadcrumb="Overview"
          title="Observability Dashboard"
          subtitle="Understand incidents. Find root causes. Resolve faster."
        />
        <OverviewSkeleton />
      </div>
    );
  }

  const groqReady = llmStatus?.mode === "groq" && llmStatus?.available;

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb="Overview"
        title="Observability Dashboard"
        subtitle={
          health
            ? `Backend ${health.status} · DB ${health.database} · Synced ${formatTimestamp(health.timestamp, false).slice(0, 8)}`
            : "Understand incidents. Find root causes. Resolve faster."
        }
        actions={
          <>
            <button
              onClick={onRetry}
              className="inline-flex items-center gap-1.5 rounded-lg border border-surface-borderStrong bg-surface-card px-3 py-2 text-xs font-medium text-slate-200 transition hover:bg-surface-elevated"
            >
              <RefreshCw className="h-3.5 w-3.5 text-slate-400" />
              Refresh
            </button>
            <button
              onClick={() => onNavigate("logs")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-surface-borderStrong bg-surface-card px-3 py-2 text-xs font-medium text-slate-200 transition hover:bg-surface-elevated"
            >
              <ScrollText className="h-3.5 w-3.5 text-slate-400" />
              Explore Logs
            </button>
            <button
              onClick={onOpenUpload}
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-400/40 bg-indigo-500/20 px-3.5 py-2 text-xs font-semibold text-indigo-100 transition hover:bg-indigo-500/30"
            >
              <UploadCloud className="h-3.5 w-3.5" />
              Upload Logs
            </button>
          </>
        }
      />

      {error && <ErrorBanner message={error} onRetry={onRetry} />}

      {data && data.logs_processed === 0 ? (
        <EmptyState
          icon={Database}
          title="No telemetry data ingested yet"
          description="Upload a log file or load the three reproducible demo scenarios to populate analytics, anomalies, and investigations."
          action={
            <div className="flex flex-wrap justify-center gap-2.5">
              <button
                onClick={onOpenUpload}
                className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-400/40 bg-indigo-500/20 px-4 py-2 text-xs font-semibold text-indigo-100 hover:bg-indigo-500/30"
              >
                <UploadCloud className="h-3.5 w-3.5" />
                Upload Logs
              </button>
              <button
                onClick={() => setConfirmResetOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-surface-borderStrong bg-surface-elevated px-4 py-2 text-xs font-medium text-slate-200 hover:bg-surface-hover"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Load Demo Scenarios
              </button>
            </div>
          }
        />
      ) : data ? (
        <>
          {/* 6 KPI Cards */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
            <StatCard
              label="Total Logs"
              value={formatNumber(data.logs_processed)}
              hint={`${data.files_count} files · ${data.malformed_count} raw`}
              icon={ScrollText}
              tone="accent"
              onClick={() => onNavigate("logs")}
            />
            <StatCard
              label="Incidents"
              value={formatNumber(data.incidents_count)}
              hint={`${data.open_incidents_count} open / active`}
              icon={AlertTriangle}
              tone="warning"
              onClick={() => onNavigate("incidents")}
            />
            <StatCard
              label="Critical"
              value={formatNumber(criticalIncidentsCount)}
              hint={`${data.errors_count} error logs`}
              icon={AlertOctagon}
              tone="danger"
              onClick={() => onNavigate("incidents")}
            />
            <StatCard
              label="Anomalies"
              value={formatNumber(totalPatternAnomalies)}
              hint={`${data.anomalies_count} linked logs`}
              icon={Sparkles}
              tone="accent"
              onClick={() => onNavigate("logs", { anomaliesOnly: true })}
            />
            <StatCard
              label="Services"
              value={formatNumber(affectedServicesCount)}
              hint={`${data.service_activity.length} active total`}
              icon={Server}
              tone="default"
              onClick={() => onNavigate("incidents")}
            />
            <StatCard
              label="AI Provider"
              value={llmStatus ? (groqReady ? "Groq" : "Fallback") : "—"}
              hint={llmStatus ? llmStatus.model.split("/").pop() || llmStatus.model : "Unavailable"}
              icon={Cpu}
              tone={groqReady ? "success" : "warning"}
              onClick={() => onNavigate("settings")}
            />
          </div>

          {/* 4 Distinct Charts */}
          <div className="grid gap-5 lg:grid-cols-3">
            <div className="panel-card p-5 lg:col-span-2">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-sm font-semibold text-slate-100">Log Volume Over Time</h2>
                  <p className="text-xs text-slate-400">Time-bucketed errors, warnings, and informational events</p>
                </div>
                <div className="flex items-center gap-3 text-[11px] text-slate-400">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-red-400" />
                    Errors
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-amber-400" />
                    Warnings
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-indigo-400" />
                    Info
                  </span>
                </div>
              </div>
              <div className="h-[250px] w-full">
                {data.error_trend.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={data.error_trend} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                      <defs>
                        <linearGradient id="ovErr" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#EF4444" stopOpacity={0.32} />
                          <stop offset="95%" stopColor="#EF4444" stopOpacity={0.02} />
                        </linearGradient>
                        <linearGradient id="ovWarn" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#F59E0B" stopOpacity={0.26} />
                          <stop offset="95%" stopColor="#F59E0B" stopOpacity={0.02} />
                        </linearGradient>
                        <linearGradient id="ovInfo" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#6366F1" stopOpacity={0.25} />
                          <stop offset="95%" stopColor="#6366F1" stopOpacity={0.02} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" vertical={false} />
                      <XAxis dataKey="bucket" tick={{ fill: "#94A3B8", fontSize: 11 }} axisLine={false} tickLine={false} />
                      <YAxis allowDecimals={false} tick={{ fill: "#94A3B8", fontSize: 11 }} axisLine={false} tickLine={false} />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Area isAnimationActive={false} type="monotone" dataKey="info" name="Info" stroke="#6366F1" strokeWidth={2} fill="url(#ovInfo)" />
                      <Area isAnimationActive={false} type="monotone" dataKey="warnings" name="Warnings" stroke="#F59E0B" strokeWidth={2} fill="url(#ovWarn)" />
                      <Area isAnimationActive={false} type="monotone" dataKey="errors" name="Errors & Critical" stroke="#EF4444" strokeWidth={2.4} fill="url(#ovErr)" />
                    </AreaChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center text-xs text-slate-500">
                    No timestamped entries available for time-series display.
                  </div>
                )}
              </div>
            </div>

            <div className="panel-card p-5">
              <div className="mb-3">
                <h2 className="text-sm font-semibold text-slate-100">Incident Severity</h2>
                <p className="text-xs text-slate-400">Distribution of correlated incidents</p>
              </div>
              <div className="h-[180px] w-full">
                {incidents.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        isAnimationActive={false}
                        data={incidentSevData.filter((s) => s.count > 0)}
                        dataKey="count"
                        nameKey="severity"
                        cx="50%"
                        cy="50%"
                        innerRadius={48}
                        outerRadius={74}
                        paddingAngle={3}
                        stroke="#0F172A"
                        strokeWidth={2}
                      >
                        {incidentSevData
                          .filter((s) => s.count > 0)
                          .map((entry) => (
                            <Cell key={entry.severity} fill={INCIDENT_SEV_COLORS[entry.severity] || "#64748B"} />
                          ))}
                      </Pie>
                      <Tooltip contentStyle={tooltipStyle} />
                    </PieChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center text-xs text-slate-500">
                    No incidents recorded.
                  </div>
                )}
              </div>
              <div className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs">
                {incidentSevData.map((s) => (
                  <div key={s.severity} className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 capitalize text-slate-400">
                      <span
                        className="h-2 w-2 rounded-full"
                        style={{ backgroundColor: INCIDENT_SEV_COLORS[s.severity] }}
                      />
                      {s.severity}
                    </span>
                    <span className="font-mono font-medium text-slate-200">{s.count}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <div className="panel-card p-5">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-semibold text-slate-100">Anomaly Distribution by Type</h2>
                  <p className="text-xs text-slate-400">Pattern-level findings aggregated from incident telemetry</p>
                </div>
                <Sparkles className="h-4 w-4 text-indigo-400" />
              </div>
              <div className="h-[220px] w-full">
                {anomalyByType.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={anomalyByType} margin={{ top: 6, right: 12, left: -16, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" vertical={false} />
                      <XAxis dataKey="label" tick={{ fill: "#CBD5E1", fontSize: 11 }} axisLine={false} tickLine={false} />
                      <YAxis allowDecimals={false} tick={{ fill: "#94A3B8", fontSize: 11 }} axisLine={false} tickLine={false} />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Bar isAnimationActive={false} dataKey="count" name="Findings" radius={[6, 6, 0, 0]}>
                        {anomalyByType.map((entry, idx) => (
                          <Cell key={entry.type} fill={ANOMALY_BAR_COLORS[idx % ANOMALY_BAR_COLORS.length]} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center text-xs text-slate-500">
                    No pattern anomalies detected.
                  </div>
                )}
              </div>
            </div>

            <div className="panel-card p-5">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-semibold text-slate-100">Service-Level Incident Impact</h2>
                  <p className="text-xs text-slate-400">Error count per primary affected service</p>
                </div>
                <Activity className="h-4 w-4 text-red-400" />
              </div>
              <div className="h-[220px] w-full">
                {serviceIncidentData.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={serviceIncidentData} layout="vertical" margin={{ top: 4, right: 16, left: 4, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" horizontal={false} />
                      <XAxis type="number" allowDecimals={false} tick={{ fill: "#94A3B8", fontSize: 11 }} axisLine={false} tickLine={false} />
                      <YAxis
                        type="category"
                        dataKey="service"
                        width={122}
                        tick={{ fill: "#CBD5E1", fontSize: 11, fontFamily: "JetBrains Mono, monospace" }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Bar isAnimationActive={false} dataKey="errors" name="Error Events" fill="#EF4444" radius={[0, 6, 6, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center text-xs text-slate-500">
                    No service incidents recorded.
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Recent Incidents Table */}
          <div className="panel-card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-surface-border px-5 py-4">
              <div>
                <h2 className="text-sm font-semibold text-slate-100">Recent Incidents</h2>
                <p className="text-xs text-slate-400">Select any incident to open its full RCA investigation workspace</p>
              </div>
              <button
                onClick={() => onNavigate("incidents")}
                className="inline-flex items-center gap-1 text-xs font-medium text-indigo-400 hover:text-indigo-300"
              >
                Open Incidents
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-surface-border bg-surface-sidebar/60 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    <th className="px-5 py-3">Incident</th>
                    <th className="px-3 py-3">Service</th>
                    <th className="px-3 py-3">Severity</th>
                    <th className="px-3 py-3">Status</th>
                    <th className="px-3 py-3">Anomalies</th>
                    <th className="px-3 py-3">Analysis Source</th>
                    <th className="px-5 py-3">Detected</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-surface-border">
                  {incidents.slice(0, 6).map((inc) => {
                    const anmCount = anomalyMap[inc.id]?.length ?? 0;
                    const isGroq = inc.analysis_source === "groq";
                    return (
                      <tr
                        key={inc.id}
                        onClick={() => onNavigate("incidents", { incidentId: inc.id })}
                        className="cursor-pointer transition hover:bg-surface-elevated/60"
                      >
                        <td className="px-5 py-3 font-medium text-slate-100">{inc.title}</td>
                        <td className="whitespace-nowrap px-3 py-3 font-mono text-[11px] text-indigo-300">
                          {inc.affected_service}
                        </td>
                        <td className="whitespace-nowrap px-3 py-3">
                          <IncidentSeverityBadge severity={inc.severity} />
                        </td>
                        <td className="whitespace-nowrap px-3 py-3">
                          <IncidentStatusBadge status={inc.status} />
                        </td>
                        <td className="whitespace-nowrap px-3 py-3 font-mono text-slate-200">{anmCount}</td>
                        <td className="whitespace-nowrap px-3 py-3">
                          <span
                            className={`rounded border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                              isGroq
                                ? "border-indigo-500/35 bg-indigo-500/15 text-indigo-200"
                                : "border-amber-500/30 bg-amber-500/10 text-amber-300"
                            }`}
                          >
                            {isGroq ? "Groq LLM" : "Fallback"}
                          </span>
                        </td>
                        <td className="whitespace-nowrap px-5 py-3 font-mono text-[11px] text-slate-400">
                          {formatTimestamp(inc.started_at || inc.created_at)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Demo Scenarios Experience */}
          <div className="panel-card space-y-4 p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-100">Interactive Demo Scenarios</h2>
                <p className="text-xs text-slate-400">
                  Three reproducible synthetic incident datasets for live internship review and walkthroughs.
                </p>
              </div>
              <button
                onClick={() => setConfirmResetOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-amber-500/35 bg-amber-500/10 px-3 py-1.5 text-xs font-medium text-amber-200 transition hover:bg-amber-500/20"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset Demo Data
              </button>
            </div>

            <div className="grid gap-4 md:grid-cols-3">
              {DEMO_SCENARIOS.map((sc) => {
                const matchedIncident = incidents.find((i) => i.affected_service === sc.serviceMatch);
                return (
                  <div
                    key={sc.key}
                    className="flex flex-col justify-between rounded-xl border border-surface-border bg-surface-base/70 p-4"
                  >
                    <div className="space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="rounded border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-indigo-300">
                          {sc.issueType}
                        </span>
                        <span className="font-mono text-[10px] text-slate-500">{sc.format}</span>
                      </div>
                      <h3 className="text-sm font-semibold text-slate-100">{sc.title}</h3>
                      <p className="text-xs leading-relaxed text-slate-400">{sc.description}</p>
                    </div>
                    <div className="mt-4 flex items-center justify-between border-t border-surface-border pt-3">
                      <span className="font-mono text-[11px] text-slate-500">{sc.serviceMatch}</span>
                      <button
                        onClick={() =>
                          onNavigate("incidents", matchedIncident ? { incidentId: matchedIncident.id } : undefined)
                        }
                        className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-400/35 bg-indigo-500/15 px-3 py-1.5 text-xs font-semibold text-indigo-100 hover:bg-indigo-500/25"
                      >
                        <Play className="h-3 w-3" />
                        Investigate
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </>
      ) : null}

      <ConfirmDialog
        open={confirmResetOpen}
        title="Reset Demo Datasets?"
        description="This will replace all currently ingested log files, incidents, saved RCA analyses, and chat histories with the three clean synthetic demo scenarios and eight seeded runbooks."
        confirmLabel="Reset Demo Data"
        tone="warning"
        loading={resetting}
        onConfirm={handleConfirmReset}
        onCancel={() => setConfirmResetOpen(false)}
      />
    </div>
  );
}
