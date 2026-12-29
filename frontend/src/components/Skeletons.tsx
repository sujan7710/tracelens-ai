export function SkeletonCard() {
  return (
    <div className="panel-card animate-pulse p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 space-y-2.5">
          <div className="h-3 w-24 rounded bg-slate-800" />
          <div className="h-7 w-16 rounded bg-slate-700/80" />
          <div className="h-3 w-36 rounded bg-slate-800/80" />
        </div>
        <div className="h-10 w-10 rounded-lg bg-slate-800" />
      </div>
    </div>
  );
}

export function OverviewSkeleton() {
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        {Array.from({ length: 6 }).map((_, idx) => (
          <SkeletonCard key={idx} />
        ))}
      </div>
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="panel-card h-[320px] animate-pulse bg-surface-card/70 lg:col-span-2" />
        <div className="panel-card h-[320px] animate-pulse bg-surface-card/70" />
      </div>
    </div>
  );
}
