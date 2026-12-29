import {
  Activity,
  AlertTriangle,
  BookOpen,
  LayoutDashboard,
  PanelLeftClose,
  PanelLeftOpen,
  ScrollText,
  Settings,
  X,
} from "lucide-react";
import type { PageKey } from "../types";

interface SidebarProps {
  activePage: PageKey;
  onNavigate: (page: PageKey) => void;
  openIncidentsCount: number;
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const NAV_ITEMS: Array<{
  key: PageKey;
  label: string;
  icon: typeof LayoutDashboard;
  badgeKey?: "incidents";
}> = [
  { key: "overview", label: "Overview", icon: LayoutDashboard },
  { key: "incidents", label: "Incidents", icon: AlertTriangle, badgeKey: "incidents" },
  { key: "logs", label: "Log Explorer", icon: ScrollText },
  { key: "knowledge", label: "Knowledge Base", icon: BookOpen },
  { key: "settings", label: "Settings", icon: Settings },
];

export function Sidebar({
  activePage,
  onNavigate,
  openIncidentsCount,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}: SidebarProps) {
  const renderNav = (isMobile: boolean) => {
    const slim = collapsed && !isMobile;
    return (
      <div className="flex h-full flex-col border-r border-surface-border bg-surface-sidebar">
        <div className={`flex h-16 items-center border-b border-surface-border ${slim ? "justify-center px-2" : "justify-between px-4"}`}>
          <button
            onClick={() => {
              onNavigate("overview");
              onCloseMobile();
            }}
            className="flex items-center gap-2.5 text-left"
            title="TraceLens AI"
          >
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-indigo-400/35 bg-indigo-500/15 text-indigo-300">
              <Activity className="h-5 w-5" />
            </div>
            {!slim && (
              <div className="min-w-0">
                <div className="truncate text-sm font-semibold tracking-tight text-slate-100">
                  TraceLens <span className="text-indigo-400">AI</span>
                </div>
                <div className="truncate text-[10px] font-medium uppercase tracking-widest text-slate-500">
                  Observability
                </div>
              </div>
            )}
          </button>

          {isMobile && (
            <button
              onClick={onCloseMobile}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-surface-elevated hover:text-slate-200"
              aria-label="Close navigation"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>

        <nav className="flex-1 space-y-1 px-2.5 py-4" aria-label="Main navigation">
          {!slim && (
            <p className="mb-2 px-2.5 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
              Workspace
            </p>
          )}
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activePage === item.key;
            return (
              <button
                key={item.key}
                onClick={() => {
                  onNavigate(item.key);
                  onCloseMobile();
                }}
                title={slim ? item.label : undefined}
                aria-current={active ? "page" : undefined}
                className={`group relative flex w-full items-center rounded-lg px-2.5 py-2.5 text-sm font-medium transition-colors ${
                  slim ? "justify-center" : "justify-between"
                } ${
                  active
                    ? "border border-indigo-500/35 bg-indigo-500/15 text-indigo-100"
                    : "border border-transparent text-slate-400 hover:bg-surface-elevated/80 hover:text-slate-100"
                }`}
              >
                <span className="flex items-center gap-3">
                  <Icon
                    className={`h-4 w-4 shrink-0 ${
                      active ? "text-indigo-300" : "text-slate-500 group-hover:text-slate-300"
                    }`}
                  />
                  {!slim && <span className="truncate">{item.label}</span>}
                </span>

                {!slim && item.badgeKey === "incidents" && openIncidentsCount > 0 && (
                  <span className="rounded-full border border-red-500/35 bg-red-500/15 px-2 py-0.5 font-mono text-[10px] font-semibold text-red-300">
                    {openIncidentsCount}
                  </span>
                )}
                {slim && item.badgeKey === "incidents" && openIncidentsCount > 0 && (
                  <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-red-400" />
                )}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-surface-border p-3">
          {!slim && (
            <div className="mb-2.5 rounded-lg border border-surface-border bg-surface-card/80 p-3">
              <div className="flex items-center gap-2 text-[11px] font-semibold text-slate-200">
                <span className="h-1.5 w-1.5 rounded-full bg-indigo-400" />
                TraceLens AI v0.1
              </div>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-400">
                Understand incidents. Find root causes. Resolve faster.
              </p>
            </div>
          )}

          {!isMobile && (
            <button
              onClick={onToggleCollapse}
              className="flex w-full items-center justify-center gap-2 rounded-lg border border-surface-border bg-surface-card/60 px-2.5 py-2 text-xs text-slate-400 transition hover:bg-surface-elevated hover:text-slate-200"
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            >
              {collapsed ? (
                <PanelLeftOpen className="h-4 w-4" />
              ) : (
                <>
                  <PanelLeftClose className="h-4 w-4" />
                  <span>Collapse</span>
                </>
              )}
            </button>
          )}
        </div>
      </div>
    );
  };

  return (
    <>
      <aside className={`hidden shrink-0 transition-[width] duration-200 lg:block ${collapsed ? "w-[72px]" : "w-64"}`}>
        <div className="sticky top-0 h-screen">{renderNav(false)}</div>
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/70 backdrop-blur-sm" onClick={onCloseMobile} />
          <aside className="relative z-10 h-full w-64 max-w-[82vw]">{renderNav(true)}</aside>
        </div>
      )}
    </>
  );
}
