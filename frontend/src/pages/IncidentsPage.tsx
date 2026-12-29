import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Clock,
  Cpu,
  GitBranch,
  Info,
  ListChecks,
  Loader2,
  MessageSquare,
  RefreshCw,
  Search,
  ShieldAlert,
  Sparkles,
  Wrench,
} from "lucide-react";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { EmptyState, ErrorBanner, LoadingState } from "../components/FeedbackStates";
import { IncidentChatPanel } from "../components/incident/IncidentChatPanel";
import { PageHeader } from "../components/PageHeader";
import {
  IncidentSeverityBadge,
  IncidentStatusBadge,
  LevelBadge,
} from "../components/SeverityBadge";
import { api, ApiError } from "../services/api";
import type {
  AnomalyFindingRead,
  CorrelationFindingRead,
  IncidentDetailRead,
  IncidentRead,
  IncidentStatus,
  InvestigationChatMessageRead,
  InvestigationResponse,
} from "../types";
import { formatTimestamp } from "../utils/format";
import { getInvestigationState, severityRank } from "../utils/investigation";

interface IncidentsPageProps {
  initialSelectedId?: number | null;
  anomalyMap: Record<number, AnomalyFindingRead[]>;
  refreshToken: number;
  onDataChanged: () => void;
  onSelectEvidence: (evidenceId: string) => void;
  onNotify: (tone: "success" | "error", text: string) => void;
}

type WorkbenchTab = "rca" | "timeline" | "anomalies" | "correlations" | "evidence" | "knowledge" | "chat";

export function IncidentsPage({
  initialSelectedId = null,
  anomalyMap,
  refreshToken,
  onDataChanged,
  onSelectEvidence,
  onNotify,
}: IncidentsPageProps) {
  const [incidents, setIncidents] = useState<IncidentRead[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(initialSelectedId);
  const [detail, setDetail] = useState<IncidentDetailRead | null>(null);
  const [analysis, setAnalysis] = useState<InvestigationResponse | null>(null);
  const [anomalies, setAnomalies] = useState<AnomalyFindingRead[]>([]);
  const [correlations, setCorrelations] = useState<CorrelationFindingRead[]>([]);
  const [chatHistory, setChatHistory] = useState<InvestigationChatMessageRead[]>([]);
  const rawTab = new URLSearchParams(window.location.search).get("tab") as WorkbenchTab | null;
  const validTabs: WorkbenchTab[] = ["rca", "timeline", "anomalies", "correlations", "evidence", "knowledge", "chat"];
  const [activeTab, setActiveTab] = useState<WorkbenchTab>(rawTab && validTabs.includes(rawTab) ? rawTab : "rca");

  const [query, setQuery] = useState("");
  const [severityFilter, setSeverityFilter] = useState("all");
  const [invFilter, setInvFilter] = useState("all");
  const [sortBy, setSortBy] = useState<"newest" | "severity">("newest");

  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [confirmRerunOpen, setConfirmRerunOpen] = useState(false);
  const [chatSending, setChatSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadList = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await api.getIncidents({ q: query, severity: severityFilter });
      setIncidents(resp.items);
      if (resp.items.length > 0 && !resp.items.some((i) => i.id === selectedId)) {
        setSelectedId(resp.items[0].id);
      } else if (resp.items.length === 0) {
        setSelectedId(null);
        setDetail(null);
        setAnalysis(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load incidents.");
    } finally {
      setLoading(false);
    }
  }, [query, severityFilter, selectedId]);

  useEffect(() => {
    if (initialSelectedId) setSelectedId(initialSelectedId);
  }, [initialSelectedId]);

  useEffect(() => {
    loadList();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query, severityFilter, refreshToken]);

  const loadIncidentWorkspace = useCallback(async (id: number) => {
    setDetailLoading(true);
    setError(null);
    try {
      const [det, anm, cor, chat, rca] = await Promise.all([
        api.getIncidentDetail(id),
        api.getIncidentAnomalies(id),
        api.getIncidentCorrelations(id),
        api.getIncidentChat(id),
        api.getIncidentAnalysis(id).catch((err) => {
          if (err instanceof ApiError && err.status === 404) return null;
          throw err;
        }),
      ]);
      setDetail(det);
      setAnomalies(anm);
      setCorrelations(cor);
      setChatHistory(chat);
      setAnalysis(rca);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load incident workspace.");
    } finally {
      setDetailLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    loadIncidentWorkspace(selectedId);
  }, [selectedId, refreshToken, loadIncidentWorkspace]);

  const visibleIncidents = useMemo(() => {
    let list = [...incidents];
    if (invFilter !== "all") {
      list = list.filter((inc) => getInvestigationState(inc) === invFilter);
    }
    if (sortBy === "severity") {
      list.sort((a, b) => severityRank(a.severity) - severityRank(b.severity) || b.error_count - a.error_count);
    } else {
      list.sort((a, b) => new Date(b.started_at || b.created_at).getTime() - new Date(a.started_at || a.created_at).getTime());
    }
    return list;
  }, [incidents, invFilter, sortBy]);

  const anomalyEvIds = useMemo(() => {
    const s = new Set<string>();
    anomalies.forEach((a) => a.evidence_ids.forEach((eid) => s.add(eid)));
    return s;
  }, [anomalies]);

  const handleStatusChange = async (id: number, newStatus: IncidentStatus) => {
    try {
      const updated = await api.updateIncidentStatus(id, newStatus);
      setIncidents((prev) => prev.map((i) => (i.id === id ? updated : i)));
      if (detail && detail.id === id) {
        setDetail({ ...detail, status: updated.status, updated_at: updated.updated_at });
      }
      onNotify("success", `Incident #${id} status updated to ${newStatus}.`);
      onDataChanged();
    } catch (err) {
      onNotify("error", err instanceof Error ? err.message : "Failed to update incident status.");
    }
  };

  const handleInvestigate = async (force: boolean) => {
    if (!selectedId || analyzing) return;
    setConfirmRerunOpen(false);
    setAnalyzing(true);
    setError(null);
    try {
      const result = await api.analyzeIncident(selectedId, force);
      setAnalysis(result);
      setAnomalies(result.anomalies);
      setCorrelations(result.correlations);
      setActiveTab("rca");
      const listResp = await api.getIncidents({ q: query, severity: severityFilter });
      setIncidents(listResp.items);
      if (detail) {
        const refreshed = listResp.items.find((i) => i.id === detail.id);
        if (refreshed) {
          setDetail({
            ...detail,
            status: refreshed.status,
            analysis_source: refreshed.analysis_source,
            root_cause_hint: refreshed.root_cause_hint,
          });
        }
      }
      onNotify(
        "success",
        result.analysis_source === "groq"
          ? `RCA generated via Groq (${result.model_used}).`
          : "RCA generated via deterministic fallback."
      );
      onDataChanged();
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Investigation failed.";
      setError(msg);
      onNotify("error", msg);
    } finally {
      setAnalyzing(false);
    }
  };

  const handleSendChat = async (question: string) => {
    if (!selectedId || chatSending) return;
    setChatSending(true);
    setError(null);
    try {
      const resp = await api.sendIncidentChat(selectedId, question);
      setChatHistory(resp.history);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Assistant request failed.";
      setError(msg);
      onNotify("error", msg);
    } finally {
      setChatSending(false);
    }
  };

  const isGroqMode = analysis?.analysis_source === "groq";

  return (
    <div className="space-y-5">
      <PageHeader
        breadcrumb="Incidents"
        title="Incidents & Investigation Workspace"
        subtitle="Inspect correlated failures, anomaly patterns, verified evidence, TF-IDF runbooks, Groq RCA, and scoped AI chat."
      />

      {/* Filters */}
      <div className="panel-card flex flex-wrap items-center gap-3 p-4">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search incident title or service..."
            className="w-full rounded-lg border border-surface-border bg-surface-base py-2 pl-9 pr-3 text-xs text-slate-100 placeholder:text-slate-500 focus:border-indigo-500/60 focus:outline-none"
          />
        </div>
        <select
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
          aria-label="Filter by severity"
          className="rounded-lg border border-surface-border bg-surface-base px-3 py-2 text-xs text-slate-200 focus:border-indigo-500/60 focus:outline-none"
        >
          <option value="all">All severities</option>
          <option value="critical">Critical</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>
        <select
          value={invFilter}
          onChange={(e) => setInvFilter(e.target.value)}
          aria-label="Filter by investigation state"
          className="rounded-lg border border-surface-border bg-surface-base px-3 py-2 text-xs text-slate-200 focus:border-indigo-500/60 focus:outline-none"
        >
          <option value="all">All investigation states</option>
          <option value="investigated">Investigated</option>
          <option value="not_investigated">Not investigated</option>
        </select>
        <select
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value as "newest" | "severity")}
          aria-label="Sort incidents"
          className="rounded-lg border border-surface-border bg-surface-base px-3 py-2 text-xs text-slate-200 focus:border-indigo-500/60 focus:outline-none"
        >
          <option value="newest">Sort: Newest first</option>
          <option value="severity">Sort: Severity</option>
        </select>
      </div>

      {error && <ErrorBanner message={error} onRetry={loadList} />}

      {loading && incidents.length === 0 ? (
        <LoadingState label="Loading incidents..." />
      ) : visibleIncidents.length === 0 ? (
        <EmptyState
          icon={AlertTriangle}
          title="No incidents match current filters"
          description="Try clearing search/severity filters or upload logs containing correlated anomalies."
        />
      ) : (
        <div className="grid gap-5 xl:grid-cols-12">
          {/* Incident List */}
          <div className="space-y-3 xl:col-span-4">
            {visibleIncidents.map((inc) => {
              const selected = inc.id === selectedId;
              const invState = getInvestigationState(inc);
              const anmCount = anomalyMap[inc.id]?.length ?? 0;
              return (
                <button
                  key={inc.id}
                  onClick={() => setSelectedId(inc.id)}
                  className={`panel-card w-full p-4 text-left transition ${
                    selected
                      ? "border-indigo-500/55 bg-surface-elevated/95 ring-1 ring-indigo-500/25"
                      : "hover:border-surface-borderStrong hover:bg-surface-elevated/50"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <IncidentSeverityBadge severity={inc.severity} />
                      <IncidentStatusBadge status={inc.status} />
                    </div>
                    <span className="font-mono text-[11px] text-slate-500">#{inc.id}</span>
                  </div>
                  <h3 className="mt-2 text-sm font-semibold text-slate-100">{inc.title}</h3>
                  <p className="mt-1 line-clamp-2 text-xs text-slate-400">{inc.summary}</p>
                  <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                    <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-slate-400">
                      <span className="font-mono text-indigo-300">{inc.affected_service}</span>
                      <span>{anmCount} anomalies</span>
                      <span>{inc.error_count} errors</span>
                    </div>
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                        inc.analysis_source === "groq"
                          ? "bg-indigo-500/15 text-indigo-200"
                          : invState === "investigated"
                            ? "bg-amber-500/10 text-amber-300"
                            : "bg-slate-800 text-slate-400"
                      }`}
                    >
                      {inc.analysis_source === "groq"
                        ? "Groq RCA"
                        : invState === "investigated"
                          ? "Fallback RCA"
                          : "Not investigated"}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Right Investigation Workspace */}
          <div className="xl:col-span-8">
            {detailLoading && !detail ? (
              <LoadingState label="Loading investigation workspace..." />
            ) : detail ? (
              <div className="panel-card space-y-4 p-5">
                {/* Summary Header */}
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-surface-border pb-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <IncidentSeverityBadge severity={detail.severity} />
                      <span
                        className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${
                          isGroqMode
                            ? "border-indigo-500/40 bg-indigo-500/15 text-indigo-200"
                            : analysis
                              ? "border-amber-500/35 bg-amber-500/10 text-amber-200"
                              : "border-slate-700 bg-slate-800/70 text-slate-300"
                        }`}
                      >
                        <Cpu className="h-3 w-3" />
                        {isGroqMode
                          ? "GROQ LLM"
                          : analysis
                            ? "DETERMINISTIC FALLBACK"
                            : "NOT INVESTIGATED"}
                      </span>
                      {analysis?.model_used && (
                        <span className="font-mono text-[10px] text-slate-400">{analysis.model_used}</span>
                      )}
                    </div>
                    <h2 className="text-lg font-semibold text-slate-100">{detail.title}</h2>
                    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-400">
                      <span className="font-mono text-indigo-300">{detail.affected_service}</span>
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3 w-3" />
                        {formatTimestamp(detail.started_at)} → {formatTimestamp(detail.ended_at)}
                      </span>
                      <span>{detail.evidence.length} logs</span>
                      <span>{anomalies.length} anomalies</span>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      value={detail.status}
                      onChange={(e) => handleStatusChange(detail.id, e.target.value as IncidentStatus)}
                      aria-label="Update incident status"
                      className="rounded-lg border border-surface-borderStrong bg-surface-base px-2.5 py-1.5 text-xs font-medium text-slate-100 focus:border-indigo-500/60 focus:outline-none"
                    >
                      <option value="open">Open</option>
                      <option value="investigating">Investigating</option>
                      <option value="resolved">Resolved</option>
                    </select>

                    <button
                      onClick={() => loadIncidentWorkspace(detail.id)}
                      title="Refresh investigation from backend"
                      className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-surface-borderStrong bg-surface-card text-slate-300 hover:bg-surface-elevated"
                      aria-label="Refresh investigation"
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                    </button>

                    <button
                      onClick={() => (analysis ? setConfirmRerunOpen(true) : handleInvestigate(false))}
                      disabled={analyzing}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-400/45 bg-indigo-500/20 px-3.5 py-1.5 text-xs font-semibold text-indigo-100 transition hover:bg-indigo-500/30 disabled:opacity-50"
                    >
                      {analyzing ? (
                        <>
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          Investigating...
                        </>
                      ) : analysis ? (
                        <>
                          <RefreshCw className="h-3.5 w-3.5" />
                          Re-run RCA
                        </>
                      ) : (
                        <>
                          <Sparkles className="h-3.5 w-3.5" />
                          Investigate
                        </>
                      )}
                    </button>
                  </div>
                </div>

                {/* Section Tabs */}
                <div className="flex flex-wrap gap-1.5 border-b border-surface-border pb-3">
                  {([
                    { key: "rca", label: "RCA Report", icon: ShieldAlert },
                    { key: "timeline", label: "Timeline", icon: ListChecks },
                    { key: "anomalies", label: `Anomalies (${anomalies.length})`, icon: Activity },
                    { key: "correlations", label: `Correlations (${correlations.length})`, icon: GitBranch },
                    { key: "evidence", label: `Evidence (${detail.evidence.length})`, icon: CheckCircle2 },
                    { key: "knowledge", label: `Knowledge (${detail.related_knowledge.length})`, icon: BookOpen },
                    { key: "chat", label: "AI Chat", icon: MessageSquare },
                  ] as const).map(({ key, label, icon: Icon }) => (
                    <button
                      key={key}
                      onClick={() => setActiveTab(key)}
                      className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                        activeTab === key
                          ? "border-indigo-500/45 bg-indigo-500/15 text-indigo-100"
                          : "border-surface-border bg-surface-base/70 text-slate-400 hover:text-slate-200"
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      {label}
                    </button>
                  ))}
                </div>

                {/* Tab A: AI Root Cause Analysis */}
                {activeTab === "rca" && (
                  <div className="space-y-4">
                    {!analysis ? (
                      <div className="rounded-xl border border-dashed border-surface-borderStrong bg-surface-base/60 p-8 text-center">
                        <Sparkles className="mx-auto mb-2.5 h-7 w-7 text-indigo-400" />
                        <h3 className="text-sm font-semibold text-slate-100">Ready to investigate</h3>
                        <p className="mx-auto mt-1 max-w-md text-xs text-slate-400">
                          TraceLens AI never triggers a Groq API call merely by opening an incident. Click <strong>Investigate</strong> to run structured RCA on real stored evidence.
                        </p>
                        <button
                          onClick={() => handleInvestigate(false)}
                          disabled={analyzing}
                          className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-indigo-400/45 bg-indigo-500/20 px-4 py-2 text-xs font-semibold text-indigo-100 hover:bg-indigo-500/30 disabled:opacity-50"
                        >
                          {analyzing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                          Generate RCA
                        </button>
                      </div>
                    ) : (
                      <>
                        {analysis.fallback_reason && analysis.analysis_source !== "groq" && (
                          <div className="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-200">
                            <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
                            <span>
                              <strong>Deterministic Fallback:</strong> {analysis.fallback_reason}.
                            </span>
                          </div>
                        )}

                        <div className="rounded-lg border border-indigo-500/25 bg-indigo-500/5 p-4">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="text-xs font-semibold text-indigo-300">Executive Summary</span>
                            <span className="font-mono text-[10px] text-emerald-300">
                              {analysis.verified_evidence_count} verified evidence IDs
                              {analysis.rejected_evidence_ids.length > 0 && (
                                <span className="ml-2 text-amber-300">
                                  ({analysis.rejected_evidence_ids.length} unverified stripped)
                                </span>
                              )}
                            </span>
                          </div>
                          <p className="mt-1.5 text-xs leading-relaxed text-slate-200">
                            {analysis.report.summary}
                          </p>
                        </div>

                        <div className="space-y-2.5">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                              Probable Root Causes
                            </h3>
                            <span className="text-[10px] text-slate-500">
                              Confidence values are qualitative estimates, not calibrated probabilities
                            </span>
                          </div>
                          {analysis.report.probable_root_causes.map((cause, idx) => (
                            <div
                              key={idx}
                              className="space-y-2 rounded-lg border border-surface-border bg-surface-base/80 p-3.5"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <span className="text-sm font-semibold text-slate-100">{cause.cause}</span>
                                <span className="rounded border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 font-mono text-[11px] text-indigo-200">
                                  Est. {Math.round(cause.confidence * 100)}%
                                </span>
                              </div>
                              <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface-elevated">
                                <div
                                  className="h-full rounded-full bg-indigo-400"
                                  style={{ width: `${Math.round(cause.confidence * 100)}%` }}
                                />
                              </div>
                              <p className="text-xs leading-relaxed text-slate-300">{cause.reasoning}</p>
                              {cause.evidence_ids.length > 0 && (
                                <div className="flex flex-wrap gap-1.5">
                                  {cause.evidence_ids.map((eid) => (
                                    <button
                                      key={eid}
                                      onClick={() => onSelectEvidence(eid)}
                                      className="rounded border border-surface-borderStrong bg-surface-card px-2 py-0.5 font-mono text-[10px] text-indigo-300 transition hover:border-indigo-400/50 hover:text-indigo-200"
                                    >
                                      {eid}
                                    </button>
                                  ))}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>

                        {analysis.report.supporting_evidence.length > 0 && (
                          <div className="space-y-2">
                            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                              Supporting Evidence References
                            </h3>
                            <div className="grid gap-2 sm:grid-cols-2">
                              {analysis.report.supporting_evidence.map((ref) => (
                                <button
                                  key={ref.evidence_id}
                                  onClick={() => onSelectEvidence(ref.evidence_id)}
                                  className="rounded-lg border border-surface-border bg-surface-base/70 p-2.5 text-left transition hover:border-indigo-500/40"
                                >
                                  <span className="font-mono text-[11px] font-medium text-indigo-300">
                                    {ref.evidence_id}
                                  </span>
                                  <p className="mt-1 line-clamp-2 text-[11px] text-slate-400">{ref.explanation}</p>
                                </button>
                              ))}
                            </div>
                          </div>
                        )}

                        <div className="grid gap-3 md:grid-cols-2">
                          <div className="rounded-lg border border-surface-border bg-surface-base/70 p-3.5">
                            <h4 className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-emerald-300">
                              <Wrench className="h-3.5 w-3.5" />
                              Recommended Remediation
                            </h4>
                            {analysis.report.recommended_actions.length > 0 ? (
                              <ul className="list-disc space-y-1.5 pl-4 text-xs text-slate-300">
                                {analysis.report.recommended_actions.map((step, i) => (
                                  <li key={i}>{step}</li>
                                ))}
                              </ul>
                            ) : (
                              <p className="text-xs text-slate-500">
                                No remediation actions returned by this run. Click Re-run RCA to regenerate with the expanded token budget.
                              </p>
                            )}
                          </div>
                          <div className="rounded-lg border border-surface-border bg-surface-base/70 p-3.5">
                            <h4 className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-indigo-300">
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              Preventive Measures
                            </h4>
                            {analysis.report.preventive_measures.length > 0 ? (
                              <ul className="list-disc space-y-1.5 pl-4 text-xs text-slate-300">
                                {analysis.report.preventive_measures.map((step, i) => (
                                  <li key={i}>{step}</li>
                                ))}
                              </ul>
                            ) : (
                              <p className="text-xs text-slate-500">
                                No preventive measures returned by this run. Click Re-run RCA to regenerate.
                              </p>
                            )}
                          </div>
                        </div>

                        {analysis.report.limitations.length > 0 && (
                          <div className="rounded-lg border border-surface-border bg-surface-card/70 p-3 text-[11px] text-slate-400">
                            <p className="mb-1 font-semibold text-slate-300">Limitations & Uncertainty</p>
                            <ul className="list-disc space-y-1 pl-4">
                              {analysis.report.limitations.map((lim, i) => (
                                <li key={i}>{lim}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </>
                    )}
                  </div>
                )}

                {/* Tab B: Chronological Timeline */}
                {activeTab === "timeline" && (
                  <div className="max-h-[480px] space-y-2 overflow-y-auto pr-1">
                    {detail.evidence.map((ev) => {
                      const isAnm = anomalyEvIds.has(ev.evidence_id);
                      const dotColor =
                        ev.level === "CRITICAL"
                          ? "bg-red-500 ring-red-500/25"
                          : ev.level === "ERROR"
                            ? "bg-orange-400 ring-orange-400/25"
                            : ev.level === "WARNING"
                              ? "bg-amber-400 ring-amber-400/25"
                              : "bg-emerald-400 ring-emerald-400/20";
                      return (
                        <div key={ev.id} className="relative flex gap-3 pb-2">
                          <div className="flex flex-col items-center">
                            <span className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ring-4 ${dotColor}`} />
                            <span className="mt-1 h-full w-px bg-surface-borderStrong" />
                          </div>
                          <div className="min-w-0 flex-1 rounded-lg border border-surface-border bg-surface-base/75 p-3 text-xs">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="font-mono text-[10px] text-slate-500">
                                  {formatTimestamp(ev.timestamp)}
                                </span>
                                {ev.level && <LevelBadge level={ev.level} />}
                                <span className="font-mono text-[11px] text-indigo-300">{ev.service}</span>
                                {isAnm && (
                                  <span className="inline-flex items-center gap-1 rounded border border-amber-500/35 bg-amber-500/10 px-1.5 py-0.5 text-[10px] text-amber-200">
                                    <Sparkles className="h-2.5 w-2.5" />
                                    Anomaly
                                  </span>
                                )}
                              </div>
                              <button
                                onClick={() => onSelectEvidence(ev.evidence_id)}
                                className="font-mono text-[10px] text-indigo-300 hover:underline"
                              >
                                {ev.evidence_id}
                              </button>
                            </div>
                            <p className="mt-1.5 text-slate-200">{ev.message}</p>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}

                {/* Tab C: Anomalies */}
                {activeTab === "anomalies" && (
                  <div className="space-y-3">
                    {anomalies.length === 0 ? (
                      <p className="py-6 text-center text-xs text-slate-400">
                        No pattern-level anomalies exceeded thresholds for this incident.
                      </p>
                    ) : (
                      anomalies.map((anm) => (
                        <div
                          key={anm.anomaly_id}
                          className="space-y-2 rounded-lg border border-surface-border bg-surface-base/80 p-3.5 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex flex-wrap items-center gap-2">
                              <IncidentSeverityBadge severity={anm.severity.toLowerCase()} />
                              <span className="rounded border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 font-mono text-[10px] text-indigo-200">
                                {anm.anomaly_type}
                              </span>
                              <span className="font-mono text-indigo-300">{anm.affected_service}</span>
                            </div>
                            <span className="font-mono text-[10px] text-slate-500">{anm.anomaly_id}</span>
                          </div>
                          <p className="text-slate-200">{anm.explanation}</p>
                          <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-400">
                            <span>
                              Method: <span className="font-mono text-slate-300">{anm.detection_method}</span>
                            </span>
                            {anm.time_window_start && (
                              <span>
                                Window: {formatTimestamp(anm.time_window_start)} → {formatTimestamp(anm.time_window_end)}
                              </span>
                            )}
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            {anm.evidence_ids.slice(0, 10).map((eid) => (
                              <button
                                key={eid}
                                onClick={() => onSelectEvidence(eid)}
                                className="rounded border border-surface-borderStrong bg-surface-card px-1.5 py-0.5 font-mono text-[10px] text-indigo-300 hover:border-indigo-400/50"
                              >
                                {eid}
                              </button>
                            ))}
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                )}

                {/* Tab D: Correlations */}
                {activeTab === "correlations" && (
                  <div className="space-y-3">
                    <p className="rounded-lg border border-surface-border bg-surface-base/60 px-3 py-2 text-[11px] text-slate-400">
                      <strong className="text-slate-300">Note:</strong> Correlation strength is a heuristic indicator. Temporal proximity alone does not prove causation.
                    </p>
                    {correlations.map((cor) => (
                      <div
                        key={cor.correlation_id}
                        className="space-y-3 rounded-lg border border-surface-border bg-surface-base/80 p-3.5 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="rounded border border-indigo-500/35 bg-indigo-500/10 px-2 py-0.5 font-mono text-[10px] text-indigo-200">
                              {cor.correlation_type}
                            </span>
                            <span className="font-mono text-[10px] text-slate-400">
                              strength {cor.correlation_strength.toFixed(2)}
                            </span>
                          </div>
                          <span className="font-mono text-[10px] text-slate-500">{cor.correlation_id}</span>
                        </div>
                        <p className="text-slate-200">{cor.explanation}</p>
                        <div className="grid gap-2 sm:grid-cols-2">
                          <div className="rounded border border-emerald-500/20 bg-emerald-500/5 p-2.5">
                            <p className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-emerald-300">
                              Observed Facts
                            </p>
                            <ul className="list-disc space-y-1 pl-3.5 text-[11px] text-slate-300">
                              {cor.observed_facts.map((fact, i) => (
                                <li key={i}>{fact}</li>
                              ))}
                            </ul>
                          </div>
                          <div className="rounded border border-amber-500/20 bg-amber-500/5 p-2.5">
                            <p className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-amber-300">
                              Inferred Relationships
                            </p>
                            <ul className="list-disc space-y-1 pl-3.5 text-[11px] text-slate-300">
                              {cor.inferred_relationships.map((inf, i) => (
                                <li key={i}>{inf}</li>
                              ))}
                            </ul>
                          </div>
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          {cor.evidence_ids.slice(0, 8).map((eid) => (
                            <button
                              key={eid}
                              onClick={() => onSelectEvidence(eid)}
                              className="rounded border border-surface-borderStrong bg-surface-card px-1.5 py-0.5 font-mono text-[10px] text-indigo-300 hover:border-indigo-400/50"
                            >
                              {eid}
                            </button>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {/* Tab E: Evidence */}
                {activeTab === "evidence" && (
                  <div className="max-h-[460px] space-y-2 overflow-y-auto pr-1">
                    {detail.evidence.map((ev) => (
                      <div
                        key={ev.id}
                        className="rounded-lg border border-surface-border bg-surface-base/80 p-3 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2">
                            {ev.level && <LevelBadge level={ev.level} />}
                            <span className="font-mono text-[11px] text-indigo-300">{ev.service}</span>
                            <span className="font-mono text-[10px] text-slate-500">
                              {formatTimestamp(ev.timestamp)}
                            </span>
                            {ev.correlation_id && (
                              <span className="rounded bg-surface-elevated px-1.5 py-0.5 font-mono text-[10px] text-slate-400">
                                {ev.correlation_id}
                              </span>
                            )}
                          </div>
                          <button
                            onClick={() => onSelectEvidence(ev.evidence_id)}
                            className="rounded border border-surface-borderStrong bg-surface-card px-2 py-0.5 font-mono text-[10px] text-indigo-300 hover:border-indigo-400/50"
                          >
                            Inspect {ev.evidence_id}
                          </button>
                        </div>
                        <p className="mt-1.5 font-mono text-[11px] text-slate-200">{ev.message}</p>
                        {ev.exception_details && (
                          <pre className="mt-1.5 overflow-x-auto rounded border border-red-500/20 bg-red-950/20 p-2 font-mono text-[10px] text-red-200">
                            {ev.exception_details}
                          </pre>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {/* Tab F: Knowledge Retrieval */}
                {activeTab === "knowledge" && (
                  <div className="space-y-3">
                    <p className="rounded-lg border border-surface-border bg-surface-base/60 px-3 py-2 text-[11px] text-slate-400">
                      Similarity scores represent <strong className="text-slate-300">TF-IDF lexical retrieval relevance</strong>, not calibrated probabilities. Sources are internal TraceLens AI troubleshooting guides.
                    </p>
                    {(analysis?.report.knowledge_sources ?? []).length > 0 ? (
                      analysis!.report.knowledge_sources.map((ks, idx) => (
                        <div
                          key={`${ks.document_id ?? idx}-${ks.chunk_index}`}
                          className="rounded-lg border border-surface-border bg-surface-base/80 p-3.5 text-xs"
                        >
                          <div className="flex flex-wrap items-start justify-between gap-2">
                            <div>
                              <h4 className="font-semibold text-slate-100">{ks.title}</h4>
                              <p className="mt-0.5 text-[11px] text-slate-500">
                                Doc #{ks.document_id ?? "—"} · chunk {ks.chunk_index} · {ks.category}
                              </p>
                            </div>
                            <span className="rounded bg-emerald-500/15 px-2 py-0.5 font-mono text-[10px] text-emerald-300">
                              Lexical sim {ks.score.toFixed(2)}
                            </span>
                          </div>
                          <p className="mt-2 leading-relaxed text-slate-300">{ks.excerpt}</p>
                        </div>
                      ))
                    ) : (
                      detail.related_knowledge.map((rk) => (
                        <div
                          key={rk.id}
                          className="rounded-lg border border-surface-border bg-surface-base/80 p-3.5 text-xs"
                        >
                          <div className="flex flex-wrap items-start justify-between gap-2">
                            <div>
                              <h4 className="font-semibold text-slate-100">{rk.title}</h4>
                              <p className="mt-0.5 text-[11px] text-slate-500">
                                Doc #{rk.id} · {rk.category}
                              </p>
                            </div>
                            <span className="rounded bg-emerald-500/15 px-2 py-0.5 font-mono text-[10px] text-emerald-300">
                              Lexical sim {rk.score.toFixed(2)}
                            </span>
                          </div>
                          <p className="mt-2 leading-relaxed text-slate-300">{rk.snippet}</p>
                        </div>
                      ))
                    )}
                  </div>
                )}

                {/* Tab G: Scoped AI Chat */}
                {activeTab === "chat" && (
                  <IncidentChatPanel
                    incidentId={detail.id}
                    history={chatHistory}
                    sending={chatSending}
                    onSend={handleSendChat}
                    onSelectEvidence={onSelectEvidence}
                  />
                )}
              </div>
            ) : null}
          </div>
        </div>
      )}

      <ConfirmDialog
        open={confirmRerunOpen}
        title="Re-run Root Cause Analysis?"
        description="Re-running RCA will make a new request to the configured Groq model (or deterministic fallback if unavailable) and save a new persisted investigation version."
        confirmLabel="Re-run RCA"
        tone="primary"
        loading={analyzing}
        onConfirm={() => handleInvestigate(true)}
        onCancel={() => setConfirmRerunOpen(false)}
      />
    </div>
  );
}
