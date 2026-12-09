"use client";

import { CheckCircle2, RefreshCw, Server, Terminal } from "lucide-react";
import { useDashboard } from "@/components/dashboard/DashboardContext";
import { getApiBaseUrl } from "@/lib/api";
import type { DataSourceMode, PeriodOption } from "@/types/dashboard";

const SOURCE_MODES: DataSourceMode[] = [
  "Live Yahoo Finance",
  "Saved CSV File",
  "SQLite Database",
  "Deterministic Sample Data",
];

const PERIOD_OPTIONS: PeriodOption[] = ["1y", "5y", "10y", "20y"];

/**
 * Workspace preferences, FastAPI health diagnostics, and preserved Streamlit/CLI guide.
 */
export function SettingsSection() {
  const {
    defaultSource,
    setDefaultSource,
    defaultPeriod,
    setDefaultPeriod,
    backendStatus,
    health,
    refreshBackendMetadata,
  } = useDashboard();

  return (
    <div className="space-y-6">
      {/* Workspace Defaults */}
      <div className="panel-obsidian rounded-2xl p-6">
        <h2 className="font-display text-2xl font-semibold text-[#f4efe6]">
          Workspace Preferences
        </h2>
        <p className="mt-1 text-xs text-[#9b958a]">
          Set default source and historical lookback window used when navigating to
          Single Stock, Comparison, or Portfolio workspaces.
        </p>

        <div className="mt-5 grid gap-5 md:grid-cols-2">
          <div>
            <label
              htmlFor="default-source-select"
              className="block font-mono-tech text-[11px] uppercase tracking-[0.16em] text-[#c8a464]"
            >
              Default Data Source
            </label>
            <select
              id="default-source-select"
              value={defaultSource}
              onChange={(e) => setDefaultSource(e.target.value as DataSourceMode)}
              className="mt-2 w-full rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3.5 py-2.5 text-sm text-[#f4efe6] focus:border-[#ead5ad]/60 focus:outline-none"
            >
              {SOURCE_MODES.map((mode) => (
                <option key={mode} value={mode}>
                  {mode}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="default-period-select"
              className="block font-mono-tech text-[11px] uppercase tracking-[0.16em] text-[#c8a464]"
            >
              Default Historical Period
            </label>
            <select
              id="default-period-select"
              value={defaultPeriod}
              onChange={(e) => setDefaultPeriod(e.target.value as PeriodOption)}
              className="mt-2 w-full rounded-xl border border-[#ead5ad]/20 bg-[#0d0f14] px-3.5 py-2.5 text-sm text-[#f4efe6] focus:border-[#ead5ad]/60 focus:outline-none"
            >
              {PERIOD_OPTIONS.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* Backend API Connection & Module Readiness */}
      <div className="panel-obsidian rounded-2xl p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#ead5ad]/10 pb-4">
          <div className="flex items-center gap-3">
            <Server className="h-5 w-5 text-[#c8a464]" />
            <div>
              <h3 className="font-display text-xl font-semibold text-[#f4efe6]">
                FastAPI Backend Connection
              </h3>
              <p className="font-mono-tech text-xs text-[#9b958a]">
                Endpoint: {getApiBaseUrl()}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={refreshBackendMetadata}
            className="inline-flex items-center gap-2 rounded-xl border border-[#ead5ad]/30 bg-[#ead5ad]/12 px-3.5 py-2 text-xs font-medium text-[#ead5ad] transition hover:bg-[#ead5ad]/20"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${backendStatus === "checking" ? "animate-spin" : ""}`}
            />
            Re-check Health
          </button>
        </div>

        {health ? (
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {Object.entries(health.modules_ready).map(([mod, ready]) => (
              <div
                key={mod}
                className="flex items-center justify-between rounded-xl border border-white/10 bg-[#0d0f14] px-3.5 py-2.5 font-mono-tech text-xs"
              >
                <span className="text-[#b5afa4]">{mod}</span>
                <span className="inline-flex items-center gap-1 text-[#7ad0a0]">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {ready ? "Loaded" : "Unavailable"}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="mt-4 text-xs text-[#e58b8b]">
            Backend health could not be verified. Start uvicorn via{" "}
            <code className="font-mono-tech text-[#ead5ad]">
              uvicorn backend.main:app --reload
            </code>
            .
          </p>
        )}
      </div>

      {/* Preserved Original Fallbacks */}
      <div className="panel-obsidian rounded-2xl p-6">
        <div className="flex items-center gap-2.5">
          <Terminal className="h-5 w-5 text-[#c8a464]" />
          <h3 className="font-display text-xl font-semibold text-[#f4efe6]">
            Original Streamlit & CLI Applications Preserved
          </h3>
        </div>
        <p className="mt-2 text-xs leading-relaxed text-[#b5afa4]">
          All Phase 1–7 Python modules remain completely untouched. You can run the
          original Streamlit dashboard or CLI demos at any time alongside Next.js + FastAPI:
        </p>
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          <div className="rounded-xl border border-white/10 bg-[#0b0c10] p-3.5 font-mono-tech text-xs text-[#ead5ad]">
            streamlit run app.py
          </div>
          <div className="rounded-xl border border-white/10 bg-[#0b0c10] p-3.5 font-mono-tech text-xs text-[#ead5ad]">
            python cli.py --help
          </div>
        </div>
      </div>
    </div>
  );
}
