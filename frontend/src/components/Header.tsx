import { Cpu, Menu, RefreshCw, Search, Server, UploadCloud } from "lucide-react";
import type { HealthResponse, LLMStatusResponse } from "../types";

interface HeaderProps {
  searchQuery: string;
  onSearchChange: (val: string) => void;
  onSearchSubmit: () => void;
  onOpenMenu: () => void;
  onOpenUpload: () => void;
  onRefresh: () => void;
  health: HealthResponse | null;
  healthError: boolean;
  llmStatus: LLMStatusResponse | null;
  onNavigateSettings: () => void;
}

export function Header({
  searchQuery,
  onSearchChange,
  onSearchSubmit,
  onOpenMenu,
  onOpenUpload,
  onRefresh,
  health,
  healthError,
  llmStatus,
  onNavigateSettings,
}: HeaderProps) {
  const backendHealthy = health?.status === "ok" && !healthError;
  const groqActive = llmStatus?.mode === "groq" && llmStatus?.available;

  return (
    <header className="sticky top-0 z-30 flex h-16 w-full min-w-0 shrink-0 items-center justify-between gap-2 border-b border-surface-border bg-surface-sidebar/95 px-3 backdrop-blur-md sm:gap-3 sm:px-6">
      <div className="flex min-w-0 flex-1 items-center gap-3">
        <button
          onClick={onOpenMenu}
          className="rounded-lg border border-surface-border p-2 text-slate-300 hover:bg-surface-elevated lg:hidden"
          aria-label="Open navigation"
        >
          <Menu className="h-4 w-4" />
        </button>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            onSearchSubmit();
          }}
          className="relative min-w-0 max-w-md flex-1"
        >
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search logs, services, trace IDs..."
            className="w-full min-w-0 rounded-lg border border-surface-border bg-surface-base/90 py-2 pl-9 pr-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-indigo-500/60 focus:outline-none focus:ring-2 focus:ring-indigo-500/15"
          />
        </form>
      </div>

      <div className="flex shrink-0 items-center gap-2">
        <button
          onClick={onNavigateSettings}
          title="View backend health & settings"
          className={`hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium transition md:inline-flex ${
            backendHealthy
              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300 hover:bg-emerald-500/15"
              : "border-red-500/35 bg-red-500/10 text-red-300 hover:bg-red-500/15"
          }`}
        >
          <Server className="h-3.5 w-3.5" />
          <span className={`h-1.5 w-1.5 rounded-full ${backendHealthy ? "bg-emerald-400" : "bg-red-400"}`} />
          {backendHealthy ? "Backend Online" : "Backend Offline"}
        </button>

        <button
          onClick={onNavigateSettings}
          title="AI Provider status (no automatic Groq call on load)"
          className={`hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium transition sm:inline-flex ${
            groqActive
              ? "border-indigo-500/35 bg-indigo-500/10 text-indigo-200 hover:bg-indigo-500/15"
              : "border-amber-500/30 bg-amber-500/10 text-amber-300 hover:bg-amber-500/15"
          }`}
        >
          <Cpu className="h-3.5 w-3.5" />
          {groqActive ? "Groq Ready" : "Fallback Mode"}
        </button>

        <button
          onClick={onRefresh}
          title="Refresh data from backend"
          aria-label="Refresh data"
          className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-surface-border bg-surface-card text-slate-300 transition hover:bg-surface-elevated hover:text-slate-100"
        >
          <RefreshCw className="h-3.5 w-3.5" />
        </button>

        <button
          onClick={onOpenUpload}
          className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-400/40 bg-indigo-500/20 px-3 py-1.5 text-xs font-semibold text-indigo-100 transition hover:bg-indigo-500/30"
        >
          <UploadCloud className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Upload Logs</span>
        </button>
      </div>
    </header>
  );
}
