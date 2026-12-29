import { useCallback, useEffect, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  FileCode2,
  Filter,
  Search,
  Sparkles,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { EmptyState, ErrorBanner, LoadingState } from "../components/FeedbackStates";
import { PageHeader } from "../components/PageHeader";
import { LevelBadge } from "../components/SeverityBadge";
import { useDebounce } from "../hooks/useDebounce";
import { api } from "../services/api";
import type { LogEntryRead, LogFileRead, LogListResponse } from "../types";
import { formatBytes, formatTimestamp } from "../utils/format";

interface LogExplorerPageProps {
  initialSearch?: string;
  initialLevel?: string;
  initialAnomaliesOnly?: boolean;
  refreshToken: number;
  onOpenUpload: () => void;
  onDataChanged: () => void;
  onSelectEvidence: (evidenceId: string) => void;
  onNotify: (tone: "success" | "error", text: string) => void;
}

const LEVELS = ["ALL", "CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"];

export function LogExplorerPage({
  initialSearch = "",
  initialLevel = "ALL",
  initialAnomaliesOnly = false,
  refreshToken,
  onOpenUpload,
  onDataChanged,
  onSelectEvidence,
  onNotify,
}: LogExplorerPageProps) {
  const [search, setSearch] = useState(initialSearch);
  const [level, setLevel] = useState(initialLevel);
  const [service, setService] = useState("ALL");
  const [fileId, setFileId] = useState<string>("ALL");
  const [anomaliesOnly, setAnomaliesOnly] = useState(initialAnomaliesOnly);
  const [sort, setSort] = useState<"timestamp_desc" | "timestamp_asc" | "line_asc">("timestamp_desc");
  const [page, setPage] = useState(1);

  const [services, setServices] = useState<string[]>([]);
  const [files, setFiles] = useState<LogFileRead[]>([]);
  const [logsResp, setLogsResp] = useState<LogListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showFiles, setShowFiles] = useState(false);
  const [fileToDelete, setFileToDelete] = useState<LogFileRead | null>(null);
  const [deleting, setDeleting] = useState(false);

  const debouncedSearch = useDebounce(search, 250);

  useEffect(() => {
    setSearch(initialSearch);
    setPage(1);
  }, [initialSearch]);

  useEffect(() => {
    setLevel(initialLevel);
    setPage(1);
  }, [initialLevel]);

  useEffect(() => {
    setAnomaliesOnly(initialAnomaliesOnly);
    setPage(1);
  }, [initialAnomaliesOnly]);

  const loadMeta = useCallback(async () => {
    try {
      const [svcList, fileList] = await Promise.all([api.getServices(), api.getLogFiles()]);
      setServices(svcList);
      setFiles(fileList);
    } catch {
      // surfaced in main fetch
    }
  }, []);

  const loadLogs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await api.getLogs({
        q: debouncedSearch,
        level,
        service,
        file_id: fileId !== "ALL" ? Number(fileId) : undefined,
        anomalies_only: anomaliesOnly,
        sort,
        page,
        page_size: 25,
      });
      setLogsResp(resp);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch logs.");
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, level, service, fileId, anomaliesOnly, sort, page]);

  useEffect(() => {
    loadMeta();
  }, [loadMeta, refreshToken]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs, refreshToken]);

  const confirmDeleteFile = async () => {
    if (!fileToDelete) return;
    setDeleting(true);
    try {
      await api.deleteLogFile(fileToDelete.id);
      if (fileId === String(fileToDelete.id)) setFileId("ALL");
      onNotify("success", `Deleted '${fileToDelete.filename}' and its log records.`);
      setFileToDelete(null);
      setPage(1);
      await loadMeta();
      await loadLogs();
      onDataChanged();
    } catch (err) {
      onNotify("error", err instanceof Error ? err.message : "Failed to delete file.");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        breadcrumb="Log Explorer"
        title="Log Explorer"
        subtitle="Search, filter, sort, and inspect parsed log entries with preserved raw lines and verified Evidence IDs."
        actions={
          <>
            <button
              onClick={() => setShowFiles((s) => !s)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-surface-borderStrong bg-surface-card px-3.5 py-2 text-xs font-medium text-slate-200 hover:bg-surface-elevated"
            >
              <FileCode2 className="h-3.5 w-3.5 text-indigo-400" />
              Source Files ({files.length})
            </button>
            <button
              onClick={onOpenUpload}
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-400/40 bg-indigo-500/20 px-3.5 py-2 text-xs font-semibold text-indigo-100 hover:bg-indigo-500/30"
            >
              <UploadCloud className="h-3.5 w-3.5" />
              Upload Logs
            </button>
          </>
        }
      />

      {showFiles && (
        <div className="panel-card overflow-hidden">
          <div className="border-b border-surface-border px-4 py-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Ingested Log Sources
          </div>
          {files.length === 0 ? (
            <div className="p-4 text-xs text-slate-400">No files ingested yet.</div>
          ) : (
            <div className="divide-y divide-surface-border">
              {files.map((f) => (
                <div
                  key={f.id}
                  className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-xs"
                >
                  <div className="min-w-0 space-y-0.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="truncate font-mono font-medium text-slate-100">{f.filename}</span>
                      <span className="rounded border border-surface-borderStrong bg-surface-elevated px-1.5 py-0.5 font-mono text-[10px] uppercase text-slate-300">
                        {f.file_format}
                      </span>
                      <span className="rounded border border-indigo-500/25 bg-indigo-500/10 px-1.5 py-0.5 text-[10px] capitalize text-indigo-300">
                        {f.source_type}
                      </span>
                    </div>
                    <div className="flex flex-wrap gap-3 text-slate-400">
                      <span>{formatBytes(f.file_size)}</span>
                      <span>{f.parsed_count} parsed</span>
                      <span>{f.malformed_count} malformed</span>
                      <span className="text-red-300">{f.error_count} errors</span>
                      <span className="text-amber-300">{f.warning_count} warnings</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => {
                        setFileId(String(f.id));
                        setPage(1);
                      }}
                      className="rounded-md border border-surface-border px-2.5 py-1 text-[11px] font-medium text-slate-300 hover:bg-surface-elevated"
                    >
                      Filter
                    </button>
                    <button
                      onClick={() => setFileToDelete(f)}
                      className="rounded-md border border-red-500/25 p-1.5 text-red-300 hover:bg-red-500/15"
                      title="Delete source file"
                      aria-label={`Delete ${f.filename}`}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Filter Toolbar */}
      <div className="panel-card space-y-3 p-4">
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative min-w-[220px] flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <input
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search message, exception, correlation ID, or EV-ID..."
              className="w-full rounded-lg border border-surface-border bg-surface-base py-2 pl-9 pr-3 text-xs text-slate-100 placeholder:text-slate-500 focus:border-indigo-500/60 focus:outline-none"
            />
          </div>

          <select
            value={service}
            onChange={(e) => {
              setService(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by service"
            className="rounded-lg border border-surface-border bg-surface-base px-3 py-2 text-xs text-slate-200 focus:border-indigo-500/60 focus:outline-none"
          >
            <option value="ALL">All services</option>
            {services.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>

          <select
            value={fileId}
            onChange={(e) => {
              setFileId(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by source file"
            className="max-w-[210px] rounded-lg border border-surface-border bg-surface-base px-3 py-2 text-xs text-slate-200 focus:border-indigo-500/60 focus:outline-none"
          >
            <option value="ALL">All source files</option>
            {files.map((f) => (
              <option key={f.id} value={String(f.id)}>
                {f.filename}
              </option>
            ))}
          </select>

          <select
            value={sort}
            onChange={(e) => {
              setSort(e.target.value as "timestamp_desc" | "timestamp_asc" | "line_asc");
              setPage(1);
            }}
            aria-label="Sort logs"
            className="rounded-lg border border-surface-border bg-surface-base px-3 py-2 text-xs text-slate-200 focus:border-indigo-500/60 focus:outline-none"
          >
            <option value="timestamp_desc">Newest first</option>
            <option value="timestamp_asc">Oldest first</option>
            <option value="line_asc">File line order</option>
          </select>

          <button
            onClick={() => {
              setAnomaliesOnly((a) => !a);
              setPage(1);
            }}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium transition ${
              anomaliesOnly
                ? "border-amber-500/45 bg-amber-500/15 text-amber-200"
                : "border-surface-border bg-surface-base text-slate-400 hover:text-slate-200"
            }`}
          >
            <Sparkles className="h-3.5 w-3.5" />
            Anomalies only
          </button>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <Filter className="mr-1 h-3.5 w-3.5 text-slate-500" />
            {LEVELS.map((lvl) => (
              <button
                key={lvl}
                onClick={() => {
                  setLevel(lvl);
                  setPage(1);
                }}
                className={`rounded-md border px-2.5 py-1 font-mono text-[11px] font-medium transition ${
                  level === lvl
                    ? "border-indigo-500/45 bg-indigo-500/15 text-indigo-200"
                    : "border-surface-border bg-surface-base/70 text-slate-400 hover:border-surface-borderStrong hover:text-slate-200"
                }`}
              >
                {lvl}
              </button>
            ))}
          </div>
          {logsResp && (
            <p className="font-mono text-xs text-slate-400">
              {logsResp.total} matching record{logsResp.total === 1 ? "" : "s"}
            </p>
          )}
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={loadLogs} />}

      {loading && !logsResp ? (
        <LoadingState label="Querying parsed log records..." />
      ) : logsResp && logsResp.items.length === 0 ? (
        <EmptyState
          icon={Search}
          title="No matching log entries"
          description="Try broadening your search query, switching severity filters, or uploading a new log file."
        />
      ) : logsResp ? (
        <div className="panel-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-surface-border bg-surface-sidebar/60 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  <th className="whitespace-nowrap px-4 py-3">Timestamp</th>
                  <th className="whitespace-nowrap px-3 py-3">Severity</th>
                  <th className="whitespace-nowrap px-3 py-3">Service</th>
                  <th className="px-3 py-3">Message</th>
                  <th className="whitespace-nowrap px-3 py-3">Evidence ID</th>
                  <th className="whitespace-nowrap px-4 py-3">Correlation ID</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-border">
                {logsResp.items.map((entry: LogEntryRead) => (
                  <tr
                    key={entry.id}
                    onClick={() => onSelectEvidence(entry.evidence_id)}
                    className={`cursor-pointer transition-colors hover:bg-surface-elevated/60 ${
                      entry.is_anomaly ? "border-l-2 border-l-amber-400/80" : ""
                    }`}
                  >
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px] text-slate-400">
                      {entry.timestamp ? formatTimestamp(entry.timestamp) : entry.timestamp_raw || "unparsed"}
                    </td>
                    <td className="whitespace-nowrap px-3 py-3">
                      <LevelBadge level={entry.level} />
                    </td>
                    <td className="whitespace-nowrap px-3 py-3 font-mono text-[11px] text-indigo-300">
                      {entry.service}
                    </td>
                    <td className="max-w-lg px-3 py-3">
                      <div className="flex items-start gap-2">
                        <span className="line-clamp-2 font-mono text-[11px] text-slate-200">
                          {entry.message}
                        </span>
                        {entry.is_anomaly && (
                          <span
                            title={entry.anomaly_reason || "Flagged anomaly"}
                            className="shrink-0 rounded border border-amber-500/35 bg-amber-500/10 px-1.5 py-0.5 text-[10px] font-medium text-amber-300"
                          >
                            Anomaly
                          </span>
                        )}
                        {entry.parse_status === "malformed" && (
                          <span className="shrink-0 rounded border border-slate-500/40 bg-slate-500/15 px-1.5 py-0.5 text-[10px] text-slate-300">
                            Malformed
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="whitespace-nowrap px-3 py-3 font-mono text-[11px] text-indigo-300">
                      {entry.evidence_id}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px] text-slate-400">
                      {entry.correlation_id || "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-surface-border px-4 py-3 text-xs text-slate-400">
            <span>
              Page <span className="font-mono text-slate-200">{logsResp.page}</span> of{" "}
              <span className="font-mono text-slate-200">{logsResp.total_pages}</span>
            </span>
            <div className="flex items-center gap-2">
              <button
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="inline-flex items-center gap-1 rounded-md border border-surface-border px-2.5 py-1.5 text-slate-300 hover:bg-surface-elevated disabled:cursor-not-allowed disabled:opacity-40"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                Prev
              </button>
              <button
                disabled={page >= logsResp.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="inline-flex items-center gap-1 rounded-md border border-surface-border px-2.5 py-1.5 text-slate-300 hover:bg-surface-elevated disabled:cursor-not-allowed disabled:opacity-40"
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>
      ) : null}

      <ConfirmDialog
        open={Boolean(fileToDelete)}
        title="Delete Log Source File?"
        description={
          fileToDelete
            ? `Delete '${fileToDelete.filename}' and all ${fileToDelete.total_lines} associated log records from SQLite? This action cannot be undone.`
            : ""
        }
        confirmLabel="Delete File"
        tone="danger"
        loading={deleting}
        onConfirm={confirmDeleteFile}
        onCancel={() => setFileToDelete(null)}
      />
    </div>
  );
}
