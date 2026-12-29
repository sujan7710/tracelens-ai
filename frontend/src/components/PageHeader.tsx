interface PageHeaderProps {
  title: string;
  subtitle: string;
  breadcrumb?: string;
  actions?: React.ReactNode;
}

export function PageHeader({ title, subtitle, breadcrumb, actions }: PageHeaderProps) {
  return (
    <div className="flex min-w-0 flex-wrap items-end justify-between gap-4">
      <div className="min-w-0 space-y-1">
        {breadcrumb && (
          <p className="text-[11px] font-medium uppercase tracking-widest text-slate-500">
            TraceLens AI / <span className="text-indigo-400">{breadcrumb}</span>
          </p>
        )}
        <h1 className="break-words text-2xl font-semibold tracking-tight text-slate-100">{title}</h1>
        <p className="break-words text-sm text-slate-400">{subtitle}</p>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}
