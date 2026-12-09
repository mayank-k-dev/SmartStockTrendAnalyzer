"use client";

import { Activity, BarChart3, Compass, TrendingUp } from "lucide-react";
import { SectionShell } from "@/components/SectionShell";

const CAPABILITIES = [
  {
    icon: BarChart3,
    title: "Historical Stock Analysis",
    description:
      "Retrieve daily OHLCV records across 1, 5, 10, or 20-year horizons with actual provider date-range detection.",
  },
  {
    icon: TrendingUp,
    title: "Technical Indicators",
    description:
      "Strict 20-day and 50-day simple moving averages requiring full windows so partial averages are never misrepresented.",
  },
  {
    icon: Compass,
    title: "Explainable Trend Classification",
    description:
      "Transparent ±1.0% SMA-20 vs SMA-50 spread rules categorize conditions as Uptrend, Downtrend, Sideways, or Insufficient Data.",
  },
  {
    icon: Activity,
    title: "Volatility Analysis",
    description:
      "20-trading-day rolling sample standard deviation (ddof=1) of daily returns paired with 252-day annualized volatility.",
  },
];

/**
 * Section 2 — Market Intelligence capabilities and illustrative trend structure preview.
 */
export function MarketIntelligenceSection() {
  return (
    <SectionShell
      id="market-intelligence"
      eyebrow="02 · Market Intelligence"
      title="Technical clarity grounded in verifiable formulas."
      description="Every metric displayed in Smart Stock Trend Analyzer originates from tested Phase 2 Python routines—isolating momentum, dispersion, and regime shifts without guesswork."
      className="bg-[#08090c]"
    >
      <div className="grid gap-10 lg:grid-cols-12 lg:items-center">
        <div data-stagger-group className="grid gap-5 sm:grid-cols-2 lg:col-span-7">
          {CAPABILITIES.map((item) => {
            const Icon = item.icon;
            return (
              <article
                key={item.title}
                data-stagger
                className="panel-obsidian rounded-2xl p-6 transition-colors hover:border-[#ead5ad]/35"
              >
                <Icon className="h-5 w-5 text-[#ead5ad]" aria-hidden="true" />
                <h3 className="mt-4 text-base font-semibold text-[#f4efe6]">
                  {item.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-[#b5afa4]">
                  {item.description}
                </p>
              </article>
            );
          })}
        </div>

        {/* Illustrative structural visual — explicitly marked non-live */}
        <div
          data-reveal
          data-parallax="18"
          className="panel-obsidian rounded-2xl p-6 sm:p-8 lg:col-span-5"
        >
          <div className="flex items-center justify-between border-b border-[#ead5ad]/10 pb-4">
            <span className="font-mono-tech text-[11px] uppercase tracking-[0.18em] text-[#c8a464]">
              Signal Geometry Schematic
            </span>
            <span className="rounded-full border border-[#ead5ad]/20 bg-[#171a22] px-2.5 py-0.5 font-mono-tech text-[10px] text-[#b5afa4]">
              Illustrative Only
            </span>
          </div>

          <div className="mt-6">
            <svg
              viewBox="0 0 420 210"
              className="w-full"
              role="img"
              aria-label="Illustrative moving average crossover diagram showing Close, SMA-20, and SMA-50"
            >
              <defs>
                <linearGradient id="closeFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#ead5ad" stopOpacity="0.22" />
                  <stop offset="100%" stopColor="#ead5ad" stopOpacity="0.0" />
                </linearGradient>
              </defs>
              {/* Subtle grid */}
              <g stroke="rgba(234,213,173,0.08)" strokeDasharray="3 4">
                <line x1="20" y1="45" x2="400" y2="45" />
                <line x1="20" y1="95" x2="400" y2="95" />
                <line x1="20" y1="145" x2="400" y2="145" />
              </g>
              {/* Area under illustrative price curve */}
              <path
                d="M20,155 C85,150 120,132 175,112 C230,92 275,78 330,52 L400,32 L400,185 L20,185 Z"
                fill="url(#closeFill)"
              />
              {/* SMA-50 baseline */}
              <path
                d="M20,164 C110,156 205,134 295,108 C345,94 375,84 400,76"
                fill="none"
                stroke="#6b7280"
                strokeWidth="2"
                strokeDasharray="5 4"
              />
              {/* SMA-20 medium curve */}
              <path
                d="M20,158 C100,148 180,122 255,95 C325,70 365,58 400,48"
                fill="none"
                stroke="#c8a464"
                strokeWidth="2.2"
              />
              {/* Close price curve */}
              <path
                d="M20,155 C85,150 120,132 175,112 C230,92 275,78 330,52 L400,32"
                fill="none"
                stroke="#f4efe6"
                strokeWidth="2.4"
              />
              <circle cx="400" cy="32" r="4" fill="#ead5ad" />
            </svg>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[#ead5ad]/10 pt-4 text-xs text-[#b5afa4]">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-[#f4efe6]" /> Close
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-[#c8a464]" /> SMA-20
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-[#6b7280]" /> SMA-50
            </span>
            <span className="font-mono-tech text-[11px] text-[#8d6e3a]">
              Rule Band: ±1.0%
            </span>
          </div>
          <p className="mt-3 text-[11px] text-[#7b776e]">
            Illustrative sample curves showing SMA crossover mechanics only; not live market prices.
          </p>
        </div>
      </div>
    </SectionShell>
  );
}
