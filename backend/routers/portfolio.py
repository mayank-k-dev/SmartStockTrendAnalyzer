"""Hypothetical portfolio simulation router delegating to Phase 5 PortfolioSimulator."""

from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Request

from backend.config import settings
from backend.schemas import PortfolioRequest, PortfolioResponse
from backend.services.engine import execute_portfolio_simulation

router = APIRouter(tags=["Portfolio"])


@router.post("/portfolio", response_model=PortfolioResponse)
def run_portfolio_simulation(
    payload: PortfolioRequest,
    request: Request,
) -> PortfolioResponse:
    """Run a historical hypothetical buy-and-hold portfolio simulation."""
    db_path: Path = getattr(request.app.state, "db_path", settings.db_path)
    data_dir: Path = getattr(request.app.state, "data_dir", settings.data_dir)

    _, _, serialized = execute_portfolio_simulation(
        allocations=payload.allocations,
        initial_investment=payload.initial_investment,
        source_mode=payload.source_mode,
        period=payload.period,
        start_date=payload.start_date,
        end_date=payload.end_date,
        csv_filenames=payload.csv_filenames,
        db_path=db_path,
        data_dir=data_dir,
    )
    return PortfolioResponse(**serialized)
