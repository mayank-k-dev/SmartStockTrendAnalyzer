/** Shared TypeScript interfaces matching FastAPI Pydantic response schemas. */

export type DataSourceMode =
  | "Live Yahoo Finance"
  | "Saved CSV File"
  | "SQLite Database"
  | "Deterministic Sample Data";

export type PeriodOption = "1y" | "5y" | "10y" | "20y";
export type DuplicatePolicy = "skip" | "replace" | "error";
export type ReportFormat = "markdown" | "text";
export type ReportKind = "single" | "comparison" | "portfolio";

export type DashboardSectionId =
  | "overview"
  | "analysis"
  | "comparison"
  | "portfolio"
  | "saved-data"
  | "reports"
  | "settings";

export interface SavedCsvFileItem {
  filename: string;
  inferred_symbol: string;
  size_bytes: number;
}

export interface StockPresetMeta {
  symbol: string;
  name: string;
  exchange: string;
  sector: string;
  currency: string;
  has_local_csv: boolean;
}

export interface StocksCatalogResponse {
  count: number;
  stocks: StockPresetMeta[];
  supported_periods: PeriodOption[];
  data_source_options: DataSourceMode[];
  saved_csv_files: SavedCsvFileItem[];
  sqlite_symbols: string[];
  disclaimer: string;
}

export interface TimeSeriesPoint {
  date: string;
  open: number | null;
  high: number | null;
  low: number | null;
  close: number;
  volume: number | null;
  daily_return: number | null;
  cumulative_return: number | null;
  sma_20: number | null;
  sma_50: number | null;
  rolling_volatility: number | null;
}

export interface SingleAnalyticsSummary {
  start_date: string;
  end_date: string;
  total_trading_days: number;
  latest_close: number;
  latest_daily_return: number | null;
  cumulative_return: number | null;
  sma_20: number | null;
  sma_50: number | null;
  short_sma_column: string;
  long_sma_column: string;
  rolling_volatility: number | null;
  annualized_volatility: number | null;
  volatility_window: number;
  volatility_method: string;
  availability: {
    has_daily_return: boolean;
    has_cumulative_return: boolean;
    has_sma_20: boolean;
    has_sma_50: boolean;
    has_volatility: boolean;
    notes: string[];
  };
}

export interface TrendClassificationInfo {
  label: string;
  reason: string;
  as_of_date: string;
  latest_close: number;
  sma_20: number | null;
  sma_50: number | null;
  sma_spread_pct: number | null;
  sideways_threshold: number;
  rule_description?: string;
}

export interface SingleAnalysisResponse {
  symbol: string;
  data_source: string;
  fetch_metadata: Record<string, unknown>;
  preprocessing_report: Record<string, unknown>;
  summary: SingleAnalyticsSummary;
  trend: TrendClassificationInfo;
  series: TimeSeriesPoint[];
  disclaimer: string;
}

export interface SingleAnalysisRequest {
  symbol: string;
  source_mode: DataSourceMode;
  period?: PeriodOption | null;
  start_date?: string | null;
  end_date?: string | null;
  csv_filename?: string | null;
  save_to_sqlite?: boolean;
}

export interface ComparisonSummaryRow {
  Symbol: string;
  Start_Date: string;
  End_Date: string;
  Trading_Days: number;
  Start_Close: number;
  Latest_Close: number;
  Normalized_End: number;
  Total_Return: number | null;
  Avg_Daily_Return: number | null;
  Rolling_Volatility_20d: number | null;
  Annualized_Volatility: number | null;
  Trend: string;
  Trend_Reason: string;
  Original_Start_Date: string;
  Original_End_Date: string;
  Original_Trading_Days: number;
  History_Trimmed: boolean;
}

export interface ComparisonResponse {
  symbols: string[];
  source_map: Record<string, string>;
  common_start_date: string;
  common_end_date: string;
  common_trading_days: number;
  volatility_method: string;
  notes: string[];
  summary_table: ComparisonSummaryRow[];
  normalized_series: Array<Record<string, number | string | null>>;
  closing_prices_series: Array<Record<string, number | string | null>>;
  disclaimer: string;
}

export interface ComparisonRequest {
  symbols: string[];
  source_mode: DataSourceMode;
  period?: PeriodOption | null;
  start_date?: string | null;
  end_date?: string | null;
  csv_filenames?: Record<string, string> | null;
}

export interface PortfolioBreakdownRow {
  Symbol: string;
  Allocation_Pct: number;
  Initial_Amount: number;
  Shares_Purchased: number;
  Start_Close: number;
  End_Close: number;
  Final_Value: number;
  Stock_Profit_Loss: number;
  Stock_Return_Pct: number;
  Final_Weight_Pct: number;
}

export interface PortfolioHistoryPoint {
  date: string;
  Portfolio_Value: number;
  Benchmark_Value: number;
  Portfolio_Return: number;
  Benchmark_Return: number;
  Portfolio_Daily_Return: number | null;
}

export interface PortfolioResponse {
  symbols: string[];
  allocations_pct: Record<string, number>;
  initial_investment: number;
  start_date: string;
  end_date: string;
  trading_days: number;
  final_value: number;
  profit_or_loss: number;
  total_return: number;
  benchmark_final_value: number;
  benchmark_profit_or_loss: number;
  benchmark_total_return: number;
  excess_return_vs_benchmark: number;
  allocation_breakdown: PortfolioBreakdownRow[];
  portfolio_series: PortfolioHistoryPoint[];
  assumptions: string[];
  notes: string[];
  source_map: Record<string, string>;
  disclaimer: string;
}

export interface PortfolioRequest {
  allocations: Record<string, number>;
  initial_investment: number;
  source_mode: DataSourceMode;
  period?: PeriodOption | null;
  start_date?: string | null;
  end_date?: string | null;
  csv_filenames?: Record<string, string> | null;
}

export interface SaveStockResponse {
  symbol: string;
  inserted: number;
  skipped: number;
  updated: number;
  data_source: string;
}

export interface StorageSaveIdResponse {
  id: number;
  record_type: string;
  message: string;
}

export interface SavedStockSummary {
  symbol: string;
  record_count: number;
  start_date: string;
  end_date: string;
  data_source: string;
  last_saved_at: string;
}

export interface StorageSummaryResponse {
  db_filename: string;
  tables: string[];
  saved_stocks: SavedStockSummary[];
  recent_analyses: Array<Record<string, unknown>>;
  recent_comparisons: Array<Record<string, unknown>>;
  recent_portfolios: Array<Record<string, unknown>>;
}

export interface StoredStockDataResponse {
  symbol: string;
  record_count: number;
  start_date: string;
  end_date: string;
  series: TimeSeriesPoint[];
}

export interface CsvPreviewResponse {
  filename: string;
  inferred_symbol: string;
  total_rows: number;
  columns_detected: string[];
  date_column_detected: string | null;
  missing_required_columns: string[];
  null_counts: Record<string, number>;
  duplicate_date_count: number;
  is_valid_for_analysis: boolean;
  validation_message: string;
  valid_rows_after_cleaning: number;
  preview_rows: Array<Record<string, unknown>>;
}

export interface ReportRequest {
  report_kind: ReportKind;
  report_format: ReportFormat;
  symbol?: string | null;
  symbols?: string[] | null;
  allocations?: Record<string, number> | null;
  initial_investment?: number | null;
  source_mode: DataSourceMode;
  period?: PeriodOption | null;
  start_date?: string | null;
  end_date?: string | null;
  csv_filename?: string | null;
  csv_filenames?: Record<string, string> | null;
  data_source_label?: string | null;
  data_sources?: Record<string, string> | null;
  records?: OhlcvPayloadRow[] | null;
}

export interface OhlcvPayloadRow {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume?: number | null;
}

export interface ReportResponse {
  report_kind: ReportKind;
  report_format: ReportFormat;
  filename: string;
  content_type: string;
  content: string;
}
