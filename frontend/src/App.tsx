import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { EvidenceModal } from "./components/EvidenceModal";
import { LoadingState } from "./components/FeedbackStates";
import { LogUploadModal } from "./components/LogUploadModal";
import { ToastContainer, type ToastMessage } from "./components/Toast";
import { AppLayout } from "./layouts/AppLayout";
import { api } from "./services/api";
import type {
  AnomalyFindingRead,
  HealthResponse,
  IncidentRead,
  LLMStatusResponse,
  OverviewAnalyticsResponse,
  PageKey,
} from "./types";

const OverviewPage = lazy(() =>
  import("./pages/OverviewPage").then((m) => ({ default: m.OverviewPage }))
);
const IncidentsPage = lazy(() =>
  import("./pages/IncidentsPage").then((m) => ({ default: m.IncidentsPage }))
);
const LogExplorerPage = lazy(() =>
  import("./pages/LogExplorerPage").then((m) => ({ default: m.LogExplorerPage }))
);
const KnowledgeBasePage = lazy(() =>
  import("./pages/KnowledgeBasePage").then((m) => ({ default: m.KnowledgeBasePage }))
);
const SettingsPage = lazy(() =>
  import("./pages/SettingsPage").then((m) => ({ default: m.SettingsPage }))
);

export function App() {
  const initialParams = new URLSearchParams(window.location.search);
  const rawPage = initialParams.get("page") as PageKey | null;
  const validPages: PageKey[] = ["overview", "incidents", "logs", "knowledge", "settings"];
  const initPage: PageKey = rawPage && validPages.includes(rawPage) ? rawPage : "overview";
  const initIncident = initialParams.get("incident") ? Number(initialParams.get("incident")) : null;

  const [activePage, setActivePage] = useState<PageKey>(initPage);
  const [globalSearch, setGlobalSearch] = useState("");
  const [logSearch, setLogSearch] = useState("");
  const [logLevel, setLogLevel] = useState("ALL");
  const [logAnomaliesOnly, setLogAnomaliesOnly] = useState(false);
  const [selectedIncidentId, setSelectedIncidentId] = useState<number | null>(
    initIncident && Number.isFinite(initIncident) ? initIncident : null
  );
  const [uploadOpen, setUploadOpen] = useState(false);
  const [evidenceId, setEvidenceId] = useState<string | null>(null);
  const [refreshToken, setRefreshToken] = useState(0);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const [hideEphemeralNotice, setHideEphemeralNotice] = useState(false);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState(false);
  const [llmStatus, setLlmStatus] = useState<LLMStatusResponse | null>(null);
  const [overview, setOverview] = useState<OverviewAnalyticsResponse | null>(null);
  const [incidents, setIncidents] = useState<IncidentRead[]>([]);
  const [anomalyMap, setAnomalyMap] = useState<Record<number, AnomalyFindingRead[]>>({});
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [overviewError, setOverviewError] = useState<string | null>(null);

  const notify = useCallback((tone: "success" | "error", text: string) => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev, { id, tone, text }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const refreshStatus = useCallback(async (verifyLLM = false) => {
    try {
      const h = await api.getHealth();
      setHealth(h);
      setHealthError(false);
    } catch {
      setHealth(null);
      setHealthError(true);
    }
    try {
      // Never passes verify=true during background dashboard loading
      const llm = await api.getLLMStatus(verifyLLM);
      setLlmStatus(llm);
    } catch {
      setLlmStatus(null);
    }
  }, []);

  const refreshOverview = useCallback(async () => {
    setOverviewLoading(true);
    setOverviewError(null);
    try {
      const [ov, incResp] = await Promise.all([
        api.getOverviewAnalytics(),
        api.getIncidents(),
      ]);
      setOverview(ov);
      setIncidents(incResp.items);

      // Fetch real pattern-level anomalies for each incident (SQLite only — zero Groq calls)
      const pairs = await Promise.all(
        incResp.items.map(async (inc) => {
          try {
            const anms = await api.getIncidentAnomalies(inc.id);
            return [inc.id, anms] as const;
          } catch {
            return [inc.id, []] as const;
          }
        })
      );
      setAnomalyMap(Object.fromEntries(pairs));
    } catch (err) {
      setOverviewError(
        err instanceof Error
          ? `${err.message} — ensure the FastAPI backend is running on port 8000.`
          : "Unable to connect to backend API."
      );
    } finally {
      setOverviewLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshStatus(false);
    refreshOverview();
  }, [refreshStatus, refreshOverview, refreshToken]);

  const triggerGlobalRefresh = useCallback(() => {
    setRefreshToken((t) => t + 1);
  }, []);

  const handleResetDemos = useCallback(async () => {
    try {
      const res = await api.resetDemoDatasets();
      notify(
        "success",
        `Demo datasets reset (${res.seeded_files} scenarios, ${res.seeded_docs} runbooks).`
      );
      setSelectedIncidentId(null);
      triggerGlobalRefresh();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Failed to reset demo datasets.");
      throw err;
    }
  }, [notify, triggerGlobalRefresh]);

  const handleNavigate = (
    page: PageKey,
    opts?: { level?: string; anomaliesOnly?: boolean; incidentId?: number }
  ) => {
    if (page === "logs") {
      setLogLevel(opts?.level ?? "ALL");
      setLogAnomaliesOnly(Boolean(opts?.anomaliesOnly));
    }
    if (page === "incidents" && opts?.incidentId) {
      setSelectedIncidentId(opts.incidentId);
    }
    setActivePage(page);
  };

  const handleSearchSubmit = () => {
    setLogSearch(globalSearch);
    setLogLevel("ALL");
    setLogAnomaliesOnly(false);
    setActivePage("logs");
  };

  return (
    <AppLayout
      activePage={activePage}
      onNavigate={(p) => handleNavigate(p)}
      openIncidentsCount={overview?.open_incidents_count ?? 0}
      searchQuery={globalSearch}
      onSearchChange={setGlobalSearch}
      onSearchSubmit={handleSearchSubmit}
      onOpenUpload={() => setUploadOpen(true)}
      onRefresh={triggerGlobalRefresh}
      health={health}
      healthError={healthError}
      llmStatus={llmStatus}
    >
      {health?.ephemeral_storage && !hideEphemeralNotice && (
        <div className="mb-5 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-100">
          <span>
            <strong>Hosted Free Demo Notice:</strong> This deployment uses temporary SQLite storage. Uploaded files, saved RCA history, and chat threads may reset after server sleep, restart, or redeploy. The 3 demo scenarios re-seed automatically.
          </span>
          <button
            onClick={() => setHideEphemeralNotice(true)}
            className="shrink-0 rounded border border-amber-400/30 px-2 py-0.5 text-[11px] font-medium text-amber-200 hover:bg-amber-500/20"
          >
            Dismiss
          </button>
        </div>
      )}

      <Suspense fallback={<LoadingState label="Loading workspace..." />}>
        {activePage === "overview" && (
          <OverviewPage
            data={overview}
            incidents={incidents}
            anomalyMap={anomalyMap}
            health={health}
            llmStatus={llmStatus}
            loading={overviewLoading}
            error={overviewError}
            onRetry={triggerGlobalRefresh}
            onNavigate={handleNavigate}
            onOpenUpload={() => setUploadOpen(true)}
            onResetDemos={handleResetDemos}
          />
        )}

        {activePage === "incidents" && (
          <IncidentsPage
            initialSelectedId={selectedIncidentId}
            anomalyMap={anomalyMap}
            refreshToken={refreshToken}
            onDataChanged={triggerGlobalRefresh}
            onSelectEvidence={setEvidenceId}
            onNotify={notify}
          />
        )}

        {activePage === "logs" && (
          <LogExplorerPage
            initialSearch={logSearch}
            initialLevel={logLevel}
            initialAnomaliesOnly={logAnomaliesOnly}
            refreshToken={refreshToken}
            onOpenUpload={() => setUploadOpen(true)}
            onDataChanged={triggerGlobalRefresh}
            onSelectEvidence={setEvidenceId}
            onNotify={notify}
          />
        )}

        {activePage === "knowledge" && (
          <KnowledgeBasePage onDataChanged={triggerGlobalRefresh} onNotify={notify} />
        )}

        {activePage === "settings" && (
          <SettingsPage
            health={health}
            llmStatus={llmStatus}
            onRefreshStatus={async (verifyLLM) => {
              await refreshStatus(verifyLLM);
              await refreshOverview();
            }}
            onResetDemos={handleResetDemos}
            onNotify={notify}
          />
        )}
      </Suspense>

      <LogUploadModal
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onUploaded={(res) => {
          notify("success", res.message);
          triggerGlobalRefresh();
          setActivePage("logs");
        }}
      />

      <EvidenceModal evidenceId={evidenceId} onClose={() => setEvidenceId(null)} />
      <ToastContainer toasts={toasts} onDismiss={(id) => setToasts((prev) => prev.filter((t) => t.id !== id))} />
    </AppLayout>
  );
}

export default App;
