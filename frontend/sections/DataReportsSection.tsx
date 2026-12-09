"use client";

import { Database, FileSpreadsheet, FileText } from "lucide-react";
import { SectionShell } from "@/components/SectionShell";

const STORAGE_CARDS = [
  {
    icon: Database,
    label: "SQLite Persistence",
    title: "Four Parameterized Tables",
    description:
      "Stores stock prices keyed by (symbol, date), analysis summaries, multi-stock comparisons, and hypothetical portfolio simulations with explicit skip/replace/error duplicate policies.",
  },
  {
    icon: FileSpreadsheet,
    label: "CSV Operations",
    title: "Overwrite-Protected Exports",
    description:
      "Cache raw Yahoo Finance pulls under data/stock_data/ or export analyzed indicators, comparison matrices, and holding breakdowns cleanly to CSV.",
  },
  {
    icon: FileText,
    label: "Report Generation",
    title: "Markdown & Plain-Text Output",
    description:
      "Generate readable single-stock, comparison, and hypothetical portfolio reports complete with assumptions, unavailability notes, and non-prediction disclaimers.",
  },
];

/**
 * Section 5 — Data Storage, CSV Exports, and Report Generation.
 */
export function DataReportsSection() {
  return (
    <SectionShell
      id="data-and-reports"
      eyebrow="05 · Data & Reports"
      title="Persist offline datasets and export structured audit reports."
      description="Built on Phase 6 SQLite storage and report generation so every analysis, comparison, and simulation can be inspected offline or downloaded cleanly."
    >
      <div data-stagger-group className="grid gap-6 md:grid-cols-3">
        {STORAGE_CARDS.map((card) => {
          const Icon = card.icon;
          return (
            <article
              key={card.title}
              data-stagger
              className="panel-obsidian flex flex-col justify-between rounded-2xl p-7 transition-colors hover:border-[#ead5ad]/35"
            >
              <div>
                <div className="flex items-center justify-between">
                  <span className="flex h-11 w-11 items-center justify-center rounded-xl border border-[#ead5ad]/20 bg-[#171a22] text-[#ead5ad]">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <span className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#c8a464]">
                    {card.label}
                  </span>
                </div>
                <h3 className="mt-6 text-xl font-semibold text-[#f4efe6]">
                  {card.title}
                </h3>
                <p className="mt-3 text-sm leading-relaxed text-[#b5afa4]">
                  {card.description}
                </p>
              </div>
              <div className="mt-7 border-t border-[#ead5ad]/10 pt-4 font-mono-tech text-[11px] text-[#7b776e]">
                src/storage.py · src/report_generator.py
              </div>
            </article>
          );
        })}
      </div>
    </SectionShell>
  );
}
