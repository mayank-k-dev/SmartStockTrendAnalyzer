"use client";

import { RefreshCw } from "lucide-react";
import { useBackendHealth } from "@/hooks/useBackendHealth";

interface BackendStatusBadgeProps {
  compact?: boolean;
}

/**
 * Displays live connection state against FastAPI GET /api/health with clean error feedback.
 */
export function BackendStatusBadge({ compact = false }: BackendStatusBadgeProps) {
  const { status, health, error, refresh } = useBackendHealth(false);

  const dotColor =
    status === "connected"
      ? "bg-[#68b88a] shadow-[0_0_8px_rgba(104,184,138,0.65)]"
      : status === "checking"
        ? "bg-[#d4a656] animate-pulse"
        : "bg-[#d16b6b]";

  const label =
    status === "connected"
      ? `API Online (${health?.version ?? "2.0"})`
      : status === "checking"
        ? "Checking API..."
        : "API Offline";

  return (
    <div
      className="inline-flex items-center gap-2 rounded-full border border-[#ead5ad]/15 bg-[#111318]/90 px-3 py-1.5 text-xs text-[#b5afa4]"
      title={error ?? (health ? `${health.service} — ${health.timestamp_utc}` : label)}
    >
      <span className={`h-2 w-2 rounded-full ${dotColor}`} aria-hidden="true" />
      <span className="font-mono-tech tracking-tight">{compact && status === "connected" ? "API Live" : label}</span>
      <button
        type="button"
        onClick={refresh}
        aria-label="Refresh backend connection status"
        className="ml-0.5 rounded-full p-0.5 text-[#7b776e] transition-colors hover:text-[#ead5ad] focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#ead5ad]"
      >
        <RefreshCw className={`h-3 w-3 ${status === "checking" ? "animate-spin" : ""}`} />
      </button>
    </div>
  );
}
