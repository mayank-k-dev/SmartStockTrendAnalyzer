"""FastAPI application entry point for Smart Stock Trend Analyzer 2.0.

Exposes REST API endpoints backed directly by the existing Phase 1-6 Python modules
in ``src/``. The original Streamlit application in ``app.py`` and CLI in ``cli.py``
remain completely intact as separate entry points.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.config import settings
from backend.routers import (
    analysis,
    comparison,
    csv_routes,
    health,
    portfolio,
    reports,
    stocks,
    storage,
)
from src.portfolio_simulator import PortfolioSimulationError
from src.report_generator import ReportGenerationError
from src.stock_comparator import StockComparisonError
from src.stock_data_fetcher import (
    EmptyStockDataError,
    NetworkFetchError,
    StockDataFetcherError,
)
from src.storage import DuplicateRecordError, RecordNotFoundError, StorageError


def _register_exception_handlers(application: FastAPI) -> None:
    """Map Python domain exceptions cleanly to structured JSON HTTP responses."""

    @application.exception_handler(NetworkFetchError)
    async def handle_network_error(_request: Request, exc: NetworkFetchError) -> JSONResponse:
        return JSONResponse(status_code=502, content={"detail": str(exc)})

    @application.exception_handler(EmptyStockDataError)
    async def handle_empty_data(_request: Request, exc: EmptyStockDataError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(DuplicateRecordError)
    async def handle_duplicate(_request: Request, exc: DuplicateRecordError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @application.exception_handler(RecordNotFoundError)
    async def handle_not_found(_request: Request, exc: RecordNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(FileNotFoundError)
    async def handle_file_not_found(_request: Request, exc: FileNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(PortfolioSimulationError)
    @application.exception_handler(StockComparisonError)
    @application.exception_handler(StockDataFetcherError)
    @application.exception_handler(ValueError)
    async def handle_domain_validation(_request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @application.exception_handler(StorageError)
    @application.exception_handler(ReportGenerationError)
    async def handle_storage_or_report_error(_request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=500, content={"detail": str(exc)})


def create_app(
    db_path: Optional[Path] = None,
    data_dir: Optional[Path] = None,
) -> FastAPI:
    """Construct and configure the FastAPI application instance."""
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "REST API exposing the existing Smart Stock Trend Analyzer Python "
            "modules (Phases 1-6) for the Next.js frontend."
        ),
    )

    application.state.db_path = Path(db_path) if db_path else settings.db_path
    application.state.data_dir = Path(data_dir) if data_dir else settings.data_dir

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )

    _register_exception_handlers(application)

    application.include_router(health.router, prefix=settings.api_prefix)
    application.include_router(stocks.router, prefix=settings.api_prefix)
    application.include_router(analysis.router, prefix=settings.api_prefix)
    application.include_router(comparison.router, prefix=settings.api_prefix)
    application.include_router(portfolio.router, prefix=settings.api_prefix)
    application.include_router(storage.router, prefix=settings.api_prefix)
    application.include_router(csv_routes.router, prefix=settings.api_prefix)
    application.include_router(reports.router, prefix=settings.api_prefix)

    return application


app = create_app()
