"use client";

import { useCallback, useEffect, useState } from "react";
import {
  ApiError,
  checkBackendHealth,
  fetchSupportedStocks,
  HealthResponse,
  StocksResponse,
} from "@/lib/api";

export type ConnectionState = "checking" | "connected" | "offline";

export interface BackendState {
  status: ConnectionState;
  health: HealthResponse | null;
  stocks: StocksResponse | null;
  error: string | null;
  refresh: () => void;
}

/**
 * Fetch FastAPI /api/health (and optionally /api/stocks) with clean error handling.
 */
export function useBackendHealth(includeStocks = false): BackendState {
  const [status, setStatus] = useState<ConnectionState>("checking");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [stocks, setStocks] = useState<StocksResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [trigger, setTrigger] = useState(0);

  const refresh = useCallback(() => {
    setStatus("checking");
    setError(null);
    setTrigger((n) => n + 1);
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const healthData = await checkBackendHealth();
        const stocksData = includeStocks ? await fetchSupportedStocks() : null;
        if (cancelled) return;
        setHealth(healthData);
        setStocks(stocksData);
        setStatus("connected");
        setError(null);
      } catch (err) {
        if (cancelled) return;
        setHealth(null);
        setStocks(null);
        setStatus("offline");
        setError(
          err instanceof ApiError
            ? err.message
            : "Unexpected error checking backend connectivity."
        );
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [includeStocks, trigger]);

  return { status, health, stocks, error, refresh };
}
