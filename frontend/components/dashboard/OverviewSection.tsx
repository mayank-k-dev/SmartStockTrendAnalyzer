"use client";

import {
  Activity,
  ArrowRight,
  Database,
  Layers,
  PieChart,
  Plus,
  Search,
  Server,
  Trash2,
  TrendingUp,
} from "lucide-react";
import type { FormEvent } from "react";
import { useMemo, useState } from "react";
import { useDashboard } from "@/components/dashboard/DashboardContext";
import { MetricCard } from "@/components/dashboard/MetricCard";
import { SourceBadge } from "@/components/dashboard/SourceBadge";
import {
  formatCompactNumber,
  formatPrice,
  formatSignedPercent,
  getTrendBadgeTheme,
  validateTickerSymbol,
} from "@/lib/formatters";

/**
 * Market Overview workspace displaying preset catalog, watchlist, SQLite
 * availability, and recently analyzed session snapshots without fabricated prices.
 */
export function OverviewSection() {
  const {
    catalog,
    health,
    storageSummary,
    activeAnalysis,
    recentAnalyzed,
    watchlist,
    addToWatchlist,
    removeFromWatchlist,
    navigateToStockAnalysis,
    setActiveSection,
  } = useDashboard();

  const [searchQuery, setSearchQuery] = useState("");
  const [newWatchlistTicker, setNewWatchlistTicker] = useState("");
  const [watchlistError, setWatchlistError] = useState<string | null>(null);

  const presetMap = useMemo(() => {
    const map = new Map<string, (NonNullable<typeof catalog>["stocks"])[number]>();
    for (const item of catalog?.stocks ?? []) {
      map.set(item.symbol, item);
    }
    return map;
  }, [catalog]);

  const sqliteSymbolsSet = useMemo(
    () => new Set(catalog?.sqlite_symbols ?? []),
    [catalog]
  );

  const recentMap = useMemo(() => {
    const map = new Map(recentAnalyzed.map((r) => [r.symbol, r]));
    return map;
  }, [recentAnalyzed]);

  const filteredWatchlist = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return watchlist;
    return watchlist.filter((sym) => {
      const meta = presetMap.get(sym);
      return (
        sym.toLowerCase().includes(q) ||
        (meta?.name.toLowerCase().includes(q) ?? false) ||
        (meta?.sector.toLowerCase().includes(q) ?? false)
      );
    });
  }, [presetMap, searchQuery, watchlist]);

  const handleAddWatchlist = (e: FormEvent) => {
    e.preventDefault();
    const check = validateTickerSymbol(newWatchlistTicker);
    if (!check.valid) {
      setWatchlistError(check.error ?? "Invalid ticker");
      return;
    }
    addToWatchlist(check.symbol);
    setNewWatchlistTicker("");
    setWatchlistError(null);
  };

  const modulesReadyCount = health
    ? Object.values(health.modules_ready).filter(Boolean).length
    : 0;
  const totalModules = health ? Object.keys(health.modules_ready).length : 9;

  const trendTheme = getTrendBadgeTheme(activeAnalysis?.trend.label);

  return (
    <div className="space-y-6">
      {/* Honest historical data disclosure */}
      <div className="panel-obsidian flex flex-col justify-between gap-4 rounded-2xl border-[#ead5ad]/20 p-5 sm:flex-row sm:items-center">
        <div>
          <p className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-[#c8a464]">
            Historical Market Intelligence
          </p>
          <p className="mt-1 text-sm text-[#b5afa4]">
            All prices, moving averages, and simulations strictly use historical daily
            datasets from Live Yahoo Finance, Saved CSVs, SQLite storage, or explicit
            Deterministic Sample data. Market figures are never fabricated.
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap gap-2">
          <button
            type="button"
            onClick={() => navigateToStockAnalysis("RELIANCE.NS", "Saved CSV File")}
            className="rounded-xl border border-[#ead5ad]/30 bg-[#ead5ad]/10 px-3.5 py-2 text-xs font-medium text-[#ead5ad] transition hover:bg-[#ead5ad]/20"
          >
            Analyze Saved CSV
          </button>
          <button
            type="button"
            onClick={() => navigateToStockAnalysis("RELIANCE.NS", "Deterministic Sample Data")}
            className="rounded-xl border border-white/15 bg-white/[0.04] px-3.5 py-2 text-xs font-medium text-[#f4efe6] transition hover:border-[#ead5ad]/40"
          >
            Run Offline Sample
          </button>
        </div>
      </div>

      {/* Platform & Session KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Engine Readiness"
          value={health ? `${modulesReadyCount} / ${totalModules}` : "Pending"}
          sublabel="Python analytics & storage classes wired"
          tone="gold"
          icon={<Server className="h-4 w-4" />}
        />
        <MetricCard
          label="Saved SQLite Tickers"
          value={String(storageSummary?.saved_stocks.length ?? catalog?.sqlite_symbols.length ?? 0)}
          sublabel={`${catalog?.saved_csv_files.length ?? 0} local CSV dataset(s) available`}
          icon={<Database className="h-4 w-4" />}
        />
        <MetricCard
          label="Supported Lookbacks"
          value={(catalog?.supported_periods ?? ["1y", "5y", "10y", "20y"]).join(" · ")}
          sublabel="Plus custom start/end date windows"
          icon={<Activity className="h-4 w-4" />}
        />
        <MetricCard
          label={activeAnalysis ? `${activeAnalysis.symbol} Latest` : "Session Analyses"}
          value={
            activeAnalysis
              ? formatPrice(activeAnalysis.summary.latest_close)
              : String(recentAnalyzed.length)
          }
          sublabel={
            activeAnalysis
              ? `${formatSignedPercent(activeAnalysis.summary.cumulative_return)} cumulative return`
              : "Run any ticker to populate KPIs"
          }
          tone={
            activeAnalysis
              ? (activeAnalysis.summary.cumulative_return ?? 0) >= 0
                ? "positive"
                : "negative"
              : "default"
          }
          badge={
            activeAnalysis ? (
              <span
                className={`rounded-full border px-2 py-0.5 font-mono-tech text-[10px] ${trendTheme.bg} ${trendTheme.border} ${trendTheme.text}`}
              >
                {activeAnalysis.trend.label}
              </span>
            ) : undefined
          }
          icon={<TrendingUp className="h-4 w-4" />}
        />
      </div>

      {/* Active session spotlight OR quick start */}
      {activeAnalysis ? (
        <div className="panel-obsidian rounded-2xl p-6">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#ead5ad]/10 pb-4">
            <div>
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="font-display text-2xl font-semibold text-[#f4efe6]">
                  Latest Analyzed Snapshot: {activeAnalysis.symbol}
                </h2>
                <SourceBadge sourceLabel={activeAnalysis.data_source} />
              </div>
              <p className="mt-1 font-mono-tech text-xs text-[#9b958a]">
                Window: {activeAnalysis.summary.start_date} to{" "}
                {activeAnalysis.summary.end_date} (
                {activeAnalysis.summary.total_trading_days} trading days)
              </p>
            </div>
            <button
              type="button"
              onClick={() => setActiveSection("analysis")}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#ead5ad] to-[#c8a464] px-4 py-2 text-xs font-semibold text-[#0a0b0e] transition hover:brightness-105"
            >
              Open Full Charts
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-white/10 bg-[#0d0f14] p-4">
              <span className="font-mono-tech text-[11px] uppercase text-[#8d887e]">
                Daily Return
              </span>
              <p className="mt-1 font-mono-tech text-lg font-semibold text-[#f4efe6]">
                {formatSignedPercent(activeAnalysis.summary.latest_daily_return)}
              </p>
            </div>
            <div className="rounded-xl border border-white/10 bg-[#0d0f14] p-4">
              <span className="font-mono-tech text-[11px] uppercase text-[#8d887e]">
                SMA 20 / SMA 50
              </span>
              <p className="mt-1 font-mono-tech text-lg font-semibold text-[#ead5ad]">
                {formatPrice(activeAnalysis.summary.sma_20)} /{" "}
                {formatPrice(activeAnalysis.summary.sma_50)}
              </p>
            </div>
            <div className="rounded-xl border border-white/10 bg-[#0d0f14] p-4">
              <span className="font-mono-tech text-[11px] uppercase text-[#8d887e]">
                20d Rolling Volatility
              </span>
              <p className="mt-1 font-mono-tech text-lg font-semibold text-[#f4efe6]">
                {activeAnalysis.summary.rolling_volatility !== null
                  ? `${(activeAnalysis.summary.rolling_volatility * 100).toFixed(2)}%`
                  : "Unavailable"}
              </p>
            </div>
            <div className="rounded-xl border border-white/10 bg-[#0d0f14] p-4">
              <span className="font-mono-tech text-[11px] uppercase text-[#8d887e]">
                Rule Classification
              </span>
              <p className="mt-1 font-mono-tech text-lg font-semibold text-[#ead5ad]">
                {activeAnalysis.trend.label}
              </p>
            </div>
          </div>
        </div>
      ) : null}

      {/* Watchlist & Searchable Symbol Directory */}
      <div className="panel-obsidian rounded-2xl p-6">
        <div className="flex flex-col justify-between gap-4 border-b border-[#ead5ad]/10 pb-4 md:flex-row md:items-center">
          <div>
            <h2 className="font-display text-2xl font-semibold text-[#f4efe6]">
              Stock Watchlist & Quick Launch
            </h2>
            <p className="mt-1 text-xs text-[#9b958a]">
              Search preset NSE/NASDAQ tickers or add any Yahoo Finance ticker (live,
              saved CSV, SQLite, or offline sample).
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="relative">
              <Search
                className="pointer-events-none absolute top-2.5 left-3 h-3.5 w-3.5 text-[#8d887e]"
                aria-hidden="true"
              />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Filter watchlist..."
                className="w-44 rounded-xl border border-white/15 bg-[#0e1016] py-1.5 pr-3 pl-8 text-xs text-[#f4efe6] placeholder:text-[#6f6b63] focus:border-[#ead5ad]/45 focus:outline-none"
              />
            </div>

            <form onSubmit={handleAddWatchlist} className="flex items-center gap-1.5">
              <input
                type="text"
                value={newWatchlistTicker}
                onChange={(e) => {
                  setNewWatchlistTicker(e.target.value);
                  if (watchlistError) setWatchlistError(null);
                }}
                placeholder="Add ticker (e.g. MSFT)"
                className="w-40 rounded-xl border border-white/15 bg-[#0e1016] px-3 py-1.5 font-mono-tech text-xs text-[#f4efe6] placeholder:text-[#6f6b63] focus:border-[#ead5ad]/45 focus:outline-none"
              />
              <button
                type="submit"
                className="inline-flex items-center gap-1 rounded-xl border border-[#ead5ad]/30 bg-[#ead5ad]/12 px-3 py-1.5 text-xs font-medium text-[#ead5ad] transition hover:bg-[#ead5ad]/20"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                Add
              </button>
            </form>
          </div>
        </div>

        {watchlistError ? (
          <p className="mt-3 font-mono-tech text-xs text-[#e58b8b]">{watchlistError}</p>
        ) : null}

        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-white/10 font-mono-tech text-[10px] uppercase tracking-[0.16em] text-[#8d887e]">
                <th className="py-2.5 pr-4">Symbol</th>
                <th className="py-2.5 pr-4">Company / Exchange</th>
                <th className="py-2.5 pr-4">Local Availability</th>
                <th className="py-2.5 pr-4">Session Result</th>
                <th className="py-2.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {filteredWatchlist.map((symbol) => {
                const preset = presetMap.get(symbol);
                const recent = recentMap.get(symbol);
                const hasCsv = preset?.has_local_csv || (catalog?.saved_csv_files.some((f) => f.inferred_symbol === symbol) ?? false);
                const hasSqlite = sqliteSymbolsSet.has(symbol);

                return (
                  <tr key={symbol} className="transition hover:bg-white/[0.02]">
                    <td className="py-3 pr-4 font-mono-tech font-semibold text-[#ead5ad]">
                      {symbol}
                    </td>
                    <td className="py-3 pr-4 text-[#b5afa4]">
                      {preset ? (
                        <div>
                          <span className="text-[#f4efe6]">{preset.name}</span>
                          <span className="ml-2 font-mono-tech text-[10px] text-[#8d887e]">
                            {preset.exchange} · {preset.currency}
                          </span>
                        </div>
                      ) : (
                        <span className="italic text-[#8d887e]">Custom Yahoo Finance ticker</span>
                      )}
                    </td>
                    <td className="py-3 pr-4">
                      <div className="flex flex-wrap gap-1.5 font-mono-tech text-[10px]">
                        {hasCsv ? (
                          <span className="rounded border border-amber-300/35 bg-amber-300/10 px-2 py-0.5 text-amber-200">
                            CSV Ready
                          </span>
                        ) : null}
                        {hasSqlite ? (
                          <span className="rounded border border-sky-400/35 bg-sky-400/10 px-2 py-0.5 text-sky-200">
                            SQLite Stored
                          </span>
                        ) : null}
                        {!hasCsv && !hasSqlite ? (
                          <span className="text-[#7b776e]">On-demand fetch / Sample</span>
                        ) : null}
                      </div>
                    </td>
                    <td className="py-3 pr-4 font-mono-tech">
                      {recent ? (
                        <span className="text-[#f4efe6]">
                          {formatPrice(recent.latestClose)} (
                          {formatSignedPercent(recent.cumulativeReturn)}) ·{" "}
                          <span className="text-[#ead5ad]">{recent.trendLabel}</span>
                        </span>
                      ) : (
                        <span className="text-[#6f6b63]">Not fetched yet</span>
                      )}
                    </td>
                    <td className="py-3 text-right">
                      <div className="inline-flex flex-wrap items-center justify-end gap-1.5">
                        <button
                          type="button"
                          onClick={() => navigateToStockAnalysis(symbol, "Live Yahoo Finance")}
                          className="rounded-lg border border-[#ead5ad]/30 bg-[#ead5ad]/10 px-2.5 py-1 text-[11px] font-medium text-[#ead5ad] transition hover:bg-[#ead5ad]/20"
                        >
                          Live
                        </button>
                        {hasCsv ? (
                          <button
                            type="button"
                            onClick={() => navigateToStockAnalysis(symbol, "Saved CSV File")}
                            className="rounded-lg border border-amber-300/30 bg-amber-300/10 px-2.5 py-1 text-[11px] text-amber-200 transition hover:bg-amber-300/20"
                          >
                            CSV
                          </button>
                        ) : null}
                        {hasSqlite ? (
                          <button
                            type="button"
                            onClick={() => navigateToStockAnalysis(symbol, "SQLite Database")}
                            className="rounded-lg border border-sky-400/30 bg-sky-400/10 px-2.5 py-1 text-[11px] text-sky-200 transition hover:bg-sky-400/20"
                          >
                            SQLite
                          </button>
                        ) : null}
                        <button
                          type="button"
                          onClick={() =>
                            navigateToStockAnalysis(symbol, "Deterministic Sample Data")
                          }
                          className="rounded-lg border border-white/15 bg-white/[0.04] px-2.5 py-1 text-[11px] text-[#b5afa4] transition hover:text-[#f4efe6]"
                        >
                          Sample
                        </button>
                        {watchlist.length > 1 ? (
                          <button
                            type="button"
                            onClick={() => removeFromWatchlist(symbol)}
                            aria-label={`Remove ${symbol} from watchlist`}
                            className="rounded-lg p-1 text-[#7b776e] transition hover:bg-[#d16b6b]/15 hover:text-[#e58b8b]"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Quick module shortcuts */}
      <div className="grid gap-4 md:grid-cols-3">
        <button
          type="button"
          onClick={() => setActiveSection("comparison")}
          className="panel-obsidian group flex items-center justify-between rounded-2xl p-5 text-left transition hover:border-[#ead5ad]/35"
        >
          <div>
            <p className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#c8a464]">
              Phase 4 Engine
            </p>
            <p className="font-display mt-1 text-xl font-semibold text-[#f4efe6]">
              Compare Stocks
            </p>
            <p className="mt-1 text-xs text-[#9b958a]">
              Base-100 aligned multi-stock comparison & volatility breakdown.
            </p>
          </div>
          <Layers className="h-5 w-5 text-[#c8a464] transition-transform group-hover:translate-x-0.5" />
        </button>

        <button
          type="button"
          onClick={() => setActiveSection("portfolio")}
          className="panel-obsidian group flex items-center justify-between rounded-2xl p-5 text-left transition hover:border-[#ead5ad]/35"
        >
          <div>
            <p className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#c8a464]">
              Phase 5 Engine
            </p>
            <p className="font-display mt-1 text-xl font-semibold text-[#f4efe6]">
              Simulate Portfolio
            </p>
            <p className="mt-1 text-xs text-[#9b958a]">
              Hypothetical 100%-allocated portfolio vs. equal-weight benchmark.
            </p>
          </div>
          <PieChart className="h-5 w-5 text-[#c8a464] transition-transform group-hover:translate-x-0.5" />
        </button>

        <button
          type="button"
          onClick={() => setActiveSection("saved-data")}
          className="panel-obsidian group flex items-center justify-between rounded-2xl p-5 text-left transition hover:border-[#ead5ad]/35"
        >
          <div>
            <p className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#c8a464]">
              Phase 6 Storage & CSV
            </p>
            <p className="font-display mt-1 text-xl font-semibold text-[#f4efe6]">
              Saved Data & Uploads
            </p>
            <p className="mt-1 text-xs text-[#9b958a]">
              Browse {formatCompactNumber(storageSummary?.saved_stocks.length ?? 0)} SQLite
              stocks or validate & analyze uploaded CSV files.
            </p>
          </div>
          <Database className="h-5 w-5 text-[#c8a464] transition-transform group-hover:translate-x-0.5" />
        </button>
      </div>
    </div>
  );
}
