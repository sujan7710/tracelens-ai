import { useEffect, useRef, useState } from "react";
import { Loader2, MessageSquare, Send } from "lucide-react";
import type { InvestigationChatMessageRead } from "../../types";
import { MarkdownView } from "../MarkdownView";

interface IncidentChatPanelProps {
  incidentId: number;
  history: InvestigationChatMessageRead[];
  sending: boolean;
  onSend: (question: string) => Promise<void>;
  onSelectEvidence: (evidenceId: string) => void;
}

const SUGGESTED_QUESTIONS = [
  "What happened before this failure?",
  "What is the most likely root cause?",
  "Which services were affected?",
  "Which logs support this conclusion?",
  "What should I fix first?",
  "How can I prevent this incident?",
];

export function IncidentChatPanel({
  incidentId,
  history,
  sending,
  onSend,
  onSelectEvidence,
}: IncidentChatPanelProps) {
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [history]);

  const submit = async (text?: string) => {
    const q = (text ?? input).trim();
    if (!q || sending) return;
    await onSend(q);
    if (!text) setInput("");
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-1.5">
        {SUGGESTED_QUESTIONS.map((q) => (
          <button
            key={q}
            type="button"
            disabled={sending}
            onClick={() => submit(q)}
            className="rounded-full border border-surface-borderStrong bg-surface-base px-2.5 py-1 text-[11px] text-slate-300 transition hover:border-indigo-400/50 hover:text-indigo-200 disabled:opacity-50"
          >
            {q}
          </button>
        ))}
      </div>

      <div className="max-h-[380px] space-y-3 overflow-y-auto rounded-xl border border-surface-border bg-surface-base/80 p-4">
        {history.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-10 text-center">
            <MessageSquare className="mb-2 h-6 w-6 text-slate-600" />
            <p className="text-xs font-medium text-slate-300">
              Scoped Incident Assistant — Incident #{incidentId}
            </p>
            <p className="mt-1 max-w-md text-[11px] text-slate-500">
              Ask questions strictly grounded in this incident&apos;s stored logs, anomalies, correlations, and retrieved runbooks. Conversation history is isolated per incident.
            </p>
          </div>
        ) : (
          history.map((msg) => (
            <div
              key={msg.id}
              className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-[88%] space-y-2 rounded-xl px-4 py-3 text-xs ${
                  msg.role === "user"
                    ? "border border-indigo-500/35 bg-indigo-500/15 text-indigo-100"
                    : "border border-surface-borderStrong bg-surface-card text-slate-200"
                }`}
              >
                {msg.role === "assistant" ? (
                  <MarkdownView content={msg.content} />
                ) : (
                  <p className="leading-relaxed">{msg.content}</p>
                )}

                {msg.role === "assistant" && (
                  <div className="flex flex-wrap items-center gap-1.5 border-t border-surface-border pt-2 text-[10px]">
                    <span
                      className={`rounded border px-1.5 py-0.5 font-semibold uppercase tracking-wider ${
                        msg.analysis_source === "groq"
                          ? "border-indigo-500/35 bg-indigo-500/15 text-indigo-200"
                          : "border-amber-500/30 bg-amber-500/10 text-amber-300"
                      }`}
                    >
                      {msg.analysis_source === "groq" ? "Groq LLM" : "Deterministic Fallback"}
                    </span>
                    {msg.model_used && (
                      <span className="font-mono text-slate-500">{msg.model_used}</span>
                    )}
                    {msg.evidence_ids.map((eid) => (
                      <button
                        key={eid}
                        type="button"
                        onClick={() => onSelectEvidence(eid)}
                        className="rounded border border-surface-borderStrong bg-surface-base px-1.5 py-0.5 font-mono text-indigo-300 transition hover:border-indigo-400/50 hover:text-indigo-200"
                      >
                        {eid}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))
        )}

        {sending && (
          <div className="flex justify-start">
            <div className="inline-flex items-center gap-2 rounded-xl border border-surface-borderStrong bg-surface-card px-3.5 py-2.5 text-xs text-slate-400">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-400" />
              Analyzing incident evidence...
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
        className="flex gap-2"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={`Ask a question about Incident #${incidentId}...`}
          aria-label="Ask incident assistant"
          className="flex-1 rounded-lg border border-surface-border bg-surface-base px-3.5 py-2.5 text-xs text-slate-100 placeholder:text-slate-500 focus:border-indigo-500/60 focus:outline-none"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-400/40 bg-indigo-500/20 px-4 py-2.5 text-xs font-semibold text-indigo-100 transition hover:bg-indigo-500/30 disabled:opacity-50"
        >
          {sending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
          Send
        </button>
      </form>
    </div>
  );
}
