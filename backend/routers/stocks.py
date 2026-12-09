"""Stocks metadata and local data discovery router (no fabricated prices)."""

from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Request

from backend.config import settings
from backend.schemas import SavedCsvFileItem, StockPresetItem, StocksResponse
from backend.services.engine import (
    DATA_SOURCE_OPTIONS,
    get_supported_periods,
    list_local_csv_metadata,
    list_preset_stocks,
)
from src.storage import StockStorage, StorageError

router = APIRouter(tags=["Stocks"])


@router.get("/stocks", response_model=StocksResponse)
def get_supported_stocks(request: Request) -> StocksResponse:
    """Return supported preset symbols, lookback periods, local CSVs, and SQLite symbols."""
    data_dir: Path = getattr(request.app.state, "data_dir", settings.data_dir)
    db_path: Path = getattr(request.app.state, "db_path", settings.db_path)

    items = [StockPresetItem(**row) for row in list_preset_stocks()]
    csv_files = [SavedCsvFileItem(**row) for row in list_local_csv_metadata(data_dir)]

    sqlite_symbols: list[str] = []
    if Path(db_path).exists():
        try:
            storage = StockStorage(db_path)
            sqlite_symbols = [row["symbol"] for row in storage.list_saved_stocks()]
        except StorageError:
            sqlite_symbols = []

    return StocksResponse(
        count=len(items),
        stocks=items,
        supported_periods=get_supported_periods(),
        data_source_options=list(DATA_SOURCE_OPTIONS),
        saved_csv_files=csv_files,
        sqlite_symbols=sqlite_symbols,
        disclaimer=(
            "Metadata and supported symbols only. Live market prices are never "
            "fabricated and are retrieved strictly on explicit analysis requests."
        ),
    )
