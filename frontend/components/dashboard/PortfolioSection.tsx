"use client";

import {
  AlertCircle,
  BookmarkCheck,
  Download,
  FileSpreadsheet,
  PieChart,
  Play,
  Plus,
  Scale,
  ShieldAlert,
  Trash2,
} from "lucide-react";
import dynamic from "next/dynamic";
import type { FormEvent } from "react";
import { useMemo, useState } from "react";
import { ChartErrorBoundary } from "@/components/dashboard/ChartErrorBoundary";
import { useDashboard } from "@/components/dashboard/DashboardContext";
import {
  ChartSkeleton,
  DashboardKpiSkeleton,
} from "@/components/dashboard/LoadingSkeletons";
import { MetricCard } from "@/components/dashboard/MetricCard";
import { SourceBadge } from "@/components/dashboard/SourceBadge";
import {
  ApiError,
  downloadAnalyticsCsvExport,
  downloadGeneratedReport,
  runPortfolioSimulation,
  savePortfolioToSqlite,
} from "@/lib/api";
import {
  ALLOCATION_TOLERANCE_PCT,
  type AllocationInputRow,
  formatPrice,
  formatSignedPercent,
  validateAllocationInputs,
} from "@/lib/formatters";
import type { DataSourceMode, PeriodOption } from "@/types/dashboard";

const PortfolioValueChart = dynamic(
  () =>
    import("@/components/charts/PortfolioValueChart").then(
      (m) => m.PortfolioValueChart
    ),
  { ssr: false, loading: () => <ChartSkeleton heightClass="h-[350px]" /> }
);

const SOURCE_MODES: DataSourceMode[] = [
  "Live Yahoo Finance",
  "Saved CSV File",
  "SQLite Database",
  "Deterministic Sample Data",
];
const PERIODS: PeriodOption[] = ["1y", "5y", "10y", "20y"];

/**
 * Stage 6 Hypothetical Portfolio Simulator powered strictly by Phase 5 PortfolioSimulator.
 */
export function PortfolioSection() {
  const {
    defaultSource,
    defaultPeriod,
    activePortfolio,
    setActivePortfolio,
    refreshStorageSummary,
  } = useDashboard();

  const [rows, setRows] = useState<AllocationInputRow[]>([
    { symbol: "RELIANCE.NS", weightPct: 50 },
    { symbol: "TCS.NS", weightPct: 30 },
    { symbol: "INFY.NS", weightPct: 20 },
  ]);
  const [initialCapital, setInitialCapital] = useState<string>("100000");
  const [sourceMode, setSourceMode] = useState<DataSourceMode>(defaultSource);
  const [period, setPeriod] = useState<PeriodOption>(defaultPeriod);
  const [useCustomDates, setUseCustomDates] = useState(false);
  const [startDate, setStartDate] = useState("2025-01-01");
  const [endDate, setEndDate] = useState("");

  const [lastPayload, setLastPayload] = useState<{
    allocations: Record<string, number>;
    initial_investment: number;
    source_mode: DataSourceMode;
    period: PeriodOption | null;
    start_date: string | null;
    end_date: string | null;
  } | null>(null);

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const validation = useMemo(() => validateAllocationInputs(rows), [rows]);

  const handleEqualSplit = () => {
    if (rows.length === 0) return;
    const base = Number((100 / rows.length).toFixed(2));
    const adjusted = rows.map((row, idx) =>
      idx === rows.length - 1
        ? { ...row, weightPct: Number((100 - base * (rows.length - 1)).toFixed(2)) }
        : { ...row, weightPct: base }
    );
    setRows(adjusted);
  };

  const handleAddStock = () => {
    setRows((prev) => [...prev, { symbol: "HDFCBANK.NS", weightPct: 0 }]);
  };

  const handleRemoveStock = (index: number) => {
    setRows((prev) => prev.filter((_, idx) => idx !== index));
  };

  const handleRowChange = (index: number, patch: Partial<AllocationInputRow>) => {
    setRows((prev) =>
      prev.map((item, idx) => (idx === index ? { ...item, ...patch } : item))
    );
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!validation.valid) {
      setErrorMsg(validation.error ?? "Invalid portfolio allocations.");
      return;
    }
    const capitalNum = Number(initialCapital);
    if (!Number.isFinite(capitalNum) || capitalNum <= 0) {
      setErrorMsg("Enter a positive hypothetical starting capital amount (> 0).");
      return;
    }

    const allocations: Record<string, number> = {};
    for (const r of rows) {
      allocations[r.symbol.trim().toUpperCase()] = Number(r.weightPct);
    }

    const req = {
      allocations,
      initial_investment: capitalNum,
      source_mode: sourceMode,
      period: useCustomDates ? null : period,
      start_date: useCustomDates ? startDate : null,
      end_date: useCustomDates ? endDate : null,
    };

    setLoading(true);
    setErrorMsg(null);
    setNotice(null);

    try {
      const response = await runPortfolioSimulation(req);
      setActivePortfolio(response);
      setLastPayload(req);
    } catch (err) {
      setErrorMsg(
        err instanceof ApiError
          ? err.message
          : "Failed to run hypothetical portfolio simulation."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleSave = async () => {
    if (!lastPayload) return;
    setSaving(true);
    setErrorMsg(null);
    try {
      const res = await savePortfolioToSqlite(lastPayload);
      await refreshStorageSummary();
      setNotice(res.message);
    } catch (err) {
      setErrorMsg(
        err instanceof ApiError ? err.message : "Failed to save portfolio simulation."
      );
    } finally {
      setSaving(false);
    }
  };

  const handleExportCsv = async () => {
    if (!lastPayload) return;
    setErrorMsg(null);
    try {
      const fname = await downloadAnalyticsCsvExport({
        export_kind: "portfolio",
        ...lastPayload,
      });
      setNotice(`Downloaded portfolio breakdown: ${fname}`);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "CSV export failed.");
    }
  };

  const handleDownloadReport = async (format: "markdown" | "text") => {
    if (!lastPayload) return;
    setErrorMsg(null);
    try {
      const fname = await downloadGeneratedReport({
        report_kind: "portfolio",
        report_format: format,
        ...lastPayload,
      });
      setNotice(`Downloaded portfolio report: ${fname}`);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Report download failed.");
    }
  };

  return (
    <div className="space-y-6">
      {/* Strict educational/hypothetical safeguard banner */}
      <div className="panel-obsidian flex items-start gap-3 rounded-2xl border-[#d4a656]/30 bg-[#d4a656]/5 p-4 text-xs text-[#ead5ad]">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#d4a656]" />
        <p className="leading-relaxed">
          <strong>Historical Hypothetical Simulation Only:</strong> This module tests
          historical buy-and-hold performance on past prices. It is NOT financial advice,
          real brokerage execution, or a future return prediction.
        </p>
      </div>

      {/* Allocation & Parameters Form */}
      <form onSubmit={handleSubmit} className="panel-obsidian space-y-5 rounded-2xl p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-2xl font-semibold text-[#f4efe6]">
              Configure Portfolio Weights & Capital
            </h2>
            <p className="mt-1 text-xs text-[#9b958a]">
              Weights must sum to 100.00% (±{ALLOCATION_TOLERANCE_PCT}%). Fixed initial
              buy-and-hold allocation with equal-weight benchmark comparison.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleEqualSplit}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#ead5ad]/25 bg-[#12151d] px-3 py-1.5 text-xs text-[#ead5ad] transition hover:border-[#ead5ad]/50"
            >
              <Scale className="h-3.5 w-3.5" />
              Equal Split
            </button>
            <button
              type="button"
              onClick={handleAddStock}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/[0.04] px-3 py-1.5 text-xs text-[#f4efe6] transition hover:border-[#ead5ad]/40"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Stock
            </button>
          </div>
        </div>

        {/* Dynamic Allocation Rows */}
        <div className="space-y-3">
          {rows.map((row, index) => (
            <div
              key={index}
              className="grid items-center gap-3 rounded-xl border border-white/10 bg-[#0d0f14] p-3 sm:grid-cols-12"
            >
              <div className="sm:col-span-4">
                <input
                  type="text"
                  value={row.symbol}
                  onChange={(e) =>
                    handleRowChange(index, { symbol: e.target.value.toUpperCase() })
                  }
                  placeholder="Ticker (e.g. RELIANCE.NS)"
                  aria-label={`Portfolio ticker ${index + 1}`}
                  className="w-full rounded-lg border border-white/15 bg-[#13161e] px-3 py-1.5 font-mono-tech text-xs text-[#ead5ad] uppercase focus:border-[#ead5ad]/50 focus:outline-none"
                />
              </div>

              <div className="sm:col-span-5">
                <input
                  type="range"
                  min={0}
                  max={100}
                  step={1}
                  value={Number.isFinite(row.weightPct) ? row.weightPct : 0}
                  onChange={(e) =>
                    handleRowChange(index, { weightPct: Number(e.target.value) })
                  }
                  aria-label={`Allocation slider for ${row.symbol}`}
                  className="w-full accent-[#c8a464]"
                />
              </div>

              <div className="flex items-center gap-2 sm:col-span-3">
                <input
                  type="number"
                  min={0}
                  max={100}
                  step={0.01}
                  value={row.weightPct}
                  onChange={(e) =>
                    handleRowChange(index, {
                      weightPct: Number(e.target.value),
                    })
                  }
                  aria-label={`Allocation percentage for ${row.symbol}`}
                  className="w-full rounded-lg border border-white/15 bg-[#13161e] px-2.5 py-1.5 font-mono-tech text-xs text-[#f4efe6] focus:border-[#ead5ad]/50 focus:outline-none"
                />
                <span className="font-mono-tech text-xs text-[#9b958a]">%</span>
                {rows.length > 2 ? (
                  <button
                    type="button"
                    onClick={() => handleRemoveStock(index)}
                    aria-label={`Remove ${row.symbol}`}
                    className="rounded-lg p-1.5 text-[#7b776e] hover:bg-[#d16b6b]/15 hover:text-[#e58b8b]"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                ) : null}
              </div>
            </div>
          ))}
        </div>

        {/* Allocation total status pill */}
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/10 bg-[#0b0c10] px-4 py-2.5 text-xs">
          <span className="text-[#9b958a]">Total Portfolio Allocation:</span>
          <span
            className={`font-mono-tech font-semibold ${
              validation.valid ? "text-[#7ad0a0]" : "text-[#e58b8b]"
            }`}
          >
            {validation.totalPct.toFixed(2)}% / 100.00%{" "}
            {validation.valid ? "(Valid)" : "(Adjust weights to 100%)"}
          </span>
        </div>

        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <div>
            <label
              htmlFor="portfolio-capital-input"
              className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
            >
              Hypothetical Capital
            </label>
            <input
              id="portfolio-capital-input"
              type="number"
              min={1}
              step="any"
              value={initialCapital}
              onChange={(e) => setInitialCapital(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3.5 py-2 font-mono-tech text-sm text-[#f4efe6]"
            />
          </div>

          <div>
            <label
              htmlFor="portfolio-source-select"
              className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
            >
              Data Source
            </label>
            <select
              id="portfolio-source-select"
              value={sourceMode}
              onChange={(e) => setSourceMode(e.target.value as DataSourceMode)}
              className="mt-1.5 w-full rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3.5 py-2 text-sm text-[#f4efe6]"
            >
              {SOURCE_MODES.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </div>

          <div>
            <div className="flex items-center justify-between">
              <label
                htmlFor="portfolio-period-select"
                className="font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
              >
                Period
              </label>
              <button
                type="button"
                onClick={() => setUseCustomDates((prev) => !prev)}
                className="font-mono-tech text-[10px] text-[#ead5ad] hover:underline"
              >
                {useCustomDates ? "Presets" : "Custom dates"}
              </button>
            </div>
            {!useCustomDates ? (
              <select
                id="portfolio-period-select"
                value={period}
                onChange={(e) => setPeriod(e.target.value as PeriodOption)}
                className="mt-1.5 w-full rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3.5 py-2 text-sm text-[#f4efe6]"
              >
                {PERIODS.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            ) : (
              <div className="mt-1.5 grid grid-cols-2 gap-2">
                <input
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-2 py-2 font-mono-tech text-xs text-[#f4efe6]"
                />
                <input
                  type="date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  className="rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-2 py-2 font-mono-tech text-xs text-[#f4efe6]"
                />
              </div>
            )}
          </div>

          <div className="flex items-end">
            <button
              type="submit"
              disabled={loading}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#ead5ad] to-[#c8a464] px-4 py-2.5 text-sm font-semibold text-[#0a0b0e] transition hover:brightness-105 disabled:opacity-60"
            >
              <Play className="h-4 w-4" aria-hidden="true" />
              {loading ? "Simulating..." : "Run Simulation"}
            </button>
          </div>
        </div>
      </form>

      {errorMsg ? (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-2xl border border-[#d16b6b]/40 bg-[#d16b6b]/10 p-4 text-xs text-[#f2b8b8]"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#d16b6b]" />
          <p>{errorMsg}</p>
        </div>
      ) : null}

      {notice ? (
        <div className="flex items-center gap-2.5 rounded-2xl border border-[#68b88a]/35 bg-[#68b88a]/12 p-3.5 text-xs text-[#7ad0a0]">
          <BookmarkCheck className="h-4 w-4 shrink-0" />
          <span>{notice}</span>
        </div>
      ) : null}

      {loading ? (
        <div className="space-y-5">
          <DashboardKpiSkeleton count={4} />
          <ChartSkeleton heightClass="h-[350px]" />
        </div>
      ) : null}

      {!loading && activePortfolio ? (
        <div className="space-y-6">
          <div className="panel-obsidian flex flex-col justify-between gap-4 rounded-2xl p-5 lg:flex-row lg:items-center">
            <div className="space-y-1.5">
              <div className="flex flex-wrap gap-2">
                {Object.entries(activePortfolio.source_map).map(([sym, label]) => (
                  <SourceBadge key={sym} sourceLabel={`${sym}: ${label}`} />
                ))}
              </div>
              <p className="font-mono-tech text-xs text-[#9b958a]">
                Simulated period: {activePortfolio.start_date} to{" "}
                {activePortfolio.end_date} ({activePortfolio.trading_days} common
                trading days)
              </p>
            </div>

            {lastPayload ? (
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={handleSave}
                  disabled={saving}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-sky-400/35 bg-sky-400/12 px-3 py-2 text-xs font-medium text-sky-200 transition hover:bg-sky-400/20 disabled:opacity-60"
                >
                  <BookmarkCheck className="h-3.5 w-3.5" />
                  {saving ? "Saving..." : "Save Simulation"}
                </button>
                <button
                  type="button"
                  onClick={handleExportCsv}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#ead5ad]/25 bg-[#12151d] px-3 py-2 text-xs font-medium text-[#ead5ad]"
                >
                  <FileSpreadsheet className="h-3.5 w-3.5" />
                  Export CSV
                </button>
                <button
                  type="button"
                  onClick={() => void handleDownloadReport("markdown")}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/[0.04] px-3 py-2 text-xs font-medium text-[#f4efe6]"
                >
                  <Download className="h-3.5 w-3.5" />
                  Report (.md)
                </button>
              </div>
            ) : null}
          </div>

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard
              label="Final Portfolio Value"
              value={formatPrice(activePortfolio.final_value)}
              sublabel={`Starting capital: ${formatPrice(activePortfolio.initial_investment)}`}
              tone="gold"
            />
            <MetricCard
              label="Hypothetical P&L"
              value={formatPrice(activePortfolio.profit_or_loss)}
              sublabel="Absolute gain/loss over simulated window"
              tone={activePortfolio.profit_or_loss >= 0 ? "positive" : "negative"}
            />
            <MetricCard
              label="Portfolio Return"
              value={formatSignedPercent(activePortfolio.total_return)}
              sublabel="Cumulative hypothetical return"
              tone={activePortfolio.total_return >= 0 ? "positive" : "negative"}
            />
            <MetricCard
              label="Equal-Weight Benchmark"
              value={formatSignedPercent(activePortfolio.benchmark_total_return)}
              sublabel={`Excess vs benchmark: ${formatSignedPercent(
                activePortfolio.excess_return_vs_benchmark
              )}`}
              tone="muted"
            />
          </div>

          <ChartErrorBoundary title="Portfolio value chart failed">
            <PortfolioValueChart series={activePortfolio.portfolio_series} />
          </ChartErrorBoundary>

          {/* Breakdown & Individual Contribution Table */}
          <div className="panel-obsidian rounded-2xl p-6">
            <h3 className="font-display text-2xl font-semibold text-[#f4efe6]">
              Allocation & Individual Holding Contribution
            </h3>
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-white/10 font-mono-tech text-[10px] uppercase tracking-[0.14em] text-[#8d887e]">
                    <th className="py-2.5 pr-4">Symbol</th>
                    <th className="py-2.5 pr-4">Target %</th>
                    <th className="py-2.5 pr-4">Allocated</th>
                    <th className="py-2.5 pr-4">Shares (Frac.)</th>
                    <th className="py-2.5 pr-4">Final Value</th>
                    <th className="py-2.5 pr-4">Stock P&amp;L</th>
                    <th className="py-2.5 pr-4">Return</th>
                    <th className="py-2.5">End Weight</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5 font-mono-tech">
                  {activePortfolio.allocation_breakdown.map((b) => (
                    <tr key={b.Symbol} className="hover:bg-white/[0.02]">
                      <td className="py-3 pr-4 font-semibold text-[#ead5ad]">
                        {b.Symbol}
                      </td>
                      <td className="py-3 pr-4 text-[#b5afa4]">
                        {b.Allocation_Pct.toFixed(2)}%
                      </td>
                      <td className="py-3 pr-4 text-[#b5afa4]">
                        {formatPrice(b.Initial_Amount)}
                      </td>
                      <td className="py-3 pr-4 text-[#b5afa4]">
                        {b.Shares_Purchased.toFixed(4)}
                      </td>
                      <td className="py-3 pr-4 text-[#f4efe6]">
                        {formatPrice(b.Final_Value)}
                      </td>
                      <td
                        className={`py-3 pr-4 ${
                          b.Stock_Profit_Loss >= 0
                            ? "text-[#7ad0a0]"
                            : "text-[#e58b8b]"
                        }`}
                      >
                        {formatPrice(b.Stock_Profit_Loss)}
                      </td>
                      <td
                        className={`py-3 pr-4 ${
                          b.Stock_Return_Pct >= 0
                            ? "text-[#7ad0a0]"
                            : "text-[#e58b8b]"
                        }`}
                      >
                        {b.Stock_Return_Pct >= 0 ? "+" : ""}
                        {b.Stock_Return_Pct.toFixed(2)}%
                      </td>
                      <td className="py-3 text-[#ead5ad]">
                        {b.Final_Weight_Pct.toFixed(2)}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Documented Simulation Assumptions */}
          <div className="panel-obsidian rounded-2xl p-5">
            <h4 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[#c8a464]">
              Documented Simulation Assumptions
            </h4>
            <ul className="mt-2.5 list-disc space-y-1 pl-5 text-xs text-[#b5afa4]">
              {activePortfolio.assumptions.map((a, idx) => (
                <li key={idx}>{a}</li>
              ))}
            </ul>
          </div>
        </div>
      ) : null}

      {!loading && !activePortfolio && !errorMsg ? (
        <div className="panel-obsidian rounded-2xl p-10 text-center">
          <PieChart className="mx-auto h-8 w-8 text-[#c8a464]" />
          <h3 className="font-display mt-3 text-2xl font-semibold text-[#f4efe6]">
            Simulate a Historical Capital Allocation
          </h3>
          <p className="mx-auto mt-2 max-w-lg text-xs text-[#9b958a]">
            Adjust allocation weights to total 100%, enter hypothetical starting capital,
            and compare portfolio value against an equal-weight benchmark.
          </p>
        </div>
      ) : null}
    </div>
  );
}
