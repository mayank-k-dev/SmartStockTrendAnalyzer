"use client";

import { Layers, ShieldCheck, Workflow } from "lucide-react";
import { SectionShell } from "@/components/SectionShell";

const PILLARS = [
  {
    icon: ShieldCheck,
    tag: "01 / Integrity",
    title: "Strict Data Validation",
    detail:
      "Missing trading rows and duplicate dates are cleaned transparently without forward-filling or inventing historical prices.",
  },
  {
    icon: Layers,
    tag: "02 / Explainability",
    title: "Rule-Driven Classification",
    detail:
      "Every Uptrend, Downtrend, or Sideways label cites exact Close, SMA-20, and SMA-50 thresholds rather than opaque predictions.",
  },
  {
    icon: Workflow,
    tag: "03 / Dual Stack",
    title: "Python Core + Modern UI",
    detail:
      "All existing Phase 1–7 Python modules, CLI commands, and Streamlit workflows remain intact alongside the new FastAPI & Next.js architecture.",
  },
];

/**
 * Section 1 — Editorial introduction to the Smart Stock Trend Analyzer platform.
 */
export function AboutSection() {
  return (
    <SectionShell
      id="about"
      eyebrow="01 · About The Platform"
      title="Built for clarity where ordinary dashboards leave black boxes."
      description="Smart Stock Trend Analyzer transforms raw daily market feeds into auditable analytical metrics, structured comparisons, and educational portfolio simulations—exposing every assumption along the way."
    >
      <div className="grid gap-10 lg:grid-cols-12 lg:items-start">
        <div
          data-reveal
          className="panel-obsidian rounded-2xl p-8 lg:col-span-5"
        >
          <p className="font-mono-tech text-xs uppercase tracking-[0.2em] text-[#c8a464]">
            Architectural Pipeline
          </p>
          <h3 className="font-display mt-3 text-2xl font-semibold text-[#f4efe6]">
            From Raw OHLCV to Auditable Insight
          </h3>
          <p className="mt-4 text-sm leading-relaxed text-[#b5afa4]">
            Each layer of the platform owns a single clean responsibility: Yahoo Finance
            retrieval with dynamic date boundaries, non-fabricating preprocessing,
            rolling analytics, Matplotlib/web visualizations, SQLite persistence, and
            Markdown reporting.
          </p>

          <dl className="mt-7 space-y-4 border-t border-[#ead5ad]/10 pt-6 text-sm">
            <div className="flex items-center justify-between">
              <dt className="text-[#7b776e]">Historical Granularity</dt>
              <dd className="font-mono-tech text-[#ead5ad]">Daily (1d) OHLCV</dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-[#7b776e]">Preset Windows</dt>
              <dd className="font-mono-tech text-[#ead5ad]">1Y · 5Y · 10Y · 20Y</dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-[#7b776e]">Forecasting Claims</dt>
              <dd className="font-mono-tech text-[#b5afa4]">None (Historical Only)</dd>
            </div>
          </dl>
        </div>

        <div
          data-stagger-group
          className="grid gap-5 sm:grid-cols-3 lg:col-span-7 lg:grid-cols-1"
        >
          {PILLARS.map((pillar) => {
            const Icon = pillar.icon;
            return (
              <article
                key={pillar.tag}
                data-stagger
                className="panel-obsidian group rounded-2xl p-6 transition-colors hover:border-[#ead5ad]/35"
              >
                <div className="flex items-start gap-4">
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-[#ead5ad]/20 bg-[#171a22] text-[#ead5ad]">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <div>
                    <p className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#c8a464]">
                      {pillar.tag}
                    </p>
                    <h3 className="mt-1 text-lg font-semibold text-[#f4efe6]">
                      {pillar.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-[#b5afa4]">
                      {pillar.detail}
                    </p>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      </div>
    </SectionShell>
  );
}
