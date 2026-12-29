import type { LucideIcon } from "lucide-react";

interface StatCardProps {
  label: string;
  value: string | number;
  hint?: string;
  icon: LucideIcon;
  tone?: "default" | "danger" | "warning" | "accent" | "success";
  onClick?: () => void;
}

const TONE_MAP = {
  default: {
    iconWrap: "border-slate-700/80 bg-slate-800/70 text-slate-200",
    glow: "from-slate-500/10",
    value: "text-slate-100",
  },
  accent: {
    iconWrap: "border-sky-500/30 bg-sky-500/10 text-sky-300",
    glow: "from-sky-500/12",
    value: "text-sky-100",
  },
  danger: {
    iconWrap: "border-red-500/30 bg-red-500/10 text-red-300",
    glow: "from-red-500/12",
    value: "text-red-100",
  },
  warning: {
    iconWrap: "border-amber-500/30 bg-amber-500/10 text-amber-300",
    glow: "from-amber-500/12",
    value: "text-amber-100",
  },
  success: {
    iconWrap: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
    glow: "from-emerald-500/12",
    value: "text-emerald-100",
  },
};

export function StatCard({ label, value, hint, icon: Icon, tone = "default", onClick }: StatCardProps) {
  const styles = TONE_MAP[tone];
  const interactive = Boolean(onClick);
  return (
    <div
      onClick={onClick}
      role={interactive ? "button" : undefined}
      tabIndex={interactive ? 0 : undefined}
      onKeyDown={
        interactive
          ? (e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                onClick?.();
              }
            }
          : undefined
      }
      className={`panel-card relative overflow-hidden p-5 transition-all duration-200 ${
        interactive ? "cursor-pointer hover:border-surface-borderStrong hover:bg-surface-elevated/90" : ""
      }`}
    >
      <div className={`pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r ${styles.glow} via-transparent to-transparent`} />
      <div className="flex items-start justify-between gap-2.5">
        <div className="min-w-0 space-y-1.5">
          <p className="truncate text-[10px] font-semibold uppercase tracking-wider text-slate-400">{label}</p>
          <p className={`font-mono text-2xl font-semibold tracking-tight ${styles.value}`}>{value}</p>
          {hint && <p className="truncate text-[11px] text-slate-400">{hint}</p>}
        </div>
        <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border ${styles.iconWrap}`}>
          <Icon className="h-4 w-4" />
        </div>
      </div>
    </div>
  );
}
