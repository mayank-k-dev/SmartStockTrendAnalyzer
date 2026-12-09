"use client";

import {
  AlertCircle,
  CheckCircle2,
  Database,
  Download,
  FileSpreadsheet,
  FolderOpen,
  Play,
  RefreshCw,
  Upload,
} from "lucide-react";
import type { ChangeEvent } from "react";
import { useState } from "react";
import { useDashboard } from "@/components/dashboard/DashboardContext";
import {
  ApiError,
  analyzeCsvFile,
  downloadStoredStockCsv,
  previewCsvFile,
} from "@/lib/api";
import { formatPrice, formatSignedPercent } from "@/lib/formatters";
import type { CsvPreviewResponse } from "@/types/dashboard";

type HistoryTab = "stocks" | "analyses" | "comparisons" | "portfolios";

/**
 * Stage 7 SQLite Storage browser and CSV upload/validation/export workspace.
 */
export function SavedDataSection() {
  const {
    storageSummary,
    refreshStorageSummary,
    navigateToStockAnalysis,
    recordAnalysisResult,
    setActiveSection,
  } = useDashboard();

  const [activeTab, setActiveTab] = useState<HistoryTab>("stocks");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [symbolOverride, setSymbolOverride] = useState("");
  const [saveUploadToSqlite, setSaveUploadToSqlite] = useState(true);
  const [preview, setPreview] = useState<CsvPreviewResponse | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [analyzeLoading, setAnalyzeLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const handleRefresh = async () => {
    setRefreshing(true);
    setErrorMsg(null);
    await refreshStorageSummary();
    setRefreshing(false);
  };

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] ?? null;
    setSelectedFile(file);
    setPreview(null);
    setErrorMsg(null);
    setNotice(null);
  };

  const handlePreviewCsv = async () => {
    if (!selectedFile) {
      setErrorMsg("Choose a .csv file first.");
      return;
    }
    setPreviewLoading(true);
    setErrorMsg(null);
    setNotice(null);
    try {
      const res = await previewCsvFile(selectedFile);
      setPreview(res);
      if (!symbolOverride) {
        setSymbolOverride(res.inferred_symbol);
      }
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Failed to preview CSV file.");
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleAnalyzeCsv = async () => {
    if (!selectedFile) return;
    setAnalyzeLoading(true);
    setErrorMsg(null);
    try {
      const result = await analyzeCsvFile(
        selectedFile,
        symbolOverride || undefined,
        saveUploadToSqlite
      );
      recordAnalysisResult(result);
      if (saveUploadToSqlite) {
        await refreshStorageSummary();
      }
      setActiveSection("analysis");
    } catch (err) {
      setErrorMsg(
        err instanceof ApiError ? err.message : "Failed to preprocess and analyze CSV."
      );
    } finally {
      setAnalyzeLoading(false);
    }
  };

  const handleExportStock = async (symbol: string) => {
    setErrorMsg(null);
    try {
      const fname = await downloadStoredStockCsv(symbol);
      setNotice(`Exported stored SQLite prices: ${fname}`);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "CSV export failed.");
    }
  };

  return (
    <div className="space-y-6">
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
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{notice}</span>
        </div>
      ) : null}

      {/* CSV Upload, Validation Preview & Preprocessing */}
      <div className="panel-obsidian space-y-5 rounded-2xl p-6">
        <div>
          <h2 className="font-display text-2xl font-semibold text-[#f4efe6]">
            CSV Import, Validation & Preprocessing
          </h2>
          <p className="mt-1 text-xs text-[#9b958a]">
            Upload daily OHLCV CSV files (required columns: Date, Open, High, Low, Close,
            Volume). Missing values are reported transparently and dropped safely without
            inventing prices.
          </p>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          <div className="rounded-xl border border-dashed border-[#ead5ad]/25 bg-[#0c0e13] p-4">
            <label
              htmlFor="csv-upload-input"
              className="flex cursor-pointer flex-col items-center gap-2 text-center"
            >
              <Upload className="h-5 w-5 text-[#c8a464]" />
              <span className="text-xs font-medium text-[#ead5ad]">
                {selectedFile ? selectedFile.name : "Select .csv file (max 5 MB)"}
              </span>
              <span className="font-mono-tech text-[10px] text-[#8d887e]">
                Click to browse local filesystem
              </span>
              <input
                id="csv-upload-input"
                type="file"
                accept=".csv,text/csv"
                onChange={handleFileChange}
                className="sr-only"
              />
            </label>
          </div>

          <div className="space-y-3">
            <div>
              <label
                htmlFor="csv-symbol-input"
                className="block font-mono-tech text-[11px] uppercase tracking-[0.14em] text-[#c8a464]"
              >
                Ticker Symbol Label
              </label>
              <input
                id="csv-symbol-input"
                type="text"
                value={symbolOverride}
                onChange={(e) => setSymbolOverride(e.target.value)}
                placeholder="Auto-inferred from filename"
                className="mt-1.5 w-full rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3 py-2 font-mono-tech text-xs text-[#f4efe6] uppercase"
              />
            </div>

            <label className="flex items-center gap-2 text-xs text-[#b5afa4]">
              <input
                type="checkbox"
                checked={saveUploadToSqlite}
                onChange={(e) => setSaveUploadToSqlite(e.target.checked)}
                className="h-4 w-4 accent-[#c8a464]"
              />
              Also store validated rows in SQLite
            </label>
          </div>

          <div className="flex flex-col justify-center gap-2.5">
            <button
              type="button"
              onClick={handlePreviewCsv}
              disabled={!selectedFile || previewLoading}
              className="inline-flex items-center justify-center gap-2 rounded-xl border border-[#ead5ad]/30 bg-[#ead5ad]/12 px-4 py-2.5 text-xs font-semibold text-[#ead5ad] transition hover:bg-[#ead5ad]/20 disabled:opacity-50"
            >
              <FileSpreadsheet className="h-4 w-4" />
              {previewLoading ? "Validating..." : "1. Preview & Validate CSV"}
            </button>

            <button
              type="button"
              onClick={handleAnalyzeCsv}
              disabled={!preview?.is_valid_for_analysis || analyzeLoading}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#ead5ad] to-[#c8a464] px-4 py-2.5 text-xs font-semibold text-[#0a0b0e] transition hover:brightness-105 disabled:opacity-40"
            >
              <Play className="h-4 w-4" />
              {analyzeLoading ? "Analyzing..." : "2. Analyze & Open Charts"}
            </button>
          </div>
        </div>

        {/* Validation Preview Output */}
        {preview ? (
          <div className="space-y-4 rounded-2xl border border-white/10 bg-[#0b0c10] p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                {preview.is_valid_for_analysis ? (
                  <CheckCircle2 className="h-4 w-4 text-[#7ad0a0]" />
                ) : (
                  <AlertCircle className="h-4 w-4 text-[#e58b8b]" />
                )}
                <span className="text-xs font-semibold text-[#f4efe6]">
                  {preview.validation_message}
                </span>
              </div>
              <span className="font-mono-tech text-[11px] text-[#9b958a]">
                Rows: {preview.total_rows} · Valid after cleaning:{" "}
                {preview.valid_rows_after_cleaning} · Duplicates:{" "}
                {preview.duplicate_date_count}
              </span>
            </div>

            {preview.missing_required_columns.length > 0 ? (
              <p className="font-mono-tech text-xs text-[#e58b8b]">
                Missing required columns: {preview.missing_required_columns.join(", ")}
              </p>
            ) : null}

            <div className="flex flex-wrap gap-2 font-mono-tech text-[10px]">
              {Object.entries(preview.null_counts).map(([col, cnt]) => (
                <span
                  key={col}
                  className={`rounded border px-2 py-0.5 ${
                    cnt > 0
                      ? "border-[#d4a656]/40 bg-[#d4a656]/10 text-[#ead5ad]"
                      : "border-white/10 bg-white/5 text-[#9b958a]"
                  }`}
                >
                  {col}: {cnt} null(s)
                </span>
              ))}
            </div>

            {preview.preview_rows.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left font-mono-tech text-[11px]">
                  <thead>
                    <tr className="border-b border-white/10 text-[#8d887e]">
                      {preview.columns_detected.map((col) => (
                        <th key={col} className="py-2 pr-4">
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5 text-[#b5afa4]">
                    {preview.preview_rows.map((row, idx) => (
                      <tr key={idx}>
                        {preview.columns_detected.map((col) => (
                          <td key={col} className="py-1.5 pr-4">
                            {row[col] === null || row[col] === undefined
                              ? "NULL"
                              : String(row[col])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
          </div>
        ) : null}
      </div>

      {/* SQLite Persistent Storage Browser */}
      <div className="panel-obsidian space-y-5 rounded-2xl p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#ead5ad]/10 pb-4">
          <div className="flex items-center gap-3">
            <Database className="h-5 w-5 text-[#c8a464]" />
            <div>
              <h2 className="font-display text-2xl font-semibold text-[#f4efe6]">
                SQLite Database Archive
              </h2>
              <p className="font-mono-tech text-xs text-[#9b958a]">
                File: {storageSummary?.db_filename ?? "smart_stock_analyzer.db"} · Tables:{" "}
                {(storageSummary?.tables ?? []).join(", ") || "Not queried yet"}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={handleRefresh}
            className="inline-flex items-center gap-2 rounded-xl border border-[#ead5ad]/25 bg-[#12141b] px-3.5 py-2 text-xs text-[#ead5ad] transition hover:border-[#ead5ad]/50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} />
            Refresh DB
          </button>
        </div>

        {/* Sub-tabs */}
        <div className="flex flex-wrap gap-2">
          {(
            [
              ["stocks", `Saved Prices (${storageSummary?.saved_stocks.length ?? 0})`],
              ["analyses", `Analyses (${storageSummary?.recent_analyses.length ?? 0})`],
              [
                "comparisons",
                `Comparisons (${storageSummary?.recent_comparisons.length ?? 0})`,
              ],
              [
                "portfolios",
                `Portfolios (${storageSummary?.recent_portfolios.length ?? 0})`,
              ],
            ] as Array<[HistoryTab, string]>
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => setActiveTab(id)}
              className={`rounded-xl border px-3.5 py-1.5 font-mono-tech text-xs transition ${
                activeTab === id
                  ? "border-[#ead5ad]/45 bg-[#ead5ad]/15 text-[#ead5ad]"
                  : "border-white/10 bg-white/[0.03] text-[#9b958a] hover:text-[#f4efe6]"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {activeTab === "stocks" ? (
          storageSummary?.saved_stocks.length ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-white/10 font-mono-tech text-[10px] uppercase tracking-[0.14em] text-[#8d887e]">
                    <th className="py-2.5 pr-4">Symbol</th>
                    <th className="py-2.5 pr-4">Records</th>
                    <th className="py-2.5 pr-4">Date Range</th>
                    <th className="py-2.5 pr-4">Source</th>
                    <th className="py-2.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {storageSummary.saved_stocks.map((item) => (
                    <tr key={item.symbol} className="hover:bg-white/[0.02]">
                      <td className="py-3 pr-4 font-mono-tech font-semibold text-[#ead5ad]">
                        {item.symbol}
                      </td>
                      <td className="py-3 pr-4 font-mono-tech text-[#f4efe6]">
                        {item.record_count}
                      </td>
                      <td className="py-3 pr-4 font-mono-tech text-[#b5afa4]">
                        {item.start_date} to {item.end_date}
                      </td>
                      <td className="py-3 pr-4 text-[#9b958a]">{item.data_source}</td>
                      <td className="py-3 text-right">
                        <div className="inline-flex flex-wrap gap-2">
                          <button
                            type="button"
                            onClick={() =>
                              navigateToStockAnalysis(item.symbol, "SQLite Database")
                            }
                            className="inline-flex items-center gap-1 rounded-lg border border-sky-400/35 bg-sky-400/12 px-2.5 py-1 text-[11px] text-sky-200 hover:bg-sky-400/20"
                          >
                            <FolderOpen className="h-3 w-3" />
                            Load Offline
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleExportStock(item.symbol)}
                            className="inline-flex items-center gap-1 rounded-lg border border-[#ead5ad]/25 bg-[#12151d] px-2.5 py-1 text-[11px] text-[#ead5ad]"
                          >
                            <Download className="h-3 w-3" />
                            Export CSV
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="py-6 text-center text-xs text-[#8d887e]">
              No stock histories saved in SQLite yet. Save any dataset from Stock Analysis
              or CSV Upload.
            </p>
          )
        ) : null}

        {activeTab === "analyses" ? (
          storageSummary?.recent_analyses.length ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left font-mono-tech text-xs">
                <thead>
                  <tr className="border-b border-white/10 text-[10px] uppercase text-[#8d887e]">
                    <th className="py-2 pr-4">ID</th>
                    <th className="py-2 pr-4">Symbol</th>
                    <th className="py-2 pr-4">Window</th>
                    <th className="py-2 pr-4">Latest Close</th>
                    <th className="py-2 pr-4">Cum. Return</th>
                    <th className="py-2">Trend</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5 text-[#b5afa4]">
                  {storageSummary.recent_analyses.map((row) => (
                    <tr key={String(row.id)}>
                      <td className="py-2.5 pr-4">#{String(row.id)}</td>
                      <td className="py-2.5 pr-4 font-semibold text-[#ead5ad]">
                        {String(row.symbol)}
                      </td>
                      <td className="py-2.5 pr-4">
                        {String(row.start_date)} to {String(row.end_date)}
                      </td>
                      <td className="py-2.5 pr-4 text-[#f4efe6]">
                        {formatPrice(Number(row.latest_close))}
                      </td>
                      <td className="py-2.5 pr-4">
                        {formatSignedPercent(
                          row.cumulative_return === null
                            ? null
                            : Number(row.cumulative_return)
                        )}
                      </td>
                      <td className="py-2.5 text-[#ead5ad]">
                        {String(row.trend_label)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="py-6 text-center text-xs text-[#8d887e]">
              No saved analysis snapshots yet.
            </p>
          )
        ) : null}

        {activeTab === "comparisons" ? (
          storageSummary?.recent_comparisons.length ? (
            <div className="space-y-2.5">
              {storageSummary.recent_comparisons.map((row) => (
                <div
                  key={String(row.id)}
                  className="rounded-xl border border-white/10 bg-[#0d0f14] p-3.5 text-xs"
                >
                  <div className="flex flex-wrap justify-between gap-2 font-mono-tech">
                    <span className="font-semibold text-[#ead5ad]">
                      #{String(row.id)} ·{" "}
                      {Array.isArray(row.symbols)
                        ? row.symbols.join(" vs ")
                        : String(row.symbols)}
                    </span>
                    <span className="text-[#9b958a]">
                      {String(row.common_start_date)} to {String(row.common_end_date)} (
                      {String(row.common_trading_days)} days)
                    </span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="py-6 text-center text-xs text-[#8d887e]">
              No saved comparison runs yet.
            </p>
          )
        ) : null}

        {activeTab === "portfolios" ? (
          storageSummary?.recent_portfolios.length ? (
            <div className="space-y-2.5">
              {storageSummary.recent_portfolios.map((row) => (
                <div
                  key={String(row.id)}
                  className="rounded-xl border border-white/10 bg-[#0d0f14] p-3.5 text-xs"
                >
                  <div className="flex flex-wrap justify-between gap-2 font-mono-tech">
                    <span className="font-semibold text-[#ead5ad]">
                      #{String(row.id)} · Capital:{" "}
                      {formatPrice(Number(row.initial_investment))} → Final:{" "}
                      {formatPrice(Number(row.final_value))}
                    </span>
                    <span className="text-[#7ad0a0]">
                      Return:{" "}
                      {formatSignedPercent(Number(row.total_return))} (
                      {String(row.start_date)} to {String(row.end_date)})
                    </span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="py-6 text-center text-xs text-[#8d887e]">
              No saved portfolio simulations yet.
            </p>
          )
        ) : null}
      </div>
    </div>
  );
}
