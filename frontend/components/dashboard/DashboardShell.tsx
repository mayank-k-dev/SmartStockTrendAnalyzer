"use client";

import { AnimatePresence, motion } from "framer-motion";
import {
  Activity,
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  Database,
  FileText,
  Layers,
  LayoutDashboard,
  Menu,
  PieChart,
  RefreshCw,
  Search,
  Settings,
  X,
} from "lucide-react";
import Link from "next/link";
import type { FormEvent, ReactNode } from "react";
import { useEffect, useState } from "react";
import { useDashboard } from "@/components/dashboard/DashboardContext";
import { useReducedMotionPref } from "@/hooks/useReducedMotionPref";
import { validateTickerSymbol } from "@/lib/formatters";
import type { DashboardSectionId } from "@/types/dashboard";

interface NavSectionItem {
  id: DashboardSectionId;
  label: string;
  icon: typeof LayoutDashboard;
  badge?: string;
}

const SIDEBAR_SECTIONS: NavSectionItem[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "analysis", label: "Stock Analysis", icon: Activity },
  { id: "comparison", label: "Stock Comparison", icon: Layers },
  { id: "portfolio", label: "Portfolio Simulator", icon: PieChart },
  { id: "saved-data", label: "Saved Data", icon: Database },
  { id: "reports", label: "Reports", icon: FileText },
  { id: "settings", label: "Settings", icon: Settings },
];

export function DashboardShell({ children }: { children: ReactNode }) {
  const {
    activeSection,
    setActiveSection,
    navigateToStockAnalysis,
    backendStatus,
    catalog,
    refreshBackendMetadata,
  } = useDashboard();

  const prefersReduced = useReducedMotionPref();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [quickTicker, setQuickTicker] = useState("");
  const [quickError, setQuickError] = useState<string | null>(null);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMobileMenuOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const handleQuickSearch = (event: FormEvent) => {
    event.preventDefault();
    const check = validateTickerSymbol(quickTicker);
    if (!check.valid) {
      setQuickError(check.error ?? "Invalid ticker");
      return;
    }
    setQuickError(null);
    setQuickTicker("");
    navigateToStockAnalysis(check.symbol);
  };

  const handleSelectSection = (id: DashboardSectionId) => {
    setActiveSection(id);
    setMobileMenuOpen(false);
  };

  const activeTitle =
    SIDEBAR_SECTIONS.find((s) => s.id === activeSection)?.label ?? "Dashboard";

  return (
    <div className="flex min-h-screen overflow-x-hidden bg-[#0a0b0e] text-[#f4efe6]">
      {/* Desktop collapsible sidebar */}
      <aside
        aria-label="Dashboard workspace navigation"
        className={`hidden shrink-0 flex-col border-r border-[#ead5ad]/12 bg-[#08090c] transition-[width] duration-300 lg:flex ${
          sidebarCollapsed ? "w-[78px]" : "w-64"
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-[#ead5ad]/12 px-4">
          <Link
            href="/"
            className="flex items-center gap-2.5 overflow-hidden rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#ead5ad]"
          >
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#ead5ad]/30 bg-gradient-to-br from-[#1b1e27] to-[#0c0d11]">
              <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" aria-hidden="true">
                <path
                  d="M4 16.5L9.5 11L13.5 14L20 7"
                  stroke="#ead5ad"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
                <path
                  d="M16 7H20V11"
                  stroke="#c8a464"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </span>
            {!sidebarCollapsed && (
              <span className="flex flex-col leading-tight">
                <span className="font-display text-base font-semibold text-[#f4efe6]">
                  Smart Stock
                </span>
                <span className="font-mono-tech text-[9px] uppercase tracking-[0.2em] text-[#c8a464]">
                  Analytics 2.0
                </span>
              </span>
            )}
          </Link>

          <button
            type="button"
            onClick={() => setSidebarCollapsed((prev) => !prev)}
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="rounded-md p-1.5 text-[#9b958a] transition hover:bg-white/5 hover:text-[#ead5ad]"
          >
            {sidebarCollapsed ? (
              <ChevronRight className="h-4 w-4" />
            ) : (
              <ChevronLeft className="h-4 w-4" />
            )}
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {SIDEBAR_SECTIONS.map((item) => {
            const Icon = item.icon;
            const isActive = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleSelectSection(item.id)}
                title={sidebarCollapsed ? item.label : undefined}
                aria-current={isActive ? "page" : undefined}
                className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                  isActive
                    ? "border border-[#ead5ad]/30 bg-gradient-to-r from-[#ead5ad]/15 to-transparent text-[#ead5ad] shadow-[inset_0_1px_0_rgba(234,213,173,0.12)]"
                    : "border border-transparent text-[#b5afa4] hover:border-white/10 hover:bg-white/[0.03] hover:text-[#f4efe6]"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                {!sidebarCollapsed && <span className="truncate">{item.label}</span>}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-[#ead5ad]/10 p-3">
          <Link
            href="/"
            title={sidebarCollapsed ? "Back to Landing" : undefined}
            className="flex items-center gap-2.5 rounded-xl px-3 py-2 text-xs text-[#9b958a] transition hover:bg-white/[0.04] hover:text-[#ead5ad]"
          >
            <ArrowLeft className="h-4 w-4 shrink-0" aria-hidden="true" />
            {!sidebarCollapsed && <span>Back to Landing</span>}
          </Link>
        </div>
      </aside>

      {/* Mobile slide-over navigation drawer */}
      <AnimatePresence>
        {mobileMenuOpen && (
          <div className="fixed inset-0 z-50 flex lg:hidden" role="dialog" aria-modal="true">
            <div
              className="fixed inset-0 bg-black/75 backdrop-blur-sm"
              onClick={() => setMobileMenuOpen(false)}
            />
            <motion.aside
              initial={prefersReduced ? false : { x: -260 }}
              animate={{ x: 0 }}
              exit={prefersReduced ? undefined : { x: -260 }}
              transition={{ duration: 0.22 }}
              className="relative z-10 flex w-72 max-w-[85vw] flex-col border-r border-[#ead5ad]/20 bg-[#090a0d] p-4"
            >
              <div className="flex items-center justify-between border-b border-[#ead5ad]/12 pb-3">
                <span className="font-display text-lg font-semibold text-[#ead5ad]">
                  Smart Stock 2.0
                </span>
                <button
                  type="button"
                  onClick={() => setMobileMenuOpen(false)}
                  aria-label="Close navigation menu"
                  className="rounded-lg p-1.5 text-[#b5afa4] hover:bg-white/10"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
              <nav className="mt-4 flex-1 space-y-1">
                {SIDEBAR_SECTIONS.map((item) => {
                  const Icon = item.icon;
                  const isActive = activeSection === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleSelectSection(item.id)}
                      className={`flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium ${
                        isActive
                          ? "border border-[#ead5ad]/30 bg-[#ead5ad]/12 text-[#ead5ad]"
                          : "text-[#b5afa4] hover:bg-white/5 hover:text-[#f4efe6]"
                      }`}
                    >
                      <Icon className="h-4 w-4" aria-hidden="true" />
                      {item.label}
                    </button>
                  );
                })}
              </nav>
              <Link
                href="/"
                className="flex items-center gap-2 rounded-xl border border-[#ead5ad]/15 px-3.5 py-2.5 text-xs text-[#ead5ad]"
              >
                <ArrowLeft className="h-4 w-4" />
                Back to Landing Page
              </Link>
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      {/* Main dashboard column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top bar */}
        <header className="sticky top-0 z-30 border-b border-[#ead5ad]/12 bg-[#0a0b0e]/92 px-4 py-3 backdrop-blur-xl sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileMenuOpen(true)}
                aria-label="Open workspace navigation"
                className="rounded-lg border border-[#ead5ad]/20 p-2 text-[#ead5ad] lg:hidden"
              >
                <Menu className="h-4 w-4" />
              </button>
              <div>
                <p className="font-mono-tech text-[10px] uppercase tracking-[0.22em] text-[#c8a464]">
                  Financial Workspace
                </p>
                <h1 className="font-display text-xl font-semibold text-[#f4efe6] sm:text-2xl">
                  {activeTitle}
                </h1>
              </div>
            </div>

            <div className="flex flex-1 flex-wrap items-center justify-end gap-3 sm:flex-initial">
              {/* Quick stock search bar */}
              <form onSubmit={handleQuickSearch} className="relative flex items-center">
                <Search
                  className="pointer-events-none absolute left-3 h-3.5 w-3.5 text-[#8d887e]"
                  aria-hidden="true"
                />
                <input
                  type="text"
                  value={quickTicker}
                  onChange={(e) => {
                    setQuickTicker(e.target.value);
                    if (quickError) setQuickError(null);
                  }}
                  list="dashboard-ticker-suggestions"
                  placeholder="Jump to ticker (e.g. AAPL)"
                  aria-label="Quick stock ticker search"
                  className="w-44 rounded-xl border border-[#ead5ad]/18 bg-[#12141b] py-1.5 pr-16 pl-8 font-mono-tech text-xs text-[#f4efe6] placeholder:text-[#6f6b63] focus:border-[#ead5ad]/55 focus:outline-none sm:w-64"
                />
                <button
                  type="submit"
                  className="absolute right-1.5 rounded-lg bg-[#ead5ad]/15 px-2 py-1 font-mono-tech text-[10px] font-medium text-[#ead5ad] transition hover:bg-[#ead5ad]/25"
                >
                  Go
                </button>
                <datalist id="dashboard-ticker-suggestions">
                  {(catalog?.stocks ?? []).map((s) => (
                    <option key={s.symbol} value={s.symbol}>
                      {s.name}
                    </option>
                  ))}
                </datalist>
              </form>

              {/* Backend live pill */}
              <button
                type="button"
                onClick={refreshBackendMetadata}
                title="Refresh FastAPI backend status"
                className="inline-flex items-center gap-2 rounded-full border border-[#ead5ad]/20 bg-[#111318] px-3 py-1.5 font-mono-tech text-[11px] text-[#b5afa4] transition hover:border-[#ead5ad]/45 hover:text-[#f4efe6]"
              >
                <span
                  className={`h-2 w-2 rounded-full ${
                    backendStatus === "online"
                      ? "bg-[#68b88a]"
                      : backendStatus === "offline"
                      ? "bg-[#d16b6b]"
                      : "animate-pulse bg-[#d4a656]"
                  }`}
                />
                <span className="hidden sm:inline">
                  API {backendStatus === "online" ? "Connected" : backendStatus === "offline" ? "Offline" : "Checking"}
                </span>
                <RefreshCw
                  className={`h-3 w-3 ${backendStatus === "checking" ? "animate-spin" : ""}`}
                  aria-hidden="true"
                />
              </button>
            </div>
          </div>
          {quickError ? (
            <p className="mt-2 font-mono-tech text-xs text-[#e58b8b]">{quickError}</p>
          ) : null}
        </header>

        {/* Main workspace content with smooth reduced-motion-safe page transitions */}
        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-7xl">
            <AnimatePresence mode="wait">
              <motion.div
                key={activeSection}
                initial={prefersReduced ? false : { opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={prefersReduced ? undefined : { opacity: 0, y: -6 }}
                transition={{ duration: prefersReduced ? 0 : 0.22, ease: "easeOut" }}
              >
                {children}
              </motion.div>
            </AnimatePresence>
          </div>
        </main>
      </div>
    </div>
  );
}
