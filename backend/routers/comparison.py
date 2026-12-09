"""Multi-stock comparison router delegating to Phase 4 StockComparator."""

from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Request

from backend.config import settings
from backend.schemas import ComparisonRequest, ComparisonResponse
from backend.services.engine import execute_comparison

router = APIRouter(tags=["Comparison"])


@router.post("/comparison", response_model=ComparisonResponse)
def run_stock_comparison(
    payload: ComparisonRequest,
    request: Request,
) -> ComparisonResponse:
    """Compare two or more stocks over their overlapping trading window."""
    db_path: Path = getattr(request.app.state, "db_path", settings.db_path)
    data_dir: Path = getattr(request.app.state, "data_dir", settings.data_dir)

    _, _, serialized = execute_comparison(
        symbols=payload.symbols,
        source_mode=payload.source_mode,
        period=payload.period,
        start_date=payload.start_date,
        end_date=payload.end_date,
        csv_filenames=payload.csv_filenames,
        db_path=db_path,
        data_dir=data_dir,
    )
    return ComparisonResponse(**serialized)
