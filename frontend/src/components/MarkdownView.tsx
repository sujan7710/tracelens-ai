import React from "react";

/**
 * Lightweight, dependency-free markdown renderer for internal Knowledge Base runbooks
 * and assistant messages. Never uses dangerouslySetInnerHTML.
 */
function renderInline(text: string): React.ReactNode[] {
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("`") && part.endsWith("`")) {
      return (
        <code
          key={idx}
          className="rounded border border-surface-borderStrong bg-surface-elevated px-1.5 py-0.5 font-mono text-[11px] text-indigo-200"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("**") && part.endsWith("**")) {
      return (
        <strong key={idx} className="font-semibold text-slate-100">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

export function MarkdownView({ content }: { content: string }) {
  const lines = (content || "").split(/\r?\n/);
  const blocks: React.ReactNode[] = [];
  let listItems: string[] = [];
  let listOrdered = false;

  const flushList = (key: string) => {
    if (listItems.length === 0) return;
    if (listOrdered) {
      blocks.push(
        <ol key={key} className="list-decimal space-y-1.5 pl-5 text-xs leading-relaxed text-slate-300">
          {listItems.map((item, i) => (
            <li key={i}>{renderInline(item)}</li>
          ))}
        </ol>
      );
    } else {
      blocks.push(
        <ul key={key} className="list-disc space-y-1.5 pl-5 text-xs leading-relaxed text-slate-300">
          {listItems.map((item, i) => (
            <li key={i}>{renderInline(item)}</li>
          ))}
        </ul>
      );
    }
    listItems = [];
  };

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trim();
    if (!line) {
      flushList(`list-${idx}`);
      return;
    }

    if (line.startsWith("### ")) {
      flushList(`list-${idx}`);
      blocks.push(
        <h3 key={`h3-${idx}`} className="pt-2 text-xs font-semibold uppercase tracking-wider text-indigo-300">
          {renderInline(line.slice(4))}
        </h3>
      );
      return;
    }
    if (line.startsWith("## ")) {
      flushList(`list-${idx}`);
      blocks.push(
        <h2 key={`h2-${idx}`} className="border-b border-surface-border pb-1 pt-3 text-sm font-semibold text-slate-100">
          {renderInline(line.slice(3))}
        </h2>
      );
      return;
    }
    if (line.startsWith("# ")) {
      flushList(`list-${idx}`);
      blocks.push(
        <h1 key={`h1-${idx}`} className="text-base font-semibold text-slate-100">
          {renderInline(line.slice(2))}
        </h1>
      );
      return;
    }

    const bulletMatch = line.match(/^[-*]\s+(.*)$/);
    if (bulletMatch) {
      if (listItems.length > 0 && listOrdered) flushList(`list-${idx}`);
      listOrdered = false;
      listItems.push(bulletMatch[1]);
      return;
    }

    const numMatch = line.match(/^\d+\.\s+(.*)$/);
    if (numMatch) {
      if (listItems.length > 0 && !listOrdered) flushList(`list-${idx}`);
      listOrdered = true;
      listItems.push(numMatch[1]);
      return;
    }

    flushList(`list-${idx}`);
    blocks.push(
      <p key={`p-${idx}`} className="text-xs leading-relaxed text-slate-300">
        {renderInline(line)}
      </p>
    );
  });

  flushList("list-end");

  return <div className="space-y-2.5">{blocks}</div>;
}
