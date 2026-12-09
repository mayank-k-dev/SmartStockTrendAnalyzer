"use client";

import { ArrowLeftRight, CalendarRange, Scale } from "lucide-react";
import { SectionShell } from "@/components/SectionShell";

/**
 * Section 3 — Multi-Stock Comparison & Base-100 Normalization storytelling.
 */
export function StockComparisonSection() {
  return (
    <SectionShell
      id="compare-stocks"
      eyebrow="03 · Compare Stocks"
      title="Compare stocks fairly on a normalized Base-100 horizon."
      description="Comparing raw ₹1,300 and ₹3,900 share prices directly distorts perspective. Our comparator aligns overlapping trading sessions via inner join and rebases every equity to 100 on Day 0."
    >
      <div className="grid gap-10 lg:grid-cols-12 lg:items-center">
        {/* Visual comparison frame on left */}
        <div
          data-reveal
          data-parallax="16"
          className="panel-obsidian order-2 rounded-2xl p-6 sm:p-8 lg:order-1 lg:col-span-6"
        >
          <div className="flex items-center justify-between border-b border-[#ead5ad]/10 pb-4">
            <span className="font-mono-tech text-[11px] uppercase tracking-[0.18em] text-[#c8a464]">
              Base-100 Indexing Preview
            </span>
            <span className="rounded-full border border-[#ead5ad]/20 bg-[#171a22] px-2.5 py-0.5 font-mono-tech text-[10px] text-[#b5afa4]">
              Illustrative Sample Curves
            </span>
          </div>

          <div className="mt-6">
            <svg
              viewBox="0 0 460 210"
              className="w-full"
              role="img"
              aria-label="Illustrative multi-stock Base-100 normalized comparison schematic"
            >
              {/* Base 100 line */}
              <line
                x1="24"
                y1="130"
                x2="436"
                y2="130"
                stroke="rgba(234,213,173,0.28)"
                strokeDasharray="4 4"
              />
              <text
                x="24"
                y="122"
                fill="#7b776e"
                fontSize="10"
                fontFamily="monospace"
              >
                BASE = 100
              </text>

              {/* Equity A illustrative curve */}
              <path
                d="M24,130 C110,122 185,95 265,78 C335,62 390,46 436,36"
                fill="none"
                stroke="#ead5ad"
                strokeWidth="2.4"
              />
              {/* Equity B illustrative curve */}
              <path
                d="M24,130 C105,135 190,115 270,118 C345,120 395,102 436,92"
                fill="none"
                stroke="#8e9aaf"
                strokeWidth="2"
              />
              {/* Common origin point */}
              <circle cx="24" cy="130" r="4.5" fill="#ead5ad" />
            </svg>
          </div>

          <div className="mt-4 grid grid-cols-2 gap-4 border-t border-[#ead5ad]/10 pt-4 text-xs">
            <div className="rounded-lg border border-[#ead5ad]/10 bg-[#0d0e13] p-3">
              <p className="font-mono-tech text-[#ead5ad]">Ticker A (Sample)</p>
              <p className="mt-1 text-[#7b776e]">Aligned Start: Base 100</p>
            </div>
            <div className="rounded-lg border border-[#ead5ad]/10 bg-[#0d0e13] p-3">
              <p className="font-mono-tech text-[#b5afa4]">Ticker B (Sample)</p>
              <p className="mt-1 text-[#7b776e]">Aligned Start: Base 100</p>
            </div>
          </div>
          <p className="mt-3 text-[11px] text-[#7b776e]">
            Structural preview only—actual comparison returns and volatility are calculated live in Phase 4.
          </p>
        </div>

        {/* Storytelling bullets on right */}
        <div data-stagger-group className="order-1 space-y-5 lg:order-2 lg:col-span-6">
          <div data-stagger className="panel-obsidian rounded-2xl p-6">
            <div className="flex items-start gap-4">
              <CalendarRange className="mt-0.5 h-5 w-5 shrink-0 text-[#c8a464]" aria-hidden="true" />
              <div>
                <h3 className="text-base font-semibold text-[#f4efe6]">
                  Common Date Range Alignment
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-[#b5afa4]">
                  Stocks with newer listings or unequal calendars are trimmed cleanly to
                  their overlapping trading window—never padded with synthetic prices.
                </p>
              </div>
            </div>
          </div>

          <div data-stagger className="panel-obsidian rounded-2xl p-6">
            <div className="flex items-start gap-4">
              <Scale className="mt-0.5 h-5 w-5 shrink-0 text-[#c8a464]" aria-hidden="true" />
              <div>
                <h3 className="text-base font-semibold text-[#f4efe6]">
                  Percentage-Normalized Performance
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-[#b5afa4]">
                  Each stock’s first available Close in the common range starts at 100,
                  letting you evaluate relative trajectory across vastly different share prices.
                </p>
              </div>
            </div>
          </div>

          <div data-stagger className="panel-obsidian rounded-2xl p-6">
            <div className="flex items-start gap-4">
              <ArrowLeftRight className="mt-0.5 h-5 w-5 shrink-0 text-[#c8a464]" aria-hidden="true" />
              <div>
                <h3 className="text-base font-semibold text-[#f4efe6]">
                  Side-by-Side Volatility &amp; Trend Regimes
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-[#b5afa4]">
                  Compare total returns, average daily returns, 20-day rolling volatility,
                  and rule-based trend classifications in a single unified table.
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </SectionShell>
  );
}
