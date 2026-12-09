/**
 * Frontend REST API client connecting Next.js to the FastAPI backend.
 * Keeps all network requests, timeout logic, file downloads, and error handling
 * strictly separate from React UI components.
 */

import { inferDownloadFilename } from "./formatters.ts";
import type {
  ComparisonRequest,
  ComparisonResponse,
  CsvPreviewResponse,
  DuplicatePolicy,
  OhlcvPayloadRow,
  PortfolioRequest,
  PortfolioResponse,
  ReportRequest,
  ReportResponse,
  SaveStockResponse,
  SingleAnalysisRequest,
  SingleAnalysisResponse,
  StocksCatalogResponse,
  StorageSaveIdResponse,
  StorageSummaryResponse,
  StoredStockDataResponse,
} from "@/types/dashboard";

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  timestamp_utc: string;
  modules_ready: Record<string, boolean>;
  supported_periods: string[];
}

export type { StockPresetMeta as StockPresetItem, StocksCatalogResponse as StocksResponse } from "@/types/dashboard";

export class ApiError extends Error {
  public readonly status?: number;

  constructor(message: string, status?: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";
const DEFAULT_TIMEOUT_MS = 10000;
const WORKFLOW_TIMEOUT_MS = 30000;

export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (!configured) {
    return DEFAULT_API_BASE_URL;
  }
  return configured.replace(/\/+$/, "");
}

async function extractErrorDetail(response: Response): Promise<string> {
  let detail = `Backend returned HTTP ${response.status}.`;
  try {
    const errBody = (await response.json()) as { detail?: string | Array<{ msg?: string }> };
    if (typeof errBody?.detail === "string") {
      detail = errBody.detail;
    } else if (Array.isArray(errBody?.detail) && errBody.detail.length > 0) {
      detail = errBody.detail.map((d) => d.msg || "Validation error").join("; ");
    }
  } catch {
    // Keep status fallback when response is not JSON
  }
  return detail;
}

async function requestJson<T>(
  path: string,
  options?: {
    method?: "GET" | "POST";
    body?: unknown;
    formData?: FormData;
    timeoutMs?: number;
  }
): Promise<T> {
  const baseUrl = getApiBaseUrl();
  const url = `${baseUrl}${path}`;
  const timeoutMs = options?.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  const headers: Record<string, string> = { Accept: "application/json" };
  let fetchBody: BodyInit | undefined;

  if (options?.formData) {
    fetchBody = options.formData;
  } else if (options?.body !== undefined) {
    headers["Content-Type"] = "application/json";
    fetchBody = JSON.stringify(options.body);
  }

  try {
    const response = await fetch(url, {
      method: options?.method ?? "GET",
      headers,
      body: fetchBody,
      signal: controller.signal,
      cache: "no-store",
    });

    if (!response.ok) {
      throw new ApiError(await extractErrorDetail(response), response.status);
    }

    return (await response.json()) as T;
  } catch (err) {
    if (err instanceof ApiError) {
      throw err;
    }
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError(
        `Request to ${url} timed out after ${Math.round(timeoutMs / 1000)}s.`
      );
    }
    throw new ApiError(
      `Unable to reach FastAPI backend at ${baseUrl}. Ensure uvicorn is running.`
    );
  } finally {
    clearTimeout(timer);
  }
}

async function downloadFileFromApi(
  path: string,
  fallbackFilename: string,
  options?: { method?: "GET" | "POST"; body?: unknown }
): Promise<{ blob: Blob; filename: string }> {
  const baseUrl = getApiBaseUrl();
  const url = `${baseUrl}${path}`;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), WORKFLOW_TIMEOUT_MS);

  const headers: Record<string, string> = {};
  let fetchBody: BodyInit | undefined;
  if (options?.body !== undefined) {
    headers["Content-Type"] = "application/json";
    fetchBody = JSON.stringify(options.body);
  }

  try {
    const response = await fetch(url, {
      method: options?.method ?? "GET",
      headers,
      body: fetchBody,
      signal: controller.signal,
      cache: "no-store",
    });
    if (!response.ok) {
      throw new ApiError(await extractErrorDetail(response), response.status);
    }
    const blob = await response.blob();
    const filename = inferDownloadFilename(
      response.headers.get("Content-Disposition"),
      fallbackFilename
    );
    return { blob, filename };
  } catch (err) {
    if (err instanceof ApiError) {
      throw err;
    }
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError(`Download from ${url} timed out.`);
    }
    throw new ApiError(`Unable to download from ${baseUrl}. Ensure uvicorn is running.`);
  } finally {
    clearTimeout(timer);
  }
}

export function triggerBrowserDownload(blob: Blob, filename: string): void {
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
}

export function checkBackendHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/health");
}

export function fetchSupportedStocks(): Promise<StocksCatalogResponse> {
  return requestJson<StocksCatalogResponse>("/api/stocks");
}

export function runSingleStockAnalysis(
  payload: SingleAnalysisRequest
): Promise<SingleAnalysisResponse> {
  return requestJson<SingleAnalysisResponse>("/api/analysis", {
    method: "POST",
    body: payload,
    timeoutMs: WORKFLOW_TIMEOUT_MS,
  });
}

export function runStockComparison(
  payload: ComparisonRequest
): Promise<ComparisonResponse> {
  return requestJson<ComparisonResponse>("/api/comparison", {
    method: "POST",
    body: payload,
    timeoutMs: WORKFLOW_TIMEOUT_MS,
  });
}

export function runPortfolioSimulation(
  payload: PortfolioRequest
): Promise<PortfolioResponse> {
  return requestJson<PortfolioResponse>("/api/portfolio", {
    method: "POST",
    body: payload,
    timeoutMs: WORKFLOW_TIMEOUT_MS,
  });
}

export function fetchStorageSummary(limit = 20): Promise<StorageSummaryResponse> {
  return requestJson<StorageSummaryResponse>(`/api/storage/summary?limit=${limit}`);
}

export function fetchStoredStockSeries(
  symbol: string,
  startDate?: string,
  endDate?: string
): Promise<StoredStockDataResponse> {
  const params = new URLSearchParams();
  if (startDate) params.set("start_date", startDate);
  if (endDate) params.set("end_date", endDate);
  const query = params.toString() ? `?${params.toString()}` : "";
  return requestJson<StoredStockDataResponse>(
    `/api/storage/stock/${encodeURIComponent(symbol)}${query}`
  );
}

export function saveStockToSqlite(payload: {
  symbol: string;
  data_source: string;
  on_duplicate: DuplicatePolicy;
  records?: OhlcvPayloadRow[];
  source_mode?: string;
}): Promise<SaveStockResponse> {
  return requestJson<SaveStockResponse>("/api/storage/save-stock", {
    method: "POST",
    body: payload,
    timeoutMs: WORKFLOW_TIMEOUT_MS,
  });
}

export function saveAnalysisToSqlite(payload: {
  symbol: string;
  data_source: string;
  records?: OhlcvPayloadRow[];
  source_mode?: string;
}): Promise<StorageSaveIdResponse> {
  return requestJson<StorageSaveIdResponse>("/api/storage/save-analysis", {
    method: "POST",
    body: payload,
    timeoutMs: WORKFLOW_TIMEOUT_MS,
  });
}

export function saveComparisonToSqlite(
  payload: ComparisonRequest
): Promise<StorageSaveIdResponse> {
  return requestJson<StorageSaveIdResponse>("/api/storage/save-comparison", {
    method: "POST",
    body: payload,
    timeoutMs: WORKFLOW_TIMEOUT_MS,
  });
}

export function savePortfolioToSqlite(
  payload: PortfolioRequest
): Promise<StorageSaveIdResponse> {
  return requestJson<StorageSaveIdResponse>("/api/storage/save-portfolio", {
    method: "POST",
    body: payload,
    timeoutMs: WORKFLOW_TIMEOUT_MS,
  });
}

export function previewCsvFile(file: File): Promise<CsvPreviewResponse> {
  const formData = new FormData();
  formData.append("file", file);
  return requestJson<CsvPreviewResponse>("/api/csv/preview", {
    method: "POST",
    formData,
    timeoutMs: WORKFLOW_TIMEOUT_MS,
  });
}

export function analyzeCsvFile(
  file: File,
  symbol?: string,
  saveToSqlite = false
): Promise<SingleAnalysisResponse> {
  const formData = new FormData();
  formData.append("file", file);
  if (symbol?.trim()) formData.append("symbol", symbol.trim().toUpperCase());
  formData.append("save_to_sqlite", String(saveToSqlite));
  return requestJson<SingleAnalysisResponse>("/api/csv/analyze", {
    method: "POST",
    formData,
    timeoutMs: WORKFLOW_TIMEOUT_MS,
  });
}

export async function downloadStoredStockCsv(symbol: string): Promise<string> {
  const { blob, filename } = await downloadFileFromApi(
    `/api/storage/export/${encodeURIComponent(symbol)}`,
    `${symbol.replace(".", "_")}_sqlite.csv`
  );
  triggerBrowserDownload(blob, filename);
  return filename;
}

export async function downloadAnalyticsCsvExport(payload: {
  export_kind: "single" | "comparison" | "portfolio";
  symbol?: string;
  symbols?: string[];
  allocations?: Record<string, number>;
  initial_investment?: number;
  source_mode: string;
  period?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  csv_filename?: string | null;
  records?: OhlcvPayloadRow[] | null;
}): Promise<string> {
  const { blob, filename } = await downloadFileFromApi(
    "/api/csv/export",
    `${payload.export_kind}_export.csv`,
    { method: "POST", body: payload }
  );
  triggerBrowserDownload(blob, filename);
  return filename;
}

export function generateReportPreview(payload: ReportRequest): Promise<ReportResponse> {
  return requestJson<ReportResponse>("/api/reports/generate", {
    method: "POST",
    body: payload,
    timeoutMs: WORKFLOW_TIMEOUT_MS,
  });
}

export async function downloadGeneratedReport(payload: ReportRequest): Promise<string> {
  const ext = payload.report_format === "markdown" ? "md" : "txt";
  const { blob, filename } = await downloadFileFromApi(
    "/api/reports/download",
    `${payload.report_kind}_report.${ext}`,
    { method: "POST", body: payload }
  );
  triggerBrowserDownload(blob, filename);
  return filename;
}
