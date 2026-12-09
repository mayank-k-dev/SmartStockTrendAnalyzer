"use client";

import { PieChart, ShieldAlert, TrendingUp } from "lucide-react";
import { SectionShell } from "@/components/SectionShell";

/**
 * Section 4 — Hypothetical Portfolio Simulation & Benchmark Comparison.
 */
export function PortfolioSimulationSection() {
  return (
    <SectionShell
      id="portfolio-simulation"
      eyebrow="04 · Portfolio Simulation"
      title="Test hypothetical allocations against an equal-weight benchmark."
      description="Simulate how a historical buy-and-hold capital allocation would have evolved across aligned trading dates, complete with fractional-share breakdown and explicit assumptions."
      className="bg-[#08090c]"
    >
      <div className="grid gap-10 lg:grid-cols-12 lg:items-center">
        <div data-stagger-group className="space-y-5 lg:col-span-6">
          <div data-stagger className="panel-obsidian rounded-2xl p-6">
            <div className="flex items-start gap-4">
              <PieChart className="mt-0.5 h-5 w-5 shrink-0 text-[#ead5ad]" aria-hidden="true" />
              <div>
                <h3 className="text-base font-semibold text-[#f4efe6]">
                  Strict 100% Weight Validation
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-[#b5afa4]">
                  Non-negative allocations across two or more equities are validated within
                  a ±0.01% floating-point tolerance before computing shares purchased on Day 0.
                </p>
              </div>
            </div>
          </div>

          <div data-stagger className="panel-obsidian rounded-2xl p-6">
            <div className="flex items-start gap-4">
              <TrendingUp className="mt-0.5 h-5 w-5 shrink-0 text-[#ead5ad]" aria-hidden="true" />
              <div>
                <h3 className="text-base font-semibold text-[#f4efe6]">
                  Benchmark Excess Return Context
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-[#b5afa4]">
                  Every custom allocation is measured side-by-side against an equally
                  weighted portfolio of the same selected symbols over the exact same dates.
                </p>
              </div>
            </div>
          </div>

          <div data-stagger className="rounded-2xl border border-[#c8a464]/30 bg-[#14120e]/85 p-6">
            <div className="flex items-start gap-4">
              <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-[#c8a464]" aria-hidden="true" />
              <div>
                <h3 className="text-base font-semibold text-[#ead5ad]">
                  Documented Simulation Safeguards
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-[#b5afa4]">
                  No rebalancing, zero assumed fees/taxes, fractional shares allowed, and
                  strictly historical educational backtesting—never investment advice.
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Illustrative allocation schematic */}
        <div
          data-reveal
          data-parallax="16"
          className="panel-obsidian rounded-2xl p-6 sm:p-8 lg:col-span-6"
        >
          <div className="flex items-center justify-between border-b border-[#ead5ad]/10 pb-4">
            <span className="font-mono-tech text-[11px] uppercase tracking-[0.18em] text-[#c8a464]">
              Allocation Structure Preview
            </span>
            <span className="rounded-full border border-[#ead5ad]/20 bg-[#171a22] px-2.5 py-0.5 font-mono-tech text-[10px] text-[#b5afa4]">
              Illustrative Example Split
            </span>
          </div>

          <div className="mt-7 space-y-5">
            <div>
              <div className="flex items-center justify-between text-xs">
                <span className="font-mono-tech text-[#f4efe6]">Allocation Slot A</span>
                <span className="font-mono-tech text-[#ead5ad]">Example Weight: 60%</span>
              </div>
              <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-[#1a1d25]">
                <div className="h-full w-3/5 rounded-full bg-gradient-to-r from-[#ead5ad] to-[#c8a464]" />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between text-xs">
                <span className="font-mono-tech text-[#f4efe6]">Allocation Slot B</span>
                <span className="font-mono-tech text-[#b5afa4]">Example Weight: 40%</span>
              </div>
              <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-[#1a1d25]">
                <div className="h-full w-2/5 rounded-full bg-gradient-to-r from-[#8d6e3a] to-[#c8a464]/70" />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4 border-t border-[#ead5ad]/10 pt-5 text-xs">
              <div className="rounded-xl border border-[#ead5ad]/10 bg-[#0d0e13] p-4">
                <p className="text-[#7b776e]">Simulation Mode</p>
                <p className="mt-1 font-medium text-[#f4efe6]">Buy &amp; Hold (Day 0)</p>
              </div>
              <div className="rounded-xl border border-[#ead5ad]/10 bg-[#0d0e13] p-4">
                <p className="text-[#7b776e]">Benchmark Reference</p>
                <p className="mt-1 font-medium text-[#ead5ad]">Equal-Weight (50% / 50%)</p>
              </div>
            </div>
          </div>

          <p className="mt-5 text-[11px] text-[#7b776e]">
            Illustrative configuration layout only—no fabricated returns or future forecasts.
          </p>
        </div>
      </div>
    </SectionShell>
  );
}
