import { useState } from "react";
import { AlertCircle, BookPlus, Loader2, X } from "lucide-react";
import { api } from "../services/api";
import type { KnowledgeDocumentRead } from "../types";

interface KnowledgeUploadModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: (doc: KnowledgeDocumentRead) => void;
}

export function KnowledgeUploadModal({ open, onClose, onCreated }: KnowledgeUploadModalProps) {
  const [mode, setMode] = useState<"file" | "text">("file");
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("runbook");
  const [tags, setTags] = useState("");
  const [content, setContent] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const resetAndClose = () => {
    setFile(null);
    setTitle("");
    setTags("");
    setContent("");
    setError(null);
    onClose();
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      let created: KnowledgeDocumentRead;
      if (mode === "file") {
        if (!file) {
          throw new Error("Please choose a .md, .txt, or .json document.");
        }
        created = await api.uploadKnowledgeDoc(file, { title, category, tags });
      } else {
        if (!title.trim() || content.trim().length < 10) {
          throw new Error("Title and at least 10 characters of content are required.");
        }
        created = await api.createKnowledgeDoc({
          title: title.trim(),
          category,
          tags: tags
            .split(",")
            .map((t) => t.trim())
            .filter(Boolean),
          content: content.trim(),
          content_type: "markdown",
        });
      }
      onCreated(created);
      resetAndClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save knowledge document.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <form
        onSubmit={handleSubmit}
        className="panel-card w-full max-w-lg overflow-hidden border-surface-borderStrong bg-surface-card"
      >
        <div className="flex items-center justify-between border-b border-surface-border px-5 py-4">
          <div className="flex items-center gap-2">
            <BookPlus className="h-4 w-4 text-sky-400" />
            <h2 className="text-base font-semibold text-slate-100">Add Knowledge Document</h2>
          </div>
          <button
            type="button"
            onClick={resetAndClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-surface-elevated hover:text-slate-200"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-4 p-5">
          <div className="inline-flex rounded-lg border border-surface-border bg-surface-base p-1">
            {(["file", "text"] as const).map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => setMode(tab)}
                className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                  mode === tab ? "bg-surface-elevated text-sky-200" : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {tab === "file" ? "Upload File" : "Paste Content"}
              </button>
            ))}
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">Title</label>
              <input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Redis Failover Runbook"
                className="w-full rounded-lg border border-surface-border bg-surface-base px-3 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-sky-500/50 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">Category</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-lg border border-surface-border bg-surface-base px-3 py-2 text-xs text-slate-100 focus:border-sky-500/50 focus:outline-none"
              >
                <option value="runbook">Runbook</option>
                <option value="security">Security</option>
                <option value="playbook">Playbook</option>
                <option value="postmortem">Postmortem</option>
                <option value="architecture">Architecture</option>
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-400">
              Tags (comma-separated)
            </label>
            <input
              value={tags}
              onChange={(e) => setTags(e.target.value)}
              placeholder="database, latency, timeout"
              className="w-full rounded-lg border border-surface-border bg-surface-base px-3 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-sky-500/50 focus:outline-none"
            />
          </div>

          {mode === "file" ? (
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">
                Document (.md, .txt, .json)
              </label>
              <input
                type="file"
                accept=".md,.markdown,.txt,.json"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="w-full rounded-lg border border-surface-border bg-surface-base px-3 py-2 text-xs text-slate-300 file:mr-3 file:rounded file:border-0 file:bg-sky-500/20 file:px-2.5 file:py-1 file:text-xs file:font-medium file:text-sky-200 hover:file:bg-sky-500/30"
              />
            </div>
          ) : (
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">Markdown Content</label>
              <textarea
                rows={6}
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="# Runbook Title&#10;&#10;## Symptoms&#10;..."
                className="w-full rounded-lg border border-surface-border bg-surface-base px-3 py-2 font-mono text-xs text-slate-100 placeholder:text-slate-500 focus:border-sky-500/50 focus:outline-none"
              />
            </div>
          )}

          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-red-500/35 bg-red-500/10 p-3 text-xs text-red-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
              <span>{error}</span>
            </div>
          )}
        </div>

        <div className="flex items-center justify-end gap-2.5 border-t border-surface-border px-5 py-3.5">
          <button
            type="button"
            onClick={resetAndClose}
            className="rounded-lg border border-surface-border px-3.5 py-2 text-xs font-medium text-slate-300 hover:bg-surface-elevated"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-1.5 rounded-lg border border-sky-400/40 bg-sky-500/20 px-4 py-2 text-xs font-semibold text-sky-100 hover:bg-sky-500/30 disabled:opacity-50"
          >
            {submitting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            Save Document
          </button>
        </div>
      </form>
    </div>
  );
}
