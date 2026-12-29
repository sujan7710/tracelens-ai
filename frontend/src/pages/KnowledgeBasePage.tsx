import { useCallback, useEffect, useState } from "react";
import { BookOpen, FilePlus2, Search, Tag, Trash2 } from "lucide-react";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { EmptyState, ErrorBanner, LoadingState } from "../components/FeedbackStates";
import { KnowledgeUploadModal } from "../components/KnowledgeUploadModal";
import { MarkdownView } from "../components/MarkdownView";
import { PageHeader } from "../components/PageHeader";
import { useDebounce } from "../hooks/useDebounce";
import { api } from "../services/api";
import type { KnowledgeDocumentDetail, KnowledgeDocumentRead } from "../types";
import { formatBytes, formatTimestamp } from "../utils/format";

interface KnowledgeBasePageProps {
  onDataChanged: () => void;
  onNotify: (tone: "success" | "error", text: string) => void;
}

const CATEGORIES = ["all", "runbook", "security", "playbook", "postmortem", "architecture"];

export function KnowledgeBasePage({ onDataChanged, onNotify }: KnowledgeBasePageProps) {
  const [docs, setDocs] = useState<KnowledgeDocumentRead[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<KnowledgeDocumentDetail | null>(null);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [docToDelete, setDocToDelete] = useState<KnowledgeDocumentRead | null>(null);
  const [deleting, setDeleting] = useState(false);

  const debouncedQuery = useDebounce(query, 250);

  const loadDocs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await api.getKnowledge({ q: debouncedQuery, category });
      setDocs(resp.items);
      if (resp.items.length > 0 && !resp.items.some((d) => d.id === selectedId)) {
        setSelectedId(resp.items[0].id);
      } else if (resp.items.length === 0) {
        setSelectedId(null);
        setDetail(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load knowledge documents.");
    } finally {
      setLoading(false);
    }
  }, [debouncedQuery, category, selectedId]);

  useEffect(() => {
    loadDocs();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedQuery, category]);

  useEffect(() => {
    if (!selectedId) return;
    let active = true;
    api
      .getKnowledgeDetail(selectedId)
      .then((d) => {
        if (active) setDetail(d);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [selectedId]);

  const confirmDelete = async () => {
    if (!docToDelete) return;
    setDeleting(true);
    try {
      await api.deleteKnowledgeDoc(docToDelete.id);
      onNotify("success", `Deleted '${docToDelete.title}'.`);
      setDocToDelete(null);
      setSelectedId(null);
      setDetail(null);
      await loadDocs();
      onDataChanged();
    } catch (err) {
      onNotify("error", err instanceof Error ? err.message : "Failed to delete document.");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        breadcrumb="Knowledge Base"
        title="Knowledge Base"
        subtitle="Internal TraceLens AI troubleshooting guides indexed with chunked TF-IDF retrieval for RAG investigation."
        actions={
          <button
            onClick={() => setUploadOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-400/40 bg-indigo-500/20 px-3.5 py-2 text-xs font-semibold text-indigo-100 hover:bg-indigo-500/30"
          >
            <FilePlus2 className="h-3.5 w-3.5" />
            Upload Runbook
          </button>
        }
      />

      <div className="panel-card flex flex-wrap items-center gap-3 p-4">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search troubleshooting guides (e.g., hikari pool, jwt rotation, timeout)..."
            className="w-full rounded-lg border border-surface-border bg-surface-base py-2 pl-9 pr-3 text-xs text-slate-100 placeholder:text-slate-500 focus:border-indigo-500/60 focus:outline-none"
          />
        </div>
        <div className="flex flex-wrap gap-1.5">
          {CATEGORIES.map((cat) => (
            <button
              key={cat}
              onClick={() => setCategory(cat)}
              className={`rounded-md border px-2.5 py-1.5 text-xs font-medium capitalize transition ${
                category === cat
                  ? "border-indigo-500/45 bg-indigo-500/15 text-indigo-200"
                  : "border-surface-border bg-surface-base text-slate-400 hover:text-slate-200"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={loadDocs} />}

      {loading && docs.length === 0 ? (
        <LoadingState label="Loading knowledge documents..." />
      ) : docs.length === 0 ? (
        <EmptyState
          icon={BookOpen}
          title="No matching knowledge documents"
          description="Upload markdown, text, or JSON troubleshooting runbooks to assist root cause investigation."
        />
      ) : (
        <div className="grid gap-5 xl:grid-cols-12">
          <div className="space-y-3 xl:col-span-5">
            {docs.map((doc) => {
              const selected = doc.id === selectedId;
              return (
                <button
                  key={doc.id}
                  onClick={() => setSelectedId(doc.id)}
                  className={`panel-card w-full p-4 text-left transition ${
                    selected
                      ? "border-indigo-500/55 bg-surface-elevated/95 ring-1 ring-indigo-500/25"
                      : "hover:border-surface-borderStrong hover:bg-surface-elevated/50"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="rounded border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-indigo-300">
                      {doc.category}
                    </span>
                    {doc.score !== null && (
                      <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[10px] text-emerald-300">
                        Lexical sim {doc.score.toFixed(2)}
                      </span>
                    )}
                  </div>
                  <h3 className="mt-2 text-sm font-semibold text-slate-100">{doc.title}</h3>
                  <p className="mt-1 line-clamp-2 text-xs text-slate-400">{doc.preview}</p>
                  <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                    <span>{formatBytes(doc.file_size)}</span>
                    <span>·</span>
                    <span className="capitalize">
                      {doc.source_type === "seed" ? "Internal guide" : "Uploaded"}
                    </span>
                    {doc.filename && (
                      <>
                        <span>·</span>
                        <span className="font-mono text-slate-400">{doc.filename}</span>
                      </>
                    )}
                  </div>
                </button>
              );
            })}
          </div>

          <div className="xl:col-span-7">
            {detail ? (
              <div className="panel-card space-y-4 p-5">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-surface-border pb-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-indigo-300">
                        {detail.category}
                      </span>
                      <span className="text-xs text-slate-500">
                        {detail.source_type === "seed" ? "Internal TraceLens guide" : "User-uploaded document"} · Updated {formatTimestamp(detail.updated_at)}
                      </span>
                    </div>
                    <h2 className="text-lg font-semibold text-slate-100">{detail.title}</h2>
                    {detail.tags.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5 pt-1">
                        <Tag className="h-3 w-3 text-slate-500" />
                        {detail.tags.map((t) => (
                          <span
                            key={t}
                            className="rounded border border-surface-borderStrong bg-surface-base px-2 py-0.5 font-mono text-[10px] text-slate-300"
                          >
                            {t}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                  <button
                    onClick={() => setDocToDelete(detail)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-1.5 text-xs font-medium text-red-200 hover:bg-red-500/20"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete
                  </button>
                </div>

                <div className="max-h-[540px] overflow-y-auto rounded-xl border border-surface-border bg-surface-base p-5">
                  <MarkdownView content={detail.content} />
                </div>
              </div>
            ) : null}
          </div>
        </div>
      )}

      <KnowledgeUploadModal
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onCreated={async (doc) => {
          setSelectedId(doc.id);
          await loadDocs();
          onDataChanged();
          onNotify("success", `Added '${doc.title}' to Knowledge Base.`);
        }}
      />

      <ConfirmDialog
        open={Boolean(docToDelete)}
        title="Delete Knowledge Document?"
        description={
          docToDelete
            ? `Remove '${docToDelete.title}' from SQLite and TF-IDF RAG indexing?`
            : ""
        }
        confirmLabel="Delete Document"
        tone="danger"
        loading={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setDocToDelete(null)}
      />
    </div>
  );
}
