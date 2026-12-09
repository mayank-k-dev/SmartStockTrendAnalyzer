"use client";

interface SourceBadgeProps {
  sourceLabel: string;
}

/**
 * Clearly marks whether metrics came from Live Yahoo Finance, Saved CSV,
 * SQLite storage, Uploaded CSV, or Deterministic Sample Data.
 */
export function SourceBadge({ sourceLabel }: SourceBadgeProps) {
  const lower = sourceLabel.toLowerCase();
  let classes = "border-[#ead5ad]/30 bg-[#ead5ad]/10 text-[#ead5ad]";
  const tag = sourceLabel;

  if (lower.includes("live") || lower.includes("yfinance")) {
    classes = "border-[#68b88a]/40 bg-[#68b88a]/15 text-[#7ad0a0]";
  } else if (lower.includes("sample") || lower.includes("synthetic")) {
    classes = "border-[#d4a656]/40 bg-[#d4a656]/15 text-[#ead5ad]";
  } else if (lower.includes("sqlite")) {
    classes = "border-sky-400/35 bg-sky-400/12 text-sky-200";
  } else if (lower.includes("csv") || lower.includes("uploaded")) {
    classes = "border-amber-300/35 bg-amber-300/12 text-amber-200";
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 font-mono-tech text-[11px] tracking-wide ${classes}`}
      title={sourceLabel}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
      {tag}
    </span>
  );
}
