"use client";

import type { ReactNode } from "react";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  checkBackendHealth,
  fetchStorageSummary,
  fetchSupportedStocks,
  type HealthResponse,
} from "@/lib/api";
import type {
  ComparisonResponse,
  DashboardSectionId,
  DataSourceMode,
  PeriodOption,
  PortfolioResponse,
  SingleAnalysisResponse,
  StocksCatalogResponse,
  StorageSummaryResponse,
} from "@/types/dashboard";

export interface RecentAnalysisEntry {
  symbol: string;
  latestClose: number;
  dailyReturn: number | null;
  cumulativeReturn: number | null;
  trendLabel: string;
  dataSource: string;
  startDate: string;
  endDate: string;
}

interface DashboardContextValue {
  activeSection: DashboardSectionId;
  setActiveSection: (section: DashboardSectionId) => void;
  defaultSource: DataSourceMode;
  setDefaultSource: (source: DataSourceMode) => void;
  defaultPeriod: PeriodOption;
  setDefaultPeriod: (period: PeriodOption) => void;
  selectedSymbol: string;
  setSelectedSymbol: (symbol: string) => void;
  navigationNonce: number;
  navigateToStockAnalysis: (symbol: string, sourceOverride?: DataSourceMode) => void;
  pendingSourceOverride: DataSourceMode | null;
  clearPendingSourceOverride: () => void;
  backendStatus: "checking" | "online" | "offline";
  health: HealthResponse | null;
  catalog: StocksCatalogResponse | null;
  storageSummary: StorageSummaryResponse | null;
  refreshBackendMetadata: () => Promise<void>;
  refreshStorageSummary: () => Promise<void>;
  activeAnalysis: SingleAnalysisResponse | null;
  recordAnalysisResult: (result: SingleAnalysisResponse) => void;
  activeComparison: ComparisonResponse | null;
  setActiveComparison: (result: ComparisonResponse | null) => void;
  activePortfolio: PortfolioResponse | null;
  setActivePortfolio: (result: PortfolioResponse | null) => void;
  recentAnalyzed: RecentAnalysisEntry[];
  watchlist: string[];
  addToWatchlist: (symbol: string) => void;
  removeFromWatchlist: (symbol: string) => void;
}

const DashboardContext = createContext<DashboardContextValue | null>(null);

const INITIAL_WATCHLIST = [
  "RELIANCE.NS",
  "TCS.NS",
  "INFY.NS",
  "HDFCBANK.NS",
  "AAPL",
];

export function DashboardProvider({ children }: { children: ReactNode }) {
  const [activeSection, setActiveSection] = useState<DashboardSectionId>("overview");
  const [defaultSource, setDefaultSource] = useState<DataSourceMode>("Live Yahoo Finance");
  const [defaultPeriod, setDefaultPeriod] = useState<PeriodOption>("1y");
  const [selectedSymbol, setSelectedSymbol] = useState<string>("RELIANCE.NS");
  const [navigationNonce, setNavigationNonce] = useState<number>(0);
  const [pendingSourceOverride, setPendingSourceOverride] =
    useState<DataSourceMode | null>(null);

  const [backendStatus, setBackendStatus] = useState<"checking" | "online" | "offline">(
    "checking"
  );
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [catalog, setCatalog] = useState<StocksCatalogResponse | null>(null);
  const [storageSummary, setStorageSummary] = useState<StorageSummaryResponse | null>(
    null
  );

  const [activeAnalysis, setActiveAnalysis] = useState<SingleAnalysisResponse | null>(null);
  const [activeComparison, setActiveComparison] = useState<ComparisonResponse | null>(
    null
  );
  const [activePortfolio, setActivePortfolio] = useState<PortfolioResponse | null>(null);
  const [recentAnalyzed, setRecentAnalyzed] = useState<RecentAnalysisEntry[]>([]);
  const [watchlist, setWatchlist] = useState<string[]>(INITIAL_WATCHLIST);

  const refreshStorageSummary = useCallback(async () => {
    try {
      const summary = await fetchStorageSummary(25);
      setStorageSummary(summary);
    } catch {
      // Handled gracefully inside SavedDataSection when needed
    }
  }, []);

  const refreshBackendMetadata = useCallback(async () => {
    setBackendStatus("checking");
    try {
      const [h, c, s] = await Promise.all([
        checkBackendHealth(),
        fetchSupportedStocks(),
        fetchStorageSummary(25).catch(() => null),
      ]);
      setHealth(h);
      setCatalog(c);
      if (s) setStorageSummary(s);
      setBackendStatus("online");
    } catch {
      setBackendStatus("offline");
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [h, c, s] = await Promise.all([
          checkBackendHealth(),
          fetchSupportedStocks(),
          fetchStorageSummary(25).catch(() => null),
        ]);
        if (cancelled) return;
        setHealth(h);
        setCatalog(c);
        if (s) setStorageSummary(s);
        setBackendStatus("online");
      } catch {
        if (!cancelled) setBackendStatus("offline");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const recordAnalysisResult = useCallback((result: SingleAnalysisResponse) => {
    setActiveAnalysis(result);
    setSelectedSymbol(result.symbol);
    setRecentAnalyzed((prev) => {
      const nextItem: RecentAnalysisEntry = {
        symbol: result.symbol,
        latestClose: result.summary.latest_close,
        dailyReturn: result.summary.latest_daily_return,
        cumulativeReturn: result.summary.cumulative_return,
        trendLabel: result.trend.label,
        dataSource: result.data_source,
        startDate: result.summary.start_date,
        endDate: result.summary.end_date,
      };
      const filtered = prev.filter((item) => item.symbol !== result.symbol);
      return [nextItem, ...filtered].slice(0, 8);
    });
  }, []);

  const navigateToStockAnalysis = useCallback(
    (symbol: string, sourceOverride?: DataSourceMode) => {
      const clean = symbol.trim().toUpperCase();
      if (clean) {
        setSelectedSymbol(clean);
      }
      setPendingSourceOverride(sourceOverride ?? null);
      setNavigationNonce((n) => n + 1);
      setActiveSection("analysis");
    },
    []
  );

  const clearPendingSourceOverride = useCallback(() => {
    setPendingSourceOverride(null);
  }, []);

  const addToWatchlist = useCallback((symbol: string) => {
    const clean = symbol.trim().toUpperCase();
    if (!clean) return;
    setWatchlist((prev) => (prev.includes(clean) ? prev : [...prev, clean]));
  }, []);

  const removeFromWatchlist = useCallback((symbol: string) => {
    setWatchlist((prev) => prev.filter((item) => item !== symbol));
  }, []);

  return (
    <DashboardContext.Provider
      value={{
        activeSection,
        setActiveSection,
        defaultSource,
        setDefaultSource,
        defaultPeriod,
        setDefaultPeriod,
        selectedSymbol,
        setSelectedSymbol,
        navigationNonce,
        navigateToStockAnalysis,
        pendingSourceOverride,
        clearPendingSourceOverride,
        backendStatus,
        health,
        catalog,
        storageSummary,
        refreshBackendMetadata,
        refreshStorageSummary,
        activeAnalysis,
        recordAnalysisResult,
        activeComparison,
        setActiveComparison,
        activePortfolio,
        setActivePortfolio,
        recentAnalyzed,
        watchlist,
        addToWatchlist,
        removeFromWatchlist,
      }}
    >
      {children}
    </DashboardContext.Provider>
  );
}

export function useDashboard() {
  const ctx = useContext(DashboardContext);
  if (!ctx) {
    throw new Error("useDashboard must be used within a DashboardProvider");
  }
  return ctx;
}
