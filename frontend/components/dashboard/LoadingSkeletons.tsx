"use client";

export function DashboardKpiSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {Array.from({ length: count }).map((_, idx) => (
        <div
          key={idx}
          className="panel-obsidian animate-pulse rounded-2xl p-5"
          aria-hidden="true"
        >
          <div className="h-3 w-24 rounded bg-white/10" />
          <div className="mt-4 h-7 w-32 rounded bg-[#ead5ad]/15" />
          <div className="mt-3 h-3 w-20 rounded bg-white/5" />
        </div>
      ))}
    </div>
  );
}

export function ChartSkeleton({ heightClass = "h-[340px]" }: { heightClass?: string }) {
  return (
    <div
      className={`panel-obsidian flex ${heightClass} w-full animate-pulse flex-col justify-between rounded-2xl p-6`}
      aria-label="Loading chart"
    >
      <div className="flex items-center justify-between">
        <div className="h-4 w-48 rounded bg-white/10" />
        <div className="h-4 w-24 rounded bg-[#ead5ad]/15" />
      </div>
      <div className="flex flex-1 items-end gap-2 pt-8">
        {Array.from({ length: 18 }).map((_, idx) => (
          <div
            key={idx}
            className="flex-1 rounded-t bg-[#ead5ad]/10"
            style={{ height: `${28 + ((idx * 17) % 60)}%` }}
          />
        ))}
      </div>
    </div>
  );
}

export function TableSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div className="panel-obsidian animate-pulse rounded-2xl p-5" aria-hidden="true">
      <div className="h-4 w-40 rounded bg-white/10" />
      <div className="mt-4 space-y-2.5">
        {Array.from({ length: rows }).map((_, idx) => (
          <div key={idx} className="h-8 w-full rounded bg-white/5" />
        ))}
      </div>
    </div>
  );
}
