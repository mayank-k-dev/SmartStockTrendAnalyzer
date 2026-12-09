"use client";

import {
  Activity,
  AlertCircle,
  BookmarkCheck,
  Download,
  FileSpreadsheet,
  Info,
  Play,
  TrendingUp,
} from "lucide-react";
import dynamic from "next/dynamic";
import type { FormEvent } from "react";
import { useCallback, useEffect, useState } from "react";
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
  runSingleStockAnalysis,
  saveAnalysisToSqlite,
  saveStockToSqlite,
} from "@/lib/api";
import {
  formatCompactNumber,
  formatPrice,
  formatSignedPercent,
  getTrendBadgeTheme,
  validateTickerSymbol,
} from "@/lib/formatters";
import type { DataSourceMode, PeriodOption } from "@/types/dashboard";

const PriceAndSmaChart = dynamic(
  () => import("@/components/charts/PriceAndSmaChart").then((m) => m.PriceAndSmaChart),
  { ssr: false, loading: () => <ChartSkeleton heightClass="h-[360px]" /> }
);

const IndicatorBarOrLineChart = dynamic(
  () =>
    import("@/components/charts/IndicatorBarOrLineChart").then(
      (m) => m.IndicatorBarOrLineChart
    ),
  { ssr: false, loading: () => <ChartSkeleton heightClass="h-[290px]" /> }
);

const QUICK_TICKERS = ["RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "AAPL"];
const SOURCE_MODES: DataSourceMode[] = [
  "Live Yahoo Finance",
  "Saved CSV File",
  "SQLite Database",
  "Deterministic Sample Data",
];
const PERIODS: PeriodOption[] = ["1y", "5y", "10y", "20y"];

/**
 * Stage 5 workspace integrating Phase 1 fetching, Phase 2 preprocessing/analytics
 * & explainable trend rules, and interactive Phase 3-style charts.
 */
export function SingleStockSection() {
  const {
    selectedSymbol,
    defaultSource,
    defaultPeriod,
    pendingSourceOverride,
    clearPendingSourceOverride,
    catalog,
    activeAnalysis,
    recordAnalysisResult,
    refreshStorageSummary,
  } = useDashboard();

  const [symbolInput, setSymbolInput] = useState<string>(selectedSymbol || "RELIANCE.NS");
  const [sourceMode, setSourceMode] = useState<DataSourceMode>(
    pendingSourceOverride ?? defaultSource
  );
  const [period, setPeriod] = useState<PeriodOption>(defaultPeriod);
  const [useCustomDates, setUseCustomDates] = useState(false);
  const [startDate, setStartDate] = useState("2025-01-01");
  const [endDate, setEndDate] = useState("");
  const [selectedCsvFilename, setSelectedCsvFilename] = useState<string>(
    catalog?.saved_csv_files[0]?.filename ?? ""
  );

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [actionNotice, setActionNotice] = useState<string | null>(null);
  const [savingSqlite, setSavingSqlite] = useState(false);
  const [exportingCsv, setExportingCsv] = useState(false);

  const executeFetch = useCallback(
    async (
      targetSym: string,
      targetSource: DataSourceMode,
      targetPeriod: PeriodOption,
      customDates: boolean,
      startStr: string,
      endStr: string,
      csvName: string
    ) => {
      const check = validateTickerSymbol(targetSym);
      if (!check.valid) {
        setErrorMsg(check.error ?? "Invalid symbol.");
        return;
      }

      if (customDates && (!startStr || !endStr)) {
        setErrorMsg("Select both a start date and an end date for custom ranges.");
        return;
      }

      setLoading(true);
      setErrorMsg(null);
      setActionNotice(null);

      try {
        const res = await runSingleStockAnalysis({
          symbol: check.symbol,
          source_mode: targetSource,
          period: customDates ? null : targetPeriod,
          start_date: customDates ? startStr : null,
          end_date: customDates ? endStr : null,
          csv_filename:
            targetSource === "Saved CSV File" && csvName ? csvName : null,
        });
        recordAnalysisResult(res);
      } catch (err) {
        setErrorMsg(
          err instanceof ApiError
            ? err.message
            : "Unexpected error analyzing requested stock."
        );
      } finally {
        setLoading(false);
      }
    },
    [recordAnalysisResult]
  );

  // Auto-run once if navigated from Overview quick-launch buttons (scheduled cleanly via timer)
  useEffect(() => {
    if (!pendingSourceOverride) return;
    const override = pendingSourceOverride;
    clearPendingSourceOverride();

    const csvMatch =
      catalog?.saved_csv_files.find(
        (f) => f.inferred_symbol === selectedSymbol.toUpperCase()
      )?.filename ?? selectedCsvFilename;

    const timer = setTimeout(() => {
      void executeFetch(
        selectedSymbol,
        override,
        period,
        false,
        startDate,
        endDate,
        csvMatch
      );
    }, 0);
    return () => clearTimeout(timer);
  }, [
    catalog,
    clearPendingSourceOverride,
    endDate,
    executeFetch,
    pendingSourceOverride,
    period,
    selectedCsvFilename,
    selectedSymbol,
    startDate,
  ]);

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    void executeFetch(
      symbolInput,
      sourceMode,
      period,
      useCustomDates,
      startDate,
      endDate,
      selectedCsvFilename
    );
  };

  const toOhlcvRecords = () =>
    (activeAnalysis?.series ?? []).map((pt) => ({
      date: pt.date,
      open: pt.open ?? pt.close,
      high: pt.high ?? pt.close,
      low: pt.low ?? pt.close,
      close: pt.close,
      volume: pt.volume ?? 0,
    }));

  const handleSaveToSqlite = async () => {
    if (!activeAnalysis) return;
    setSavingSqlite(true);
    setErrorMsg(null);
    setActionNotice(null);
    try {
      const records = toOhlcvRecords();
      const stockSave = await saveStockToSqlite({
        symbol: activeAnalysis.symbol,
        data_source: activeAnalysis.data_source,
        on_duplicate: "skip",
        records,
      });
      const analysisSave = await saveAnalysisToSqlite({
        symbol: activeAnalysis.symbol,
        data_source: activeAnalysis.data_source,
        records,
      });
      await refreshStorageSummary();
      setActionNotice(
        `Saved to SQLite: ${stockSave.inserted} new rows inserted (${stockSave.skipped} skipped), plus Analysis #${analysisSave.id}.`
      );
    } catch (err) {
      setErrorMsg(
        err instanceof ApiError ? err.message : "Failed to persist data to SQLite."
      );
    } finally {
      setSavingSqlite(false);
    }
  };

  const handleExportCsv = async () => {
    if (!activeAnalysis) return;
    setExportingCsv(true);
    setErrorMsg(null);
    try {
      const filename = await downloadAnalyticsCsvExport({
        export_kind: "single",
        symbol: activeAnalysis.symbol,
        source_mode: "Deterministic Sample Data",
        records: toOhlcvRecords(),
      });
      setActionNotice(`Downloaded CSV export: ${filename}`);
    } catch (err) {
      setErrorMsg(
        err instanceof ApiError ? err.message : "Failed to export CSV file."
      );
    } finally {
      setExportingCsv(false);
    }
  };

  const handleDownloadReport = async (format: "markdown" | "text") => {
    if (!activeAnalysis) return;
    setErrorMsg(null);
    try {
      const filename = await downloadGeneratedReport({
        report_kind: "single",
        report_format: format,
        symbol: activeAnalysis.symbol,
        source_mode: "Deterministic Sample Data",
        data_source_label: activeAnalysis.data_source,
        records: toOhlcvRecords(),
      });
      setActionNotice(`Downloaded report: ${filename}`);
    } catch (err) {
      setErrorMsg(
        err instanceof ApiError ? err.message : "Failed to generate report."
      );
    }
  };

  const summary = activeAnalysis?.summary;
  const trend = activeAnalysis?.trend;
  const trendTheme = getTrendBadgeTheme(trend?.label);
  const latestPoint =
    activeAnalysis?.series[activeAnalysis.series.length - 1] ?? null;

  return (
    <div className="space-y-6">
      {/* Configuration Form */}
      <form
        onSubmit={handleSubmit}
        className="panel-obsidian rounded-2xl p-6 space-y-5"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-2xl font-semibold text-[#f4efe6]">
              Single Stock Trend & Volatility Inspector
            </h2>
            <p className="mt-1 text-xs text-[#9b958a]">
              Analyze any Yahoo Finance ticker, local CSV dataset, SQLite history, or
              offline deterministic sample.
            </p>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {QUICK_TICKERS.map((sym) => (
              <button
                key={sym}
                type="button"
                onClick={() => setSymbolInput(sym)}
                className={`rounded-lg border px-2.5 py-1 font-mono-tech text-[11px] transition ${
                  symbolInput.toUpperCase() === sym
                    ? "border-[#ead5ad]/50 bg-[#ead5ad]/15 text-[#ead5ad]"
                    : "border-white/10 bg-white/[0.03] text-[#b5afa4] hover:border-white/25"
                }`}
              >
                {sym}
              </button>
            ))}
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <div>
            <label
              htmlFor="single-ticker-input"
              className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
            >
              Stock Ticker
            </label>
            <input
              id="single-ticker-input"
              type="text"
              value={symbolInput}
              onChange={(e) => setSymbolInput(e.target.value)}
              placeholder="e.g. RELIANCE.NS or AAPL"
              className="mt-1.5 w-full rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3.5 py-2 font-mono-tech text-sm text-[#f4efe6] uppercase focus:border-[#ead5ad]/60 focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="single-source-select"
              className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
            >
              Data Source
            </label>
            <select
              id="single-source-select"
              value={sourceMode}
              onChange={(e) => setSourceMode(e.target.value as DataSourceMode)}
              className="mt-1.5 w-full rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3.5 py-2 text-sm text-[#f4efe6] focus:border-[#ead5ad]/60 focus:outline-none"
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
                htmlFor="single-period-select"
                className="font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
              >
                {useCustomDates ? "Date Window" : "Historical Period"}
              </label>
              <button
                type="button"
                onClick={() => setUseCustomDates((prev) => !prev)}
                className="font-mono-tech text-[10px] text-[#ead5ad] underline-offset-2 hover:underline"
              >
                {useCustomDates ? "Use presets" : "Custom dates"}
              </button>
            </div>
            {!useCustomDates ? (
              <select
                id="single-period-select"
                value={period}
                onChange={(e) => setPeriod(e.target.value as PeriodOption)}
                className="mt-1.5 w-full rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3.5 py-2 text-sm text-[#f4efe6] focus:border-[#ead5ad]/60 focus:outline-none"
              >
                {PERIODS.map((p) => (
                  <option key={p} value={p}>
                    {p} ({p === "1y" ? "1 Year" : p === "5y" ? "5 Years" : p === "10y" ? "10 Years" : "20 Years"})
                  </option>
                ))}
              </select>
            ) : (
              <div className="mt-1.5 grid grid-cols-2 gap-2">
                <input
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  aria-label="Custom start date"
                  className="rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-2.5 py-2 font-mono-tech text-xs text-[#f4efe6] focus:border-[#ead5ad]/60 focus:outline-none"
                />
                <input
                  type="date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  aria-label="Custom end date"
                  className="rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-2.5 py-2 font-mono-tech text-xs text-[#f4efe6] focus:border-[#ead5ad]/60 focus:outline-none"
                />
              </div>
            )}
          </div>

          <div className="flex items-end">
            <button
              type="submit"
              disabled={loading}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#ead5ad] to-[#c8a464] px-4 py-2.5 text-sm font-semibold text-[#0a0b0e] shadow-[0_10px_28px_-10px_rgba(234,213,173,0.45)] transition hover:brightness-105 disabled:opacity-60"
            >
              <Play className="h-4 w-4" aria-hidden="true" />
              {loading ? "Analyzing..." : "Run Analysis"}
            </button>
          </div>
        </div>

        {sourceMode === "Saved CSV File" ? (
          <div className="rounded-xl border border-[#ead5ad]/15 bg-[#0d0f14] p-3.5">
            <label
              htmlFor="saved-csv-select"
              className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
            >
              Local CSV Dataset in data/stock_data/
            </label>
            {catalog?.saved_csv_files.length ? (
              <select
                id="saved-csv-select"
                value={selectedCsvFilename}
                onChange={(e) => setSelectedCsvFilename(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-white/15 bg-[#12151c] px-3 py-2 font-mono-tech text-xs text-[#f4efe6]"
              >
                <option value="">Auto-match by ticker</option>
                {catalog.saved_csv_files.map((f) => (
                  <option key={f.filename} value={f.filename}>
                    {f.filename} ({f.inferred_symbol})
                  </option>
                ))}
              </select>
            ) : (
              <p className="mt-1 text-xs text-[#9b958a]">
                No local CSV files detected; enter a matching filename or switch to Sample
                / Live mode.
              </p>
            )}
          </div>
        ) : null}
      </form>

      {/* Error & Notice Banners */}
      {errorMsg ? (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-2xl border border-[#d16b6b]/40 bg-[#d16b6b]/10 p-4 text-xs text-[#f2b8b8]"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#d16b6b]" />
          <div>
            <p className="font-semibold text-[#f4efe6]">Request Failed</p>
            <p className="mt-0.5 leading-relaxed">{errorMsg}</p>
          </div>
        </div>
      ) : null}

      {actionNotice ? (
        <div className="flex items-center gap-2.5 rounded-2xl border border-[#68b88a]/35 bg-[#68b88a]/12 p-3.5 text-xs text-[#7ad0a0]">
          <BookmarkCheck className="h-4 w-4 shrink-0" />
          <span>{actionNotice}</span>
        </div>
      ) : null}

      {/* Loading State */}
      {loading ? (
        <div className="space-y-5">
          <DashboardKpiSkeleton count={6} />
          <ChartSkeleton heightClass="h-[360px]" />
        </div>
      ) : null}

      {/* Results Dashboard */}
      {!loading && activeAnalysis && summary && trend ? (
        <div className="space-y-6">
          {/* Result Header & Stage 7 Persistence Toolbar */}
          <div className="panel-obsidian flex flex-col justify-between gap-4 rounded-2xl p-5 lg:flex-row lg:items-center">
            <div>
              <div className="flex flex-wrap items-center gap-3">
                <h3 className="font-display text-3xl font-semibold text-[#f4efe6]">
                  {activeAnalysis.symbol}
                </h3>
                <SourceBadge sourceLabel={activeAnalysis.data_source} />
                <span
                  className={`rounded-full border px-3 py-1 font-mono-tech text-xs font-medium ${trendTheme.bg} ${trendTheme.border} ${trendTheme.text}`}
                >
                  {trend.label}
                </span>
              </div>
              <p className="mt-1.5 font-mono-tech text-xs text-[#9b958a]">
                Actual available range: {summary.start_date} to {summary.end_date} ·{" "}
                {summary.total_trading_days} trading days
                {activeAnalysis.fetch_metadata?.is_partial_history
                  ? " (Partial history returned by provider)"
                  : ""}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={handleSaveToSqlite}
                disabled={savingSqlite}
                className="inline-flex items-center gap-1.5 rounded-xl border border-sky-400/35 bg-sky-400/12 px-3 py-2 text-xs font-medium text-sky-200 transition hover:bg-sky-400/20 disabled:opacity-60"
              >
                <BookmarkCheck className="h-3.5 w-3.5" />
                {savingSqlite ? "Saving..." : "Save to SQLite"}
              </button>
              <button
                type="button"
                onClick={handleExportCsv}
                disabled={exportingCsv}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#ead5ad]/25 bg-[#12151d] px-3 py-2 text-xs font-medium text-[#ead5ad] transition hover:border-[#ead5ad]/55 disabled:opacity-60"
              >
                <FileSpreadsheet className="h-3.5 w-3.5" />
                Export CSV
              </button>
              <button
                type="button"
                onClick={() => void handleDownloadReport("markdown")}
                className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/[0.04] px-3 py-2 text-xs font-medium text-[#f4efe6] transition hover:border-[#ead5ad]/40"
              >
                <Download className="h-3.5 w-3.5" />
                Report (.md)
              </button>
            </div>
          </div>

          {/* Stage 5 KPI Cards */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <MetricCard
              label="Latest Close"
              value={formatPrice(summary.latest_close)}
              sublabel={`Volume: ${formatCompactNumber(latestPoint?.volume)}`}
              tone="gold"
            />
            <MetricCard
              label="Latest Daily Return"
              value={formatSignedPercent(summary.latest_daily_return)}
              sublabel="Day-over-day closing percentage move"
              tone={
                (summary.latest_daily_return ?? 0) >= 0 ? "positive" : "negative"
              }
            />
            <MetricCard
              label="Cumulative Return"
              value={formatSignedPercent(summary.cumulative_return)}
              sublabel={`Over ${summary.total_trading_days} trading days`}
              tone={(summary.cumulative_return ?? 0) >= 0 ? "positive" : "negative"}
            />
            <MetricCard
              label="20-Day & 50-Day SMA"
              value={`${formatPrice(summary.sma_20)} · ${formatPrice(summary.sma_50)}`}
              sublabel="Simple moving averages (SMA_20 / SMA_50)"
              tone="default"
            />
            <MetricCard
              label="Volatility (20d / Ann.)"
              value={
                summary.rolling_volatility !== null
                  ? `${(summary.rolling_volatility * 100).toFixed(2)}% / ${
                      summary.annualized_volatility !== null
                        ? `${(summary.annualized_volatility * 100).toFixed(2)}%`
                        : "N/A"
                    }`
                  : "Unavailable"
              }
              sublabel={summary.volatility_method}
              tone="muted"
            />
            <MetricCard
              label="Trend Classification"
              value={trend.label}
              sublabel={`As of ${trend.as_of_date}`}
              tone="gold"
              icon={<TrendingUp className="h-4 w-4" />}
            />
          </div>

          {/* Explainable Trend Card */}
          <div className="panel-obsidian rounded-2xl border-[#ead5ad]/20 p-5">
            <div className="flex items-start gap-3">
              <Info className="mt-0.5 h-5 w-5 shrink-0 text-[#c8a464]" />
              <div className="space-y-1.5 text-xs leading-relaxed">
                <p className="font-semibold text-[#f4efe6]">
                  Explainable Rule Rationale: {trend.reason}
                </p>
                <p className="text-[#b5afa4]">
                  <strong className="text-[#ead5ad]">Classification Rule: </strong>
                  {trend.rule_description ??
                    "Uptrend if Close > SMA_20 and (SMA_20 - SMA_50)/SMA_50 >= +1.0%; Downtrend if Close < SMA_20 and spread <= -1.0%; Sideways otherwise."}
                </p>
                {summary.availability.notes.length > 0 ? (
                  <p className="font-mono-tech text-[11px] text-[#d4a656]">
                    {summary.availability.notes.join(" ")}
                  </p>
                ) : null}
              </div>
            </div>
          </div>

          {/* Interactive Financial Charts (Phase 3 equivalents powered by Lightweight Charts) */}
          <ChartErrorBoundary title="Closing Price & SMA chart failed">
            <PriceAndSmaChart
              symbol={activeAnalysis.symbol}
              series={activeAnalysis.series}
              showMovingAverages={true}
            />
          </ChartErrorBoundary>

          <div className="grid gap-5 lg:grid-cols-2">
            <ChartErrorBoundary title="Daily Return chart failed">
              <IndicatorBarOrLineChart
                title="Daily Percentage Returns"
                subtitle="Day-to-day closing return bars (%)"
                kind="daily_return"
                series={activeAnalysis.series}
              />
            </ChartErrorBoundary>

            <ChartErrorBoundary title="Rolling Volatility chart failed">
              <IndicatorBarOrLineChart
                title="20-Day Rolling Volatility"
                subtitle="Rolling std dev (ddof=1) of daily returns (%)"
                kind="rolling_volatility"
                series={activeAnalysis.series}
              />
            </ChartErrorBoundary>
          </div>

          <ChartErrorBoundary title="Trading Volume chart failed">
            <IndicatorBarOrLineChart
              title="Trading Volume"
              subtitle="Daily volume bars (rendered only when positive volume is present)"
              kind="volume"
              series={activeAnalysis.series}
              height={240}
            />
          </ChartErrorBoundary>

          <p className="font-mono-tech text-[11px] text-[#7b776e]">
            {activeAnalysis.disclaimer}
          </p>
        </div>
      ) : null}

      {!loading && !activeAnalysis && !errorMsg ? (
        <div className="panel-obsidian rounded-2xl p-10 text-center">
          <Activity className="mx-auto h-8 w-8 text-[#c8a464]" />
          <h3 className="font-display mt-3 text-2xl font-semibold text-[#f4efe6]">
            Select a Stock & Run Analysis
          </h3>
          <p className="mx-auto mt-2 max-w-lg text-xs leading-relaxed text-[#9b958a]">
            Enter any Yahoo Finance ticker above (such as RELIANCE.NS, TCS.NS,
            HDFCBANK.NS, or AAPL), choose Live, Saved CSV, SQLite, or Deterministic
            Sample data, and inspect explainable indicators and zoomable charts.
          </p>
        </div>
      ) : null}
    </div>
  );
}
