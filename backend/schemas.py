"""Pydantic request and response schemas for Smart Stock Trend Analyzer FastAPI."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

DataSourceMode = Literal[
    "Live Yahoo Finance",
    "Saved CSV File",
    "SQLite Database",
    "Deterministic Sample Data",
]
PeriodOption = Literal["1y", "5y", "10y", "20y"]
DuplicatePolicy = Literal["skip", "replace", "error"]
ReportFormat = Literal["markdown", "text"]
ReportKind = Literal["single", "comparison", "portfolio"]


class HealthResponse(BaseModel):
    """Response model for GET /api/health."""

    status: str = Field(..., description="Service health status ('ok').")
    service: str = Field(..., description="API service display name.")
    version: str = Field(..., description="API version.")
    timestamp_utc: str = Field(..., description="Current UTC timestamp in ISO-8601 format.")
    modules_ready: Dict[str, bool] = Field(
        ..., description="Availability of integrated Phase 1-6 Python modules."
    )
    supported_periods: List[str] = Field(
        ..., description="Supported historical lookback periods."
    )


class StockPresetItem(BaseModel):
    """Metadata for a supported preset stock ticker (no fabricated prices)."""

    symbol: str
    name: str
    exchange: str
    sector: str
    currency: str
    has_local_csv: bool = Field(
        ..., description="True if a cached CSV for this symbol exists in data/stock_data/."
    )


class SavedCsvFileItem(BaseModel):
    """Metadata for a local CSV file inside data/stock_data/."""

    filename: str
    inferred_symbol: str
    size_bytes: int


class StocksResponse(BaseModel):
    """Response model for GET /api/stocks."""

    count: int
    stocks: List[StockPresetItem]
    supported_periods: List[str]
    data_source_options: List[str] = Field(default_factory=list)
    saved_csv_files: List[SavedCsvFileItem] = Field(default_factory=list)
    sqlite_symbols: List[str] = Field(default_factory=list)
    disclaimer: str


class OhlcvRecord(BaseModel):
    """Single daily OHLCV record used when passing validated historical rows to backend ops."""

    date: str
    open: float
    high: float
    low: float
    close: float
    volume: Optional[float] = 0.0
    adj_close: Optional[float] = None


class SingleAnalysisRequest(BaseModel):
    """Request payload for single-stock historical analysis."""

    symbol: str = Field(..., min_length=1, max_length=32)
    source_mode: DataSourceMode = "Live Yahoo Finance"
    period: Optional[PeriodOption] = "1y"
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    csv_filename: Optional[str] = None
    save_to_sqlite: bool = False


class TimeSeriesPoint(BaseModel):
    """Single day of processed OHLCV + computed Phase 2 indicators."""

    date: str
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    close: float
    volume: Optional[float] = None
    daily_return: Optional[float] = None
    cumulative_return: Optional[float] = None
    sma_20: Optional[float] = None
    sma_50: Optional[float] = None
    rolling_volatility: Optional[float] = None


class SingleAnalysisResponse(BaseModel):
    """Structured output for single-stock Phase 1-3 analysis."""

    symbol: str
    data_source: str
    fetch_metadata: Dict[str, Any]
    preprocessing_report: Dict[str, Any]
    summary: Dict[str, Any]
    trend: Dict[str, Any]
    series: List[TimeSeriesPoint]
    disclaimer: str


class ComparisonRequest(BaseModel):
    """Request payload for Phase 4 multi-stock comparison."""

    symbols: List[str] = Field(..., min_length=2)
    source_mode: DataSourceMode = "Live Yahoo Finance"
    period: Optional[PeriodOption] = "1y"
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    csv_filenames: Optional[Dict[str, str]] = None


class ComparisonResponse(BaseModel):
    """Structured output for Phase 4 multi-stock comparison."""

    symbols: List[str]
    source_map: Dict[str, str]
    common_start_date: str
    common_end_date: str
    common_trading_days: int
    volatility_method: str
    notes: List[str]
    summary_table: List[Dict[str, Any]]
    normalized_series: List[Dict[str, Any]]
    closing_prices_series: List[Dict[str, Any]]
    disclaimer: str


class PortfolioRequest(BaseModel):
    """Request payload for Phase 5 hypothetical portfolio simulation."""

    allocations: Dict[str, float] = Field(..., min_length=2)
    initial_investment: float = Field(..., gt=0)
    source_mode: DataSourceMode = "Live Yahoo Finance"
    period: Optional[PeriodOption] = "1y"
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    csv_filenames: Optional[Dict[str, str]] = None


class PortfolioResponse(BaseModel):
    """Structured output for Phase 5 hypothetical portfolio simulation."""

    symbols: List[str]
    allocations_pct: Dict[str, float]
    initial_investment: float
    start_date: str
    end_date: str
    trading_days: int
    final_value: float
    profit_or_loss: float
    total_return: float
    benchmark_final_value: float
    benchmark_profit_or_loss: float
    benchmark_total_return: float
    excess_return_vs_benchmark: float
    allocation_breakdown: List[Dict[str, Any]]
    portfolio_series: List[Dict[str, Any]]
    assumptions: List[str]
    notes: List[str]
    source_map: Dict[str, str]
    disclaimer: str


class SaveStockRequest(BaseModel):
    """Save historical OHLCV stock data into SQLite (either from rows or data source)."""

    symbol: str = Field(..., min_length=1, max_length=32)
    data_source: str = "manual"
    on_duplicate: DuplicatePolicy = "skip"
    records: Optional[List[OhlcvRecord]] = None
    source_mode: DataSourceMode = "Deterministic Sample Data"
    period: Optional[PeriodOption] = "1y"
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    csv_filename: Optional[str] = None


class SaveStockResponse(BaseModel):
    """Result counts returned after saving stock rows into SQLite."""

    symbol: str
    inserted: int
    skipped: int
    updated: int
    data_source: str


class SaveAnalysisRequest(BaseModel):
    """Persist a single-stock analysis summary into SQLite using existing Phase 2 modules."""

    symbol: str = Field(..., min_length=1, max_length=32)
    data_source: str = "Unknown"
    records: Optional[List[OhlcvRecord]] = None
    source_mode: DataSourceMode = "Deterministic Sample Data"
    period: Optional[PeriodOption] = "1y"
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    csv_filename: Optional[str] = None


class SaveComparisonRequest(BaseModel):
    """Persist a Phase 4 comparison summary into SQLite."""

    symbols: List[str] = Field(..., min_length=2)
    source_mode: DataSourceMode = "Deterministic Sample Data"
    period: Optional[PeriodOption] = "1y"
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    csv_filenames: Optional[Dict[str, str]] = None
    frames: Optional[Dict[str, List[OhlcvRecord]]] = None
    data_sources: Optional[Dict[str, str]] = None


class SavePortfolioRequest(BaseModel):
    """Persist a Phase 5 hypothetical portfolio simulation summary into SQLite."""

    allocations: Dict[str, float] = Field(..., min_length=2)
    initial_investment: float = Field(..., gt=0)
    source_mode: DataSourceMode = "Deterministic Sample Data"
    period: Optional[PeriodOption] = "1y"
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    csv_filenames: Optional[Dict[str, str]] = None
    frames: Optional[Dict[str, List[OhlcvRecord]]] = None
    data_sources: Optional[Dict[str, str]] = None


class StorageSaveIdResponse(BaseModel):
    """Response confirming row ID saved to SQLite."""

    id: int
    record_type: str
    message: str


class StorageSummaryResponse(BaseModel):
    """Overview of SQLite tables and persisted records."""

    db_filename: str
    tables: List[str]
    saved_stocks: List[Dict[str, Any]]
    recent_analyses: List[Dict[str, Any]]
    recent_comparisons: List[Dict[str, Any]]
    recent_portfolios: List[Dict[str, Any]]


class StoredStockDataResponse(BaseModel):
    """Historical records retrieved from SQLite stock_prices table."""

    symbol: str
    record_count: int
    start_date: str
    end_date: str
    series: List[TimeSeriesPoint]


class CsvPreviewResponse(BaseModel):
    """Validation and sample preview for an uploaded CSV before analytics."""

    filename: str
    inferred_symbol: str
    total_rows: int
    columns_detected: List[str]
    date_column_detected: Optional[str] = None
    missing_required_columns: List[str]
    null_counts: Dict[str, int]
    duplicate_date_count: int
    is_valid_for_analysis: bool
    validation_message: str
    valid_rows_after_cleaning: int
    preview_rows: List[Dict[str, Any]]


class CsvExportRequest(BaseModel):
    """Request payload for downloadable CSV generation."""

    export_kind: Literal["single", "comparison", "portfolio"]
    symbol: Optional[str] = None
    symbols: Optional[List[str]] = None
    allocations: Optional[Dict[str, float]] = None
    initial_investment: Optional[float] = None
    source_mode: DataSourceMode = "Deterministic Sample Data"
    period: Optional[PeriodOption] = "1y"
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    csv_filename: Optional[str] = None
    csv_filenames: Optional[Dict[str, str]] = None
    records: Optional[List[OhlcvRecord]] = None
    frames: Optional[Dict[str, List[OhlcvRecord]]] = None


class ReportRequest(BaseModel):
    """Request payload for Markdown or plain-text report generation."""

    report_kind: ReportKind
    report_format: ReportFormat = "markdown"
    symbol: Optional[str] = None
    symbols: Optional[List[str]] = None
    allocations: Optional[Dict[str, float]] = None
    initial_investment: Optional[float] = None
    source_mode: DataSourceMode = "Deterministic Sample Data"
    period: Optional[PeriodOption] = "1y"
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    csv_filename: Optional[str] = None
    csv_filenames: Optional[Dict[str, str]] = None
    data_source_label: Optional[str] = None
    data_sources: Optional[Dict[str, str]] = None
    records: Optional[List[OhlcvRecord]] = None
    frames: Optional[Dict[str, List[OhlcvRecord]]] = None


class ReportResponse(BaseModel):
    """Generated analytical report text and suggested download filename."""

    report_kind: ReportKind
    report_format: ReportFormat
    filename: str
    content_type: str
    content: str
