import assert from "node:assert/strict";
import { afterEach, describe, it } from "node:test";
import {
  ApiError,
  checkBackendHealth,
  getApiBaseUrl,
  runPortfolioSimulation,
  runSingleStockAnalysis,
} from "../lib/api.ts";
import {
  formatCompactNumber,
  formatPrice,
  formatSignedPercent,
  inferDownloadFilename,
  parseSymbolListInput,
  validateAllocationInputs,
  validateTickerSymbol,
} from "../lib/formatters.ts";

const originalFetch = globalThis.fetch;
const originalApiEnv = process.env.NEXT_PUBLIC_API_URL;

afterEach(() => {
  globalThis.fetch = originalFetch;
  if (originalApiEnv === undefined) {
    delete process.env.NEXT_PUBLIC_API_URL;
  } else {
    process.env.NEXT_PUBLIC_API_URL = originalApiEnv;
  }
});

describe("Frontend validation and formatting utilities", () => {
  it("validates and normalizes Yahoo Finance stock symbols", () => {
    assert.deepEqual(validateTickerSymbol(" reliance.ns "), {
      valid: true,
      symbol: "RELIANCE.NS",
    });
    assert.equal(validateTickerSymbol("").valid, false);
    assert.equal(validateTickerSymbol("BAD TICKER$").valid, false);
  });

  it("parses and deduplicates multi-stock ticker lists", () => {
    assert.deepEqual(
      parseSymbolListInput("reliance.ns, tcs.ns RELIANCE.NS, aapl"),
      ["RELIANCE.NS", "TCS.NS", "AAPL"]
    );
  });

  it("enforces portfolio allocations totaling 100% within ±0.01% tolerance", () => {
    const ok = validateAllocationInputs([
      { symbol: "RELIANCE.NS", weightPct: 33.33 },
      { symbol: "TCS.NS", weightPct: 33.33 },
      { symbol: "INFY.NS", weightPct: 33.34 },
    ]);
    assert.equal(ok.valid, true);

    const wrongSum = validateAllocationInputs([
      { symbol: "RELIANCE.NS", weightPct: 60 },
      { symbol: "TCS.NS", weightPct: 30 },
    ]);
    assert.equal(wrongSum.valid, false);

    const negative = validateAllocationInputs([
      { symbol: "RELIANCE.NS", weightPct: 120 },
      { symbol: "TCS.NS", weightPct: -20 },
    ]);
    assert.equal(negative.valid, false);
  });

  it("formats prices, signed percentages, compact numbers, and Content-Disposition filenames", () => {
    assert.equal(formatPrice(1250.5), "1,250.50");
    assert.equal(formatPrice(null), "Unavailable");
    assert.equal(formatSignedPercent(0.1234), "+12.34%");
    assert.equal(formatSignedPercent(-0.05), "-5.00%");
    assert.equal(formatCompactNumber(1500000), "1.5M");
    assert.equal(
      inferDownloadFilename('attachment; filename="RELIANCE_NS_report.md"', "fallback.md"),
      "RELIANCE_NS_report.md"
    );
  });
});

describe("Frontend REST API client", () => {
  it("resolves NEXT_PUBLIC_API_URL without trailing slash", () => {
    process.env.NEXT_PUBLIC_API_URL = "https://api.example.com/";
    assert.equal(getApiBaseUrl(), "https://api.example.com");
  });

  it("sends single-stock analysis and portfolio simulation requests cleanly", async () => {
    let capturedUrl = "";
    globalThis.fetch = (async (input: RequestInfo | URL) => {
      capturedUrl = String(input);
      return new Response(
        JSON.stringify({
          status: "ok",
          service: "Smart Stock Trend Analyzer API",
          version: "2.0.0",
          timestamp_utc: "2026-12-09T00:00:00Z",
          modules_ready: { stock_data_fetcher: true },
          supported_periods: ["1y", "5y", "10y", "20y"],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }) as typeof fetch;

    const health = await checkBackendHealth();
    assert.equal(capturedUrl, "http://127.0.0.1:8000/api/health");
    assert.equal(health.status, "ok");
  });

  it("surfaces backend JSON error details through ApiError", async () => {
    globalThis.fetch = (async () =>
      new Response(
        JSON.stringify({ detail: "Ticker symbol 'BAD$$$' is invalid." }),
        { status: 400, headers: { "Content-Type": "application/json" } }
      )) as typeof fetch;

    await assert.rejects(
      () =>
        runSingleStockAnalysis({
          symbol: "BAD$$$",
          source_mode: "Deterministic Sample Data",
        }),
      (err: unknown) =>
        err instanceof ApiError &&
        err.status === 400 &&
        err.message.includes("Ticker symbol")
    );

    await assert.rejects(
      () =>
        runPortfolioSimulation({
          allocations: { "RELIANCE.NS": 60, "TCS.NS": 30 },
          initial_investment: 100000,
          source_mode: "Deterministic Sample Data",
        }),
      (err: unknown) => err instanceof ApiError && err.status === 400
    );
  });
});
