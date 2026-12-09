"""SQLite storage and export router delegating to Phase 6 StockStorage."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Query, Request, Response

from backend.config import settings
from backend.schemas import (
    SaveAnalysisRequest,
    SaveComparisonRequest,
    SavePortfolioRequest,
    SaveStockRequest,
    SaveStockResponse,
    StorageSaveIdResponse,
    StorageSummaryResponse,
    StoredStockDataResponse,
)
from backend.services.engine import (
    _serialize_analysis_series,
    dataframe_to_csv_bytes,
    serialize_scalar,
)
from backend.services.workflows import (
    _safe_filename_slug,
    save_analysis_to_sqlite,
    save_comparison_to_sqlite,
    save_portfolio_to_sqlite,
    save_stock_to_sqlite,
)
from src.stock_analytics import StockAnalytics
from src.stock_data_fetcher import StockDataFetcher
from src.storage import StockStorage

router = APIRouter(prefix="/storage", tags=["Storage"])


@router.get("/summary", response_model=StorageSummaryResponse)
def get_storage_summary(
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
) -> StorageSummaryResponse:
    """List SQLite tables, saved stocks, analyses, comparisons, and portfolio runs."""
    db_path = Path(getattr(request.app.state, "db_path", settings.db_path))
    storage = StockStorage(db_path)

    return StorageSummaryResponse(
        db_filename=db_path.name,
        tables=storage.list_tables(),
        saved_stocks=serialize_scalar(storage.list_saved_stocks()),
        recent_analyses=serialize_scalar(storage.get_analysis_results(limit=limit)),
        recent_comparisons=serialize_scalar(storage.get_comparison_results(limit=limit)),
        recent_portfolios=serialize_scalar(storage.get_portfolio_simulations(limit=limit)),
    )


@router.get("/stock/{symbol}", response_model=StoredStockDataResponse)
def get_stored_stock_series(
    symbol: str,
    request: Request,
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
) -> StoredStockDataResponse:
    """Retrieve stored historical OHLCV + computed indicators for a saved stock."""
    db_path = Path(getattr(request.app.state, "db_path", settings.db_path))
    clean_symbol = StockDataFetcher._validate_symbol(symbol)
    storage = StockStorage(db_path)

    df = storage.load_stock_data(
        symbol=clean_symbol, start_date=start_date, end_date=end_date
    )
    analyzed = StockAnalytics(df).compute_indicators()
    return StoredStockDataResponse(
        symbol=clean_symbol,
        record_count=len(analyzed),
        start_date=analyzed.index.min().date().isoformat(),
        end_date=analyzed.index.max().date().isoformat(),
        series=_serialize_analysis_series(analyzed),
    )


@router.post("/save-stock", response_model=SaveStockResponse)
def post_save_stock(
    payload: SaveStockRequest,
    request: Request,
) -> SaveStockResponse:
    """Save historical stock rows into SQLite without silent duplicates."""
    db_path = Path(getattr(request.app.state, "db_path", settings.db_path))
    data_dir = Path(getattr(request.app.state, "data_dir", settings.data_dir))
    result = save_stock_to_sqlite(payload, db_path=db_path, data_dir=data_dir)
    return SaveStockResponse(**result)


@router.post("/save-analysis", response_model=StorageSaveIdResponse)
def post_save_analysis(
    payload: SaveAnalysisRequest,
    request: Request,
) -> StorageSaveIdResponse:
    """Run Phase 2 analytics on validated rows and persist the summary to SQLite."""
    db_path = Path(getattr(request.app.state, "db_path", settings.db_path))
    data_dir = Path(getattr(request.app.state, "data_dir", settings.data_dir))
    row_id = save_analysis_to_sqlite(payload, db_path=db_path, data_dir=data_dir)
    return StorageSaveIdResponse(
        id=row_id,
        record_type="analysis_result",
        message=f"Saved analysis summary for {payload.symbol.strip().upper()} (ID #{row_id}).",
    )


@router.post("/save-comparison", response_model=StorageSaveIdResponse)
def post_save_comparison(
    payload: SaveComparisonRequest,
    request: Request,
) -> StorageSaveIdResponse:
    """Compute Phase 4 comparison and persist the summary to SQLite."""
    db_path = Path(getattr(request.app.state, "db_path", settings.db_path))
    data_dir = Path(getattr(request.app.state, "data_dir", settings.data_dir))
    row_id = save_comparison_to_sqlite(payload, db_path=db_path, data_dir=data_dir)
    return StorageSaveIdResponse(
        id=row_id,
        record_type="comparison_result",
        message=f"Saved multi-stock comparison (ID #{row_id}).",
    )


@router.post("/save-portfolio", response_model=StorageSaveIdResponse)
def post_save_portfolio(
    payload: SavePortfolioRequest,
    request: Request,
) -> StorageSaveIdResponse:
    """Compute Phase 5 portfolio simulation and persist summary to SQLite."""
    db_path = Path(getattr(request.app.state, "db_path", settings.db_path))
    data_dir = Path(getattr(request.app.state, "data_dir", settings.data_dir))
    row_id = save_portfolio_to_sqlite(payload, db_path=db_path, data_dir=data_dir)
    return StorageSaveIdResponse(
        id=row_id,
        record_type="portfolio_simulation",
        message=f"Saved hypothetical portfolio simulation (ID #{row_id}).",
    )


@router.get("/export/{symbol}")
def export_stored_stock_csv(symbol: str, request: Request) -> Response:
    """Download historical stock records stored in SQLite as a CSV attachment."""
    db_path = Path(getattr(request.app.state, "db_path", settings.db_path))
    clean_symbol = StockDataFetcher._validate_symbol(symbol)
    storage = StockStorage(db_path)
    df = storage.load_stock_data(clean_symbol)
    csv_bytes = dataframe_to_csv_bytes(df, include_index=True)
    filename = f"{_safe_filename_slug(clean_symbol)}_sqlite_export.csv"
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
