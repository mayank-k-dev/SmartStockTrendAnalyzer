"use client";

import {
  AlertCircle,
  BookmarkCheck,
  Download,
  FileSpreadsheet,
  Info,
  Layers,
  Play,
} from "lucide-react";
import dynamic from "next/dynamic";
import type { FormEvent } from "react";
import { useState } from "react";
import { ChartErrorBoundary } from "@/components/dashboard/ChartErrorBoundary";
import { useDashboard } from "@/components/dashboard/DashboardContext";
import { ChartSkeleton, TableSkeleton } from "@/components/dashboard/LoadingSkeletons";
import { SourceBadge } from "@/components/dashboard/SourceBadge";
import {
  ApiError,
  downloadAnalyticsCsvExport,
  downloadGeneratedReport,
  runStockComparison,
  saveComparisonToSqlite,
} from "@/lib/api";
import {
  formatPrice,
  formatSignedPercent,
  getTrendBadgeTheme,
  parseSymbolListInput,
} from "@/lib/formatters";
import type { DataSourceMode, PeriodOption } from "@/types/dashboard";

const NormalizedComparisonChart = dynamic(
  () =>
    import("@/components/charts/NormalizedComparisonChart").then(
      (m) => m.NormalizedComparisonChart
    ),
  { ssr: false, loading: () => <ChartSkeleton heightClass="h-[360px]" /> }
);

const SOURCE_MODES: DataSourceMode[] = [
  "Live Yahoo Finance",
  "Saved CSV File",
  "SQLite Database",
  "Deterministic Sample Data",
];
const PERIODS: PeriodOption[] = ["1y", "5y", "10y", "20y"];

/**
 * Stage 6 Multi-Stock Comparison workspace powered by Phase 4 StockComparator.
 */
export function ComparisonSection() {
  const {
    defaultSource,
    defaultPeriod,
    activeComparison,
    setActiveComparison,
    refreshStorageSummary,
  } = useDashboard();

  const [symbolsText, setSymbolsText] = useState("RELIANCE.NS, TCS.NS, INFY.NS");
  const [sourceMode, setSourceMode] = useState<DataSourceMode>(defaultSource);
  const [period, setPeriod] = useState<PeriodOption>(defaultPeriod);
  const [useCustomDates, setUseCustomDates] = useState(false);
  const [startDate, setStartDate] = useState("2025-01-01");
  const [endDate, setEndDate] = useState("");

  const [lastRequestParams, setLastRequestParams] = useState<{
    symbols: string[];
    source_mode: DataSourceMode;
    period: PeriodOption | null;
    start_date: string | null;
    end_date: string | null;
  } | null>(null);

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const parsed = parseSymbolListInput(symbolsText);
    if (parsed.length < 2) {
      setErrorMsg("Enter at least two distinct stock symbols separated by commas.");
      return;
    }

    const req = {
      symbols: parsed,
      source_mode: sourceMode,
      period: useCustomDates ? null : period,
      start_date: useCustomDates ? startDate : null,
      end_date: useCustomDates ? endDate : null,
    };

    setLoading(true);
    setErrorMsg(null);
    setNotice(null);

    try {
      const response = await runStockComparison(req);
      setActiveComparison(response);
      setLastRequestParams(req);
    } catch (err) {
      setErrorMsg(
        err instanceof ApiError ? err.message : "Failed to run multi-stock comparison."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleSaveComparison = async () => {
    if (!lastRequestParams) return;
    setSaving(true);
    setErrorMsg(null);
    try {
      const res = await saveComparisonToSqlite(lastRequestParams);
      await refreshStorageSummary();
      setNotice(res.message);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Failed to save comparison.");
    } finally {
      setSaving(false);
    }
  };

  const handleExportCsv = async () => {
    if (!lastRequestParams) return;
    setErrorMsg(null);
    try {
      const fname = await downloadAnalyticsCsvExport({
        export_kind: "comparison",
        ...lastRequestParams,
      });
      setNotice(`Downloaded comparison table: ${fname}`);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "CSV export failed.");
    }
  };

  const handleDownloadReport = async (format: "markdown" | "text") => {
    if (!lastRequestParams) return;
    setErrorMsg(null);
    try {
      const fname = await downloadGeneratedReport({
        report_kind: "comparison",
        report_format: format,
        ...lastRequestParams,
      });
      setNotice(`Downloaded comparison report: ${fname}`);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Report download failed.");
    }
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleSubmit} className="panel-obsidian space-y-5 rounded-2xl p-6">
        <div>
          <h2 className="font-display text-2xl font-semibold text-[#f4efe6]">
            Multi-Stock Normalized Performance Comparison
          </h2>
          <p className="mt-1 text-xs text-[#9b958a]">
            Compares two or more stocks over their overlapping trading window with Base =
            100.0 normalization instead of raw share prices.
          </p>
        </div>

        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <div className="xl:col-span-2">
            <label
              htmlFor="comparison-symbols-input"
              className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
            >
              Stock Tickers (Comma-Separated, Min 2)
            </label>
            <input
              id="comparison-symbols-input"
              type="text"
              value={symbolsText}
              onChange={(e) => setSymbolsText(e.target.value)}
              placeholder="RELIANCE.NS, TCS.NS, INFY.NS"
              className="mt-1.5 w-full rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3.5 py-2 font-mono-tech text-sm text-[#f4efe6] uppercase focus:border-[#ead5ad]/60 focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="comparison-source-select"
              className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
            >
              Data Source
            </label>
            <select
              id="comparison-source-select"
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
                htmlFor="comparison-period-select"
                className="font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
              >
                Common Horizon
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
                id="comparison-period-select"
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
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-2">
            {[
              "RELIANCE.NS, TCS.NS",
              "RELIANCE.NS, TCS.NS, INFY.NS",
              "HDFCBANK.NS, RELIANCE.NS, AAPL",
            ].map((preset) => (
              <button
                key={preset}
                type="button"
                onClick={() => setSymbolsText(preset)}
                className="rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-1 font-mono-tech text-[11px] text-[#b5afa4] transition hover:border-[#ead5ad]/40 hover:text-[#ead5ad]"
              >
                {preset}
              </button>
            ))}
          </div>

          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#ead5ad] to-[#c8a464] px-5 py-2.5 text-sm font-semibold text-[#0a0b0e] transition hover:brightness-105 disabled:opacity-60"
          >
            <Play className="h-4 w-4" aria-hidden="true" />
            {loading ? "Comparing..." : "Compare Stocks"}
          </button>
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
          <ChartSkeleton heightClass="h-[360px]" />
          <TableSkeleton rows={4} />
        </div>
      ) : null}

      {!loading && activeComparison ? (
        <div className="space-y-6">
          {/* Common Date Alignment & Save Actions */}
          <div className="panel-obsidian flex flex-col justify-between gap-4 rounded-2xl p-5 lg:flex-row lg:items-center">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                {Object.entries(activeComparison.source_map).map(([sym, label]) => (
                  <SourceBadge key={sym} sourceLabel={`${sym}: ${label}`} />
                ))}
              </div>
              <p className="font-mono-tech text-xs text-[#b5afa4]">
                Common overlapping horizon:{" "}
                <span className="text-[#ead5ad]">
                  {activeComparison.common_start_date} to{" "}
                  {activeComparison.common_end_date}
                </span>{" "}
                ({activeComparison.common_trading_days} shared trading days ·{" "}
                {activeComparison.volatility_method})
              </p>
            </div>

            {lastRequestParams ? (
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={handleSaveComparison}
                  disabled={saving}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-sky-400/35 bg-sky-400/12 px-3 py-2 text-xs font-medium text-sky-200 transition hover:bg-sky-400/20 disabled:opacity-60"
                >
                  <BookmarkCheck className="h-3.5 w-3.5" />
                  {saving ? "Saving..." : "Save Comparison"}
                </button>
                <button
                  type="button"
                  onClick={handleExportCsv}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#ead5ad]/25 bg-[#12151d] px-3 py-2 text-xs font-medium text-[#ead5ad] transition hover:border-[#ead5ad]/55"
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

          {activeComparison.notes.length > 0 ? (
            <div className="panel-obsidian flex items-start gap-3 rounded-2xl border-[#ead5ad]/20 p-4 text-xs text-[#b5afa4]">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#c8a464]" />
              <div className="space-y-1">
                <p className="font-semibold text-[#ead5ad]">Common Date Range Alignment</p>
                {activeComparison.notes.map((n, idx) => (
                  <p key={idx}>{n}</p>
                ))}
              </div>
            </div>
          ) : null}

          <ChartErrorBoundary title="Comparison chart failed">
            <NormalizedComparisonChart
              symbols={activeComparison.symbols}
              normalizedSeries={activeComparison.normalized_series}
            />
          </ChartErrorBoundary>

          {/* Metrics Comparison Table */}
          <div className="panel-obsidian rounded-2xl p-6">
            <h3 className="font-display text-2xl font-semibold text-[#f4efe6]">
              Comparative Performance & Volatility Summary
            </h3>
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-white/10 font-mono-tech text-[10px] uppercase tracking-[0.14em] text-[#8d887e]">
                    <th className="py-2.5 pr-4">Symbol</th>
                    <th className="py-2.5 pr-4">Start Close</th>
                    <th className="py-2.5 pr-4">Latest Close</th>
                    <th className="py-2.5 pr-4">Norm. Index</th>
                    <th className="py-2.5 pr-4">Total Return</th>
                    <th className="py-2.5 pr-4">Avg Daily</th>
                    <th className="py-2.5 pr-4">Vol (20d / Ann)</th>
                    <th className="py-2.5">Trend</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {activeComparison.summary_table.map((row) => {
                    const theme = getTrendBadgeTheme(row.Trend);
                    return (
                      <tr key={row.Symbol} className="hover:bg-white/[0.02]">
                        <td className="py-3 pr-4 font-mono-tech font-semibold text-[#ead5ad]">
                          {row.Symbol}
                        </td>
                        <td className="py-3 pr-4 font-mono-tech text-[#b5afa4]">
                          {formatPrice(row.Start_Close)}
                        </td>
                        <td className="py-3 pr-4 font-mono-tech text-[#f4efe6]">
                          {formatPrice(row.Latest_Close)}
                        </td>
                        <td className="py-3 pr-4 font-mono-tech text-[#ead5ad]">
                          {row.Normalized_End.toFixed(2)}
                        </td>
                        <td
                          className={`py-3 pr-4 font-mono-tech font-medium ${
                            (row.Total_Return ?? 0) >= 0
                              ? "text-[#7ad0a0]"
                              : "text-[#e58b8b]"
                          }`}
                        >
                          {formatSignedPercent(row.Total_Return)}
                        </td>
                        <td className="py-3 pr-4 font-mono-tech text-[#b5afa4]">
                          {formatSignedPercent(row.Avg_Daily_Return)}
                        </td>
                        <td className="py-3 pr-4 font-mono-tech text-[#b5afa4]">
                          {row.Rolling_Volatility_20d !== null
                            ? `${(row.Rolling_Volatility_20d * 100).toFixed(2)}% / ${
                                row.Annualized_Volatility !== null
                                  ? `${(row.Annualized_Volatility * 100).toFixed(2)}%`
                                  : "N/A"
                              }`
                            : "Unavailable"}
                        </td>
                        <td className="py-3">
                          <span
                            title={row.Trend_Reason}
                            className={`inline-block rounded-full border px-2.5 py-0.5 font-mono-tech text-[10px] ${theme.bg} ${theme.border} ${theme.text}`}
                          >
                            {row.Trend}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      ) : null}

      {!loading && !activeComparison && !errorMsg ? (
        <div className="panel-obsidian rounded-2xl p-10 text-center">
          <Layers className="mx-auto h-8 w-8 text-[#c8a464]" />
          <h3 className="font-display mt-3 text-2xl font-semibold text-[#f4efe6]">
            Compare Two or More Equities Side-by-Side
          </h3>
          <p className="mx-auto mt-2 max-w-lg text-xs text-[#9b958a]">
            Enter comma-separated tickers above and run to visualize Base-100 normalized
            relative performance and synchronized Phase 2 risk metrics.
          </p>
        </div>
      ) : null}
    </div>
  );
}
