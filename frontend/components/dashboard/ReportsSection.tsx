"use client";

import { AlertCircle, Download, FileText, Sparkles } from "lucide-react";
import { useState } from "react";
import { useDashboard } from "@/components/dashboard/DashboardContext";
import {
  ApiError,
  downloadGeneratedReport,
  generateReportPreview,
} from "@/lib/api";
import { parseSymbolListInput } from "@/lib/formatters";
import type {
  DataSourceMode,
  PeriodOption,
  ReportFormat,
  ReportKind,
  ReportRequest,
  ReportResponse,
} from "@/types/dashboard";

const SOURCE_MODES: DataSourceMode[] = [
  "Live Yahoo Finance",
  "Saved CSV File",
  "SQLite Database",
  "Deterministic Sample Data",
];
const PERIODS: PeriodOption[] = ["1y", "5y", "10y", "20y"];

/**
 * Stage 7 Report Generation workspace connected directly to Phase 6 ReportGenerator.
 */
export function ReportsSection() {
  const { activeAnalysis, activeComparison, activePortfolio, defaultPeriod } =
    useDashboard();

  const [reportKind, setReportKind] = useState<ReportKind>("single");
  const [reportFormat, setReportFormat] = useState<ReportFormat>("markdown");
  const [sourceMode, setSourceMode] = useState<DataSourceMode>("Deterministic Sample Data");
  const [period, setPeriod] = useState<PeriodOption>(defaultPeriod);

  const [symbol, setSymbol] = useState(activeAnalysis?.symbol ?? "RELIANCE.NS");
  const [symbolsText, setSymbolsText] = useState(
    activeComparison?.symbols.join(", ") ?? "RELIANCE.NS, TCS.NS"
  );
  const [allocationsText, setAllocationsText] = useState(
    activePortfolio
      ? Object.entries(activePortfolio.allocations_pct)
          .map(([k, v]) => `${k}:${v}`)
          .join(", ")
      : "RELIANCE.NS:60, TCS.NS:40"
  );
  const [capital, setCapital] = useState(
    String(activePortfolio?.initial_investment ?? 100000)
  );

  const [preview, setPreview] = useState<ReportResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const buildPayload = (): ReportRequest => {
    if (reportKind === "single") {
      const useActiveRecords =
        activeAnalysis &&
        activeAnalysis.symbol === symbol.trim().toUpperCase() &&
        sourceMode === "Deterministic Sample Data"
          ? undefined
          : activeAnalysis &&
            activeAnalysis.symbol === symbol.trim().toUpperCase()
          ? activeAnalysis.series.map((pt) => ({
              date: pt.date,
              open: pt.open ?? pt.close,
              high: pt.high ?? pt.close,
              low: pt.low ?? pt.close,
              close: pt.close,
              volume: pt.volume ?? 0,
            }))
          : undefined;

      return {
        report_kind: "single",
        report_format: reportFormat,
        symbol: symbol.trim().toUpperCase(),
        source_mode: sourceMode,
        period,
        data_source_label: useActiveRecords ? activeAnalysis?.data_source : undefined,
        records: useActiveRecords,
      };
    }

    if (reportKind === "comparison") {
      const parsed = parseSymbolListInput(symbolsText);
      if (parsed.length < 2) {
        throw new Error("Enter at least two stock symbols for a comparison report.");
      }
      return {
        report_kind: "comparison",
        report_format: reportFormat,
        symbols: parsed,
        source_mode: sourceMode,
        period,
      };
    }

    // Portfolio report payload parsing
    const allocations: Record<string, number> = {};
    for (const chunk of allocationsText.split(",")) {
      const [rawSym, rawPct] = chunk.split(":").map((s) => s.trim());
      if (rawSym && rawPct !== undefined) {
        const pct = Number(rawPct);
        if (!Number.isFinite(pct)) {
          throw new Error(`Invalid allocation weight for ${rawSym}.`);
        }
        allocations[rawSym.toUpperCase()] = pct;
      }
    }
    if (Object.keys(allocations).length < 2) {
      throw new Error(
        "Enter allocations as SYMBOL:PCT pairs separated by commas (e.g. RELIANCE.NS:60, TCS.NS:40)."
      );
    }
    const capNum = Number(capital);
    if (!Number.isFinite(capNum) || capNum <= 0) {
      throw new Error("Starting capital must be positive.");
    }
    return {
      report_kind: "portfolio",
      report_format: reportFormat,
      allocations,
      initial_investment: capNum,
      source_mode: sourceMode,
      period,
    };
  };

  const handleGenerate = async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const payload = buildPayload();
      const res = await generateReportPreview(payload);
      setPreview(res);
    } catch (err) {
      setErrorMsg(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
          ? err.message
          : "Failed to generate report."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleDownload = async () => {
    setDownloading(true);
    setErrorMsg(null);
    try {
      const payload = buildPayload();
      await downloadGeneratedReport(payload);
    } catch (err) {
      setErrorMsg(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
          ? err.message
          : "Failed to download report."
      );
    } finally {
      setDownloading(false);
    }
  };

  const loadFromLatestSession = () => {
    if (reportKind === "single" && activeAnalysis) {
      setSymbol(activeAnalysis.symbol);
    } else if (reportKind === "comparison" && activeComparison) {
      setSymbolsText(activeComparison.symbols.join(", "));
    } else if (reportKind === "portfolio" && activePortfolio) {
      setAllocationsText(
        Object.entries(activePortfolio.allocations_pct)
          .map(([k, v]) => `${k}:${v}`)
          .join(", ")
      );
      setCapital(String(activePortfolio.initial_investment));
    }
  };

  return (
    <div className="space-y-6">
      <div className="panel-obsidian space-y-5 rounded-2xl p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-2xl font-semibold text-[#f4efe6]">
              Automated Analytical Report Generator
            </h2>
            <p className="mt-1 text-xs text-[#9b958a]">
              Produces auditable Markdown (.md) or Plain-Text (.txt) summaries directly
              from Python Phase 6 ReportGenerator with documented limitations.
            </p>
          </div>

          <button
            type="button"
            onClick={loadFromLatestSession}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#ead5ad]/25 bg-[#12151d] px-3 py-1.5 text-xs text-[#ead5ad] transition hover:border-[#ead5ad]/50"
          >
            <Sparkles className="h-3.5 w-3.5" />
            Fill From Active Session
          </button>
        </div>

        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <div>
            <label
              htmlFor="report-kind-select"
              className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
            >
              Report Type
            </label>
            <select
              id="report-kind-select"
              value={reportKind}
              onChange={(e) => setReportKind(e.target.value as ReportKind)}
              className="mt-1.5 w-full rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3.5 py-2 text-sm text-[#f4efe6]"
            >
              <option value="single">Single Stock Analysis</option>
              <option value="comparison">Multi-Stock Comparison</option>
              <option value="portfolio">Portfolio Simulation</option>
            </select>
          </div>

          <div>
            <label
              htmlFor="report-format-select"
              className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
            >
              Output Format
            </label>
            <select
              id="report-format-select"
              value={reportFormat}
              onChange={(e) => setReportFormat(e.target.value as ReportFormat)}
              className="mt-1.5 w-full rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3.5 py-2 text-sm text-[#f4efe6]"
            >
              <option value="markdown">Markdown (.md)</option>
              <option value="text">Plain Text (.txt)</option>
            </select>
          </div>

          <div>
            <label
              htmlFor="report-source-select"
              className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
            >
              Data Source
            </label>
            <select
              id="report-source-select"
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
            <label
              htmlFor="report-period-select"
              className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
            >
              Historical Period
            </label>
            <select
              id="report-period-select"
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
          </div>
        </div>

        {/* Kind-specific parameter inputs */}
        {reportKind === "single" ? (
          <div>
            <label
              htmlFor="report-single-symbol"
              className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
            >
              Stock Symbol
            </label>
            <input
              id="report-single-symbol"
              type="text"
              value={symbol}
              onChange={(e) => setSymbol(e.target.value)}
              className="mt-1.5 w-full max-w-md rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3.5 py-2 font-mono-tech text-sm text-[#f4efe6] uppercase"
            />
          </div>
        ) : null}

        {reportKind === "comparison" ? (
          <div>
            <label
              htmlFor="report-comparison-symbols"
              className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
            >
              Stock Symbols (Comma-Separated)
            </label>
            <input
              id="report-comparison-symbols"
              type="text"
              value={symbolsText}
              onChange={(e) => setSymbolsText(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3.5 py-2 font-mono-tech text-sm text-[#f4efe6] uppercase"
            />
          </div>
        ) : null}

        {reportKind === "portfolio" ? (
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label
                htmlFor="report-portfolio-alloc"
                className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
              >
                Allocations (SYMBOL:PCT, comma-separated)
              </label>
              <input
                id="report-portfolio-alloc"
                type="text"
                value={allocationsText}
                onChange={(e) => setAllocationsText(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3.5 py-2 font-mono-tech text-sm text-[#f4efe6] uppercase"
              />
            </div>
            <div>
              <label
                htmlFor="report-portfolio-capital"
                className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
              >
                Initial Hypothetical Capital
              </label>
              <input
                id="report-portfolio-capital"
                type="number"
                min={1}
                value={capital}
                onChange={(e) => setCapital(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3.5 py-2 font-mono-tech text-sm text-[#f4efe6]"
              />
            </div>
          </div>
        ) : null}

        <div className="flex flex-wrap gap-3 pt-1">
          <button
            type="button"
            onClick={handleGenerate}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#ead5ad] to-[#c8a464] px-5 py-2.5 text-sm font-semibold text-[#0a0b0e] transition hover:brightness-105 disabled:opacity-60"
          >
            <FileText className="h-4 w-4" />
            {loading ? "Generating..." : "Generate Report Preview"}
          </button>

          <button
            type="button"
            onClick={handleDownload}
            disabled={downloading}
            className="inline-flex items-center gap-2 rounded-xl border border-[#ead5ad]/30 bg-[#12151d] px-4 py-2.5 text-sm font-medium text-[#ead5ad] transition hover:border-[#ead5ad]/60 disabled:opacity-60"
          >
            <Download className="h-4 w-4" />
            {downloading
              ? "Downloading..."
              : `Download .${reportFormat === "markdown" ? "md" : "txt"}`}
          </button>
        </div>
      </div>

      {errorMsg ? (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-2xl border border-[#d16b6b]/40 bg-[#d16b6b]/10 p-4 text-xs text-[#f2b8b8]"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#d16b6b]" />
          <p>{errorMsg}</p>
        </div>
      ) : null}

      {preview ? (
        <div className="panel-obsidian rounded-2xl p-6">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#ead5ad]/12 pb-3">
            <div>
              <h3 className="font-display text-xl font-semibold text-[#f4efe6]">
                Generated Preview: {preview.filename}
              </h3>
              <p className="font-mono-tech text-[11px] text-[#8d887e]">
                {preview.content_type}
              </p>
            </div>
          </div>
          <pre className="mt-4 max-h-[520px] overflow-auto rounded-xl border border-white/10 bg-[#08090c] p-4 font-mono-tech text-xs leading-relaxed whitespace-pre-wrap text-[#e7e0d2]">
            {preview.content}
          </pre>
        </div>
      ) : null}
    </div>
  );
}
