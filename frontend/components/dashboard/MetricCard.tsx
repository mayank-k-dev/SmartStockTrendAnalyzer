"use client";

import type { ReactNode } from "react";

interface MetricCardProps {
  label: string;
  value: string;
  sublabel?: string;
  tone?: "default" | "positive" | "negative" | "gold" | "muted";
  icon?: ReactNode;
  badge?: ReactNode;
}

const TONE_CLASSES: Record<NonNullable<MetricCardProps["tone"]>, string> = {
  default: "text-[#f4efe6]",
  positive: "text-[#7ad0a0]",
  negative: "text-[#e58b8b]",
  gold: "text-[#ead5ad]",
  muted: "text-[#b5afa4]",
};

/**
 * Financial KPI card with subtle hairline hover lift and tabular monospace figures.
 */
export function MetricCard({
  label,
  value,
  sublabel,
  tone = "default",
  icon,
  badge,
}: MetricCardProps) {
  return (
    <div className="panel-obsidian group rounded-2xl p-5 transition-all duration-300 hover:border-[#ead5ad]/30 hover:-translate-y-0.5">
      <div className="flex items-start justify-between gap-2">
        <span className="font-mono-tech text-[11px] uppercase tracking-[0.18em] text-[#9b958a]">
          {label}
        </span>
        {icon ? (
          <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#ead5ad]/15 bg-[#0c0e13] text-[#c8a464] transition-colors group-hover:border-[#ead5ad]/35">
            {icon}
          </span>
        ) : null}
      </div>

      <div className="mt-3 flex items-baseline justify-between gap-2">
        <p className={`font-mono-tech text-2xl font-semibold tabular-nums ${TONE_CLASSES[tone]}`}>
          {value}
        </p>
        {badge}
      </div>

      {sublabel ? (
        <p className="mt-2 truncate text-xs text-[#8d887e]" title={sublabel}>
          {sublabel}
        </p>
      ) : null}
    </div>
  );
}
