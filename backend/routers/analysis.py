"""Single-stock analysis router delegating to Phase 1-2 Python modules."""

from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Request

from backend.config import settings
from backend.schemas import SingleAnalysisRequest, SingleAnalysisResponse
from backend.services.engine import execute_single_analysis

router = APIRouter(tags=["Analysis"])


@router.post("/analysis", response_model=SingleAnalysisResponse)
def run_single_stock_analysis(
    payload: SingleAnalysisRequest,
    request: Request,
) -> SingleAnalysisResponse:
    """Fetch/load historical daily stock data and compute Phase 2 analytics & trend."""
    db_path: Path = getattr(request.app.state, "db_path", settings.db_path)
    data_dir: Path = getattr(request.app.state, "data_dir", settings.data_dir)

    result = execute_single_analysis(
        symbol=payload.symbol,
        source_mode=payload.source_mode,
        period=payload.period,
        start_date=payload.start_date,
        end_date=payload.end_date,
        csv_filename=payload.csv_filename,
        save_to_sqlite=payload.save_to_sqlite,
        db_path=db_path,
        data_dir=data_dir,
    )
    return SingleAnalysisResponse(**result)
