import { useRef, useState } from "react";
import { AlertCircle, CheckCircle2, FileText, Loader2, UploadCloud, X } from "lucide-react";
import { api } from "../services/api";
import type { LogUploadResponse } from "../types";
import { formatBytes } from "../utils/format";

interface LogUploadModalProps {
  open: boolean;
  onClose: () => void;
  onUploaded: (result: LogUploadResponse) => void;
}

const ACCEPTED = ".log,.txt,.csv,.json,.jsonl";

export function LogUploadModal({ open, onClose, onUploaded }: LogUploadModalProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadStage, setUploadStage] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<LogUploadResponse | null>(null);

  if (!open) return null;

  const resetAndClose = () => {
    setSelectedFile(null);
    setError(null);
    setResult(null);
    setDragging(false);
    onClose();
  };

  const handleUpload = async () => {
    if (!selectedFile) return;
    setUploading(true);
    setUploadStage("Uploading and validating file format...");
    setError(null);
    setResult(null);
    const stageTimer = window.setTimeout(() => {
      setUploadStage("Parsing records, detecting anomalies, and correlating incidents...");
    }, 350);
    try {
      const resp = await api.uploadLogFile(selectedFile);
      setResult(resp);
      onUploaded(resp);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      window.clearTimeout(stageTimer);
      setUploadStage("");
      setUploading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="panel-card w-full max-w-lg overflow-hidden border-surface-borderStrong bg-surface-card">
        <div className="flex items-center justify-between border-b border-surface-border px-5 py-4">
          <div>
            <h2 className="text-base font-semibold text-slate-100">Upload Application Logs</h2>
            <p className="mt-0.5 text-xs text-slate-400">
              Supports <span className="font-mono text-slate-300">.log</span>,{" "}
              <span className="font-mono text-slate-300">.txt</span>,{" "}
              <span className="font-mono text-slate-300">.csv</span>,{" "}
              <span className="font-mono text-slate-300">.json</span>,{" "}
              <span className="font-mono text-slate-300">.jsonl</span> (max 10 MB)
            </p>
          </div>
          <button
            onClick={resetAndClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-surface-elevated hover:text-slate-200"
            aria-label="Close upload dialog"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-4 p-5">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              const file = e.dataTransfer.files?.[0];
              if (file) {
                setSelectedFile(file);
                setError(null);
                setResult(null);
              }
            }}
            onClick={() => inputRef.current?.click()}
            className={`cursor-pointer rounded-xl border-2 border-dashed p-7 text-center transition ${
              dragging
                ? "border-sky-400 bg-sky-500/10"
                : "border-surface-borderStrong bg-surface-base/60 hover:border-sky-500/50 hover:bg-surface-elevated/50"
            }`}
          >
            <input
              ref={inputRef}
              type="file"
              accept={ACCEPTED}
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) {
                  setSelectedFile(file);
                  setError(null);
                  setResult(null);
                }
              }}
            />
            <UploadCloud className="mx-auto mb-2.5 h-8 w-8 text-sky-400" />
            <p className="text-sm font-medium text-slate-200">
              {selectedFile ? "Replace selected file" : "Drop a log file here or click to browse"}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              Logs are parsed into structured records with stable Evidence IDs. Malformed lines are preserved.
            </p>
          </div>

          {selectedFile && (
            <div className="flex items-center justify-between rounded-lg border border-surface-border bg-surface-elevated/70 px-3.5 py-2.5">
              <div className="flex items-center gap-2.5 overflow-hidden">
                <FileText className="h-4 w-4 shrink-0 text-sky-400" />
                <span className="truncate font-mono text-xs text-slate-200">{selectedFile.name}</span>
              </div>
              <span className="shrink-0 font-mono text-xs text-slate-400">
                {formatBytes(selectedFile.size)}
              </span>
            </div>
          )}

          {uploading && (
            <div className="rounded-lg border border-indigo-500/30 bg-indigo-500/10 px-3.5 py-2.5 text-xs text-indigo-200">
              <div className="flex items-center gap-2">
                <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-300" />
                <span>{uploadStage || "Ingesting logs..."}</span>
              </div>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-surface-base">
                <div className="h-full w-2/3 animate-pulse rounded-full bg-indigo-400" />
              </div>
            </div>
          )}

          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-red-500/35 bg-red-500/10 p-3 text-xs text-red-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
              <span>{error}</span>
            </div>
          )}

          {result && (
            <div className="rounded-lg border border-emerald-500/35 bg-emerald-500/10 p-3.5 text-xs text-emerald-100">
              <div className="flex items-center gap-2 font-semibold text-emerald-300">
                <CheckCircle2 className="h-4 w-4" />
                Ingestion Complete
              </div>
              <p className="mt-1 text-emerald-100/90">{result.message}</p>
              <div className="mt-2 flex flex-wrap gap-3 font-mono text-[11px] text-emerald-200">
                <span>Parsed: {result.file.parsed_count}</span>
                <span>Malformed: {result.file.malformed_count}</span>
                <span>Anomalies: {result.anomalies_detected}</span>
                <span>Incidents: {result.incidents_created}</span>
              </div>
            </div>
          )}
        </div>

        <div className="flex items-center justify-end gap-2.5 border-t border-surface-border px-5 py-3.5">
          <button
            onClick={resetAndClose}
            className="rounded-lg border border-surface-border px-3.5 py-2 text-xs font-medium text-slate-300 hover:bg-surface-elevated"
          >
            {result ? "Done" : "Cancel"}
          </button>
          {!result && (
            <button
              onClick={handleUpload}
              disabled={!selectedFile || uploading}
              className="inline-flex items-center gap-1.5 rounded-lg border border-sky-400/40 bg-sky-500/20 px-4 py-2 text-xs font-semibold text-sky-100 transition hover:bg-sky-500/30 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {uploading ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Ingesting...
                </>
              ) : (
                <>
                  <UploadCloud className="h-3.5 w-3.5" />
                  Ingest & Parse
                </>
              )}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
