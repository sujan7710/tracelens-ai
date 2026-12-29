import { useState } from "react";
import { Header } from "../components/Header";
import { Sidebar } from "../components/Sidebar";
import type { HealthResponse, LLMStatusResponse, PageKey } from "../types";

interface AppLayoutProps {
  activePage: PageKey;
  onNavigate: (page: PageKey) => void;
  openIncidentsCount: number;
  searchQuery: string;
  onSearchChange: (val: string) => void;
  onSearchSubmit: () => void;
  onOpenUpload: () => void;
  onRefresh: () => void;
  health: HealthResponse | null;
  healthError: boolean;
  llmStatus: LLMStatusResponse | null;
  children: React.ReactNode;
}

export function AppLayout({
  activePage,
  onNavigate,
  openIncidentsCount,
  searchQuery,
  onSearchChange,
  onSearchSubmit,
  onOpenUpload,
  onRefresh,
  health,
  healthError,
  llmStatus,
  children,
}: AppLayoutProps) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);

  return (
    <div className="flex min-h-screen w-full overflow-x-hidden bg-surface-base text-slate-100">
      <Sidebar
        activePage={activePage}
        onNavigate={onNavigate}
        openIncidentsCount={openIncidentsCount}
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((c) => !c)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />
      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          searchQuery={searchQuery}
          onSearchChange={onSearchChange}
          onSearchSubmit={onSearchSubmit}
          onOpenMenu={() => setMobileOpen(true)}
          onOpenUpload={onOpenUpload}
          onRefresh={onRefresh}
          health={health}
          healthError={healthError}
          llmStatus={llmStatus}
          onNavigateSettings={() => onNavigate("settings")}
        />
        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}
