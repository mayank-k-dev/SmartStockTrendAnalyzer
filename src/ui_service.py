"""Reusable UI orchestration helpers for the Streamlit application (Phase 7).

This module bridges the Streamlit UI in ``app.py`` with the core Phases 1-6
modules without duplicating analytics, comparison, portfolio, storage, or
report-generation logic inside widget code.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import pandas as pd

from src.data_preprocessor import StockDataPreprocessor
from src.portfolio_simulator import (
    PortfolioSimulationError,
    PortfolioSimulator,
)
from src.report_generator import ReportGenerator
from src.stock_analytics import StockAnalytics
from src.stock_comparator import (
    StockComparator,
    StockComparisonError,
)
from src.stock_data_fetcher import (
    DEFAULT_DATA_DIR,
    StockDataFetcher,
    StockDataFetcherError,
)
from src.storage import DEFAULT_DB_PATH, StockStorage, StorageError
from src.trend_classifier import TrendClassifier
from src.visualizer import StockVisualizer

PRESET_STOCK_OPTIONS: Dict[str, str] = {
    "Reliance Industries (RELIANCE.NS)": "RELIANCE.NS",
    "Tata Consultancy Services (TCS.NS)": "TCS.NS",
    "Infosys (INFY.NS)": "INFY.NS",
    "Custom Ticker": "CUSTOM",
}

SUPPORTED_PERIODS: Tuple[str, ...] = ("1y", "5y", "10y", "20y")

DATA_SOURCE_OPTIONS: Tuple[str, ...] = (
    "Live Yahoo Finance",
    "Saved CSV File",
    "SQLite Database",
    "Deterministic Sample Data",
)


def parse_symbol_list(raw_text: str) -> List[str]:
    """Parse comma- or whitespace-separated stock symbols into clean uppercase tickers."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise ValueError("Please enter at least two stock symbols separated by commas.")

    tokens = [
        tok.strip().upper()
        for chunk in raw_text.split(",")
        for tok in chunk.split()
        if tok.strip()
    ]
    return StockComparator.validate_symbols(tokens)


def list_saved_csv_files(data_dir: Union[str, Path] = DEFAULT_DATA_DIR) -> List[Path]:
    """Return sorted CSV files found in the local stock_data directory."""
    folder = Path(data_dir)
    if not folder.exists():
        return []
    return sorted(folder.glob("*.csv"))


def infer_symbol_from_csv(csv_path: Union[str, Path]) -> str:
    """Infer ticker symbol from filenames like 'RELIANCE_NS_10y.csv'."""
    parts = Path(csv_path).stem.split("_")
    if len(parts) >= 2 and parts[1].upper() in {"NS", "BO"}:
        return f"{parts[0]}.{parts[1]}".upper()
    return parts[0].upper()


def build_sample_single_stock(num_days: int = 60) -> pd.DataFrame:
    """Create deterministic synthetic daily OHLCV sample data for offline demos."""
    dates = pd.bdate_range(start="2026-01-01", periods=num_days, name="Date")
    closes = [1250.0 + i * 2.5 + ((i % 4) - 1.5) * 3.0 for i in range(num_days)]
    return pd.DataFrame(
        {
            "Open": [c - 4.0 for c in closes],
            "High": [c + 8.0 for c in closes],
            "Low": [c - 9.0 for c in closes],
            "Close": closes,
            "Volume": [10_000_000 + (i % 7) * 500_000 for i in range(num_days)],
        },
        index=dates,
    )


def build_sample_multi_stock(
    symbols: Sequence[str],
    num_days: int = 65,
) -> Dict[str, pd.DataFrame]:
    """Create deterministic synthetic OHLCV datasets for 2+ symbols."""
    clean_symbols = StockComparator.validate_symbols(symbols)
    dates = pd.bdate_range(start="2026-01-01", periods=num_days, name="Date")
    frames: Dict[str, pd.DataFrame] = {}

    for idx, symbol in enumerate(clean_symbols):
        base_price = 1000.0 + idx * 800.0
        if idx % 3 == 0:
            closes = [base_price + i * 4.0 + ((i % 4) - 1.5) * 3.0 for i in range(num_days)]
        elif idx % 3 == 1:
            closes = [base_price + ((i % 6) - 2.5) * 6.0 + i * 0.25 for i in range(num_days)]
        else:
            closes = [base_price + 200.0 - i * 3.0 + ((i % 3) - 1.0) * 2.5 for i in range(num_days)]

        frames[symbol] = pd.DataFrame(
            {
                "Open": [c - 3.5 for c in closes],
                "High": [c + 7.5 for c in closes],
                "Low": [c - 8.0 for c in closes],
                "Close": closes,
                "Volume": [8_000_000 + (i % 5) * 400_000 for i in range(num_days)],
            },
            index=dates,
        )

    return frames


def load_single_stock_data(
    symbol: str,
    source_mode: str,
    period: Optional[str] = "1y",
    start_date: Optional[Union[str, date, datetime]] = None,
    end_date: Optional[Union[str, date, datetime]] = None,
    csv_path: Optional[Union[str, Path]] = None,
    db_path: Union[str, Path] = DEFAULT_DB_PATH,
    live_fetch_fn: Optional[Any] = None,
) -> Tuple[pd.DataFrame, str, Dict[str, Any]]:
    """Load daily stock data from live Yahoo Finance, CSV, SQLite, or sample data."""
    clean_symbol = StockDataFetcher._validate_symbol(symbol)

    if source_mode == "Live Yahoo Finance":
        effective_period = None if start_date is not None else period
        if live_fetch_fn is not None:
            raw_df, meta = live_fetch_fn(
                clean_symbol,
                effective_period,
                start_date,
                end_date,
            )
            return raw_df.copy(), "Live Yahoo Finance (yfinance)", meta

        fetcher = StockDataFetcher(
            symbol=clean_symbol,
            period=effective_period,
            start_date=start_date,
            end_date=end_date,
        )
        raw_df = fetcher.fetch_data()
        return raw_df.copy(), "Live Yahoo Finance (yfinance)", fetcher.get_data_summary()

    if source_mode == "Saved CSV File":
        if csv_path is None:
            raise ValueError("Please select a saved CSV file to load.")
        path_obj = Path(csv_path)
        fetcher = StockDataFetcher(symbol=clean_symbol, period="1y")
        raw_df = fetcher.load_from_csv(path_obj)
        meta = {
            "symbol": clean_symbol,
            "requested_period": "saved_csv",
            "requested_start_date": fetcher.actual_start_date,
            "requested_end_date": fetcher.actual_end_date,
            "actual_start_date": fetcher.actual_start_date,
            "actual_end_date": fetcher.actual_end_date,
            "record_count": len(raw_df),
            "is_partial_history": False,
        }
        return raw_df.copy(), f"Saved CSV file ({path_obj.name})", meta

    if source_mode == "SQLite Database":
        storage = StockStorage(db_path)
        raw_df = storage.load_stock_data(
            symbol=clean_symbol,
            start_date=start_date,
            end_date=end_date,
        )
        actual_start = raw_df.index.min().date()
        actual_end = raw_df.index.max().date()
        meta = {
            "symbol": clean_symbol,
            "requested_period": "sqlite",
            "requested_start_date": actual_start,
            "requested_end_date": actual_end,
            "actual_start_date": actual_start,
            "actual_end_date": actual_end,
            "record_count": len(raw_df),
            "is_partial_history": False,
        }
        return raw_df.copy(), f"SQLite database ({Path(db_path).name})", meta

    if source_mode == "Deterministic Sample Data":
        raw_df = build_sample_single_stock()
        actual_start = raw_df.index.min().date()
        actual_end = raw_df.index.max().date()
        meta = {
            "symbol": clean_symbol,
            "requested_period": "sample",
            "requested_start_date": actual_start,
            "requested_end_date": actual_end,
            "actual_start_date": actual_start,
            "actual_end_date": actual_end,
            "record_count": len(raw_df),
            "is_partial_history": False,
        }
        return (
            raw_df.copy(),
            "Built-in deterministic sample data (60 trading days)",
            meta,
        )

    raise ValueError(f"Unsupported data source mode '{source_mode}'.")


def run_single_stock_pipeline(
    symbol: str,
    raw_df: pd.DataFrame,
    data_source: str,
    fetch_metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Run Phases 2 & 3 analytics, trend classification, and chart creation."""
    clean_symbol = StockDataFetcher._validate_symbol(symbol)
    preprocessor = StockDataPreprocessor()
    analytics = StockAnalytics(raw_df, preprocessor=preprocessor)
    analyzed_df = analytics.compute_indicators()
    summary = analytics.get_summary()
    trend = TrendClassifier().classify(analyzed_df)

    visualizer = StockVisualizer()
    charts = visualizer.generate_all_charts(analyzed_df, symbol=clean_symbol)

    return {
        "symbol": clean_symbol,
        "data_source": data_source,
        "fetch_metadata": fetch_metadata or {},
        "raw_df": raw_df.copy(),
        "analyzed_df": analyzed_df,
        "preprocessing_report": analytics.preprocessing_report or {},
        "summary": summary,
        "trend": trend,
        "charts": charts,
    }


def _load_multi_stock_frames(
    symbols: Sequence[str],
    source_mode: str,
    period: Optional[str] = "1y",
    start_date: Optional[Union[str, date, datetime]] = None,
    end_date: Optional[Union[str, date, datetime]] = None,
    csv_paths_map: Optional[Dict[str, Union[str, Path]]] = None,
    db_path: Union[str, Path] = DEFAULT_DB_PATH,
    live_fetch_fn: Optional[Any] = None,
) -> Tuple[Dict[str, pd.DataFrame], Dict[str, str]]:
    """Load stock DataFrames for 2+ symbols from the selected data source."""
    clean_symbols = StockComparator.validate_symbols(symbols)

    if source_mode == "Deterministic Sample Data":
        frames = build_sample_multi_stock(clean_symbols)
        sources = {
            sym: "Built-in deterministic sample data (65 trading days)"
            for sym in clean_symbols
        }
        return frames, sources

    frames: Dict[str, pd.DataFrame] = {}
    sources: Dict[str, str] = {}
    failures: List[str] = []

    for sym in clean_symbols:
        try:
            csv_path = csv_paths_map.get(sym) if csv_paths_map else None
            df, src_label, _meta = load_single_stock_data(
                symbol=sym,
                source_mode=source_mode,
                period=period,
                start_date=start_date,
                end_date=end_date,
                csv_path=csv_path,
                db_path=db_path,
                live_fetch_fn=live_fetch_fn,
            )
            frames[sym] = df
            sources[sym] = src_label
        except (StockDataFetcherError, StorageError, FileNotFoundError, ValueError) as exc:
            failures.append(f"{sym}: {exc}")

    if failures:
        raise StockComparisonError(
            "Data retrieval failed for: " + " | ".join(failures)
        )

    return frames, sources


def run_comparison_pipeline(
    symbols: Sequence[str],
    source_mode: str,
    period: Optional[str] = "1y",
    start_date: Optional[Union[str, date, datetime]] = None,
    end_date: Optional[Union[str, date, datetime]] = None,
    csv_paths_map: Optional[Dict[str, Union[str, Path]]] = None,
    db_path: Union[str, Path] = DEFAULT_DB_PATH,
    live_fetch_fn: Optional[Any] = None,
) -> Dict[str, Any]:
    """Execute Phase 4 comparison and normalized chart creation."""
    frames, source_map = _load_multi_stock_frames(
        symbols=symbols,
        source_mode=source_mode,
        period=period,
        start_date=start_date,
        end_date=end_date,
        csv_paths_map=csv_paths_map,
        db_path=db_path,
        live_fetch_fn=live_fetch_fn,
    )

    comparator = StockComparator()
    result = comparator.compare_dataframes(
        frames,
        start_date=start_date,
        end_date=end_date,
    )
    chart = StockVisualizer().plot_normalized_comparison(result.normalized_performance)
    return {
        "result": result,
        "source_map": source_map,
        "chart": chart,
    }


def run_portfolio_pipeline(
    allocations: Dict[str, float],
    initial_investment: float,
    source_mode: str,
    period: Optional[str] = "1y",
    start_date: Optional[Union[str, date, datetime]] = None,
    end_date: Optional[Union[str, date, datetime]] = None,
    csv_paths_map: Optional[Dict[str, Union[str, Path]]] = None,
    db_path: Union[str, Path] = DEFAULT_DB_PATH,
    live_fetch_fn: Optional[Any] = None,
) -> Dict[str, Any]:
    """Validate inputs, load historical prices, and run Phase 5 portfolio simulation."""
    normalized_weights = PortfolioSimulator.validate_allocations(allocations)
    capital = PortfolioSimulator.validate_initial_investment(initial_investment)
    symbols = list(normalized_weights.keys())

    try:
        frames, source_map = _load_multi_stock_frames(
            symbols=symbols,
            source_mode=source_mode,
            period=period,
            start_date=start_date,
            end_date=end_date,
            csv_paths_map=csv_paths_map,
            db_path=db_path,
            live_fetch_fn=live_fetch_fn,
        )
    except StockComparisonError as exc:
        raise PortfolioSimulationError(str(exc)) from exc

    simulator = PortfolioSimulator()
    result = simulator.simulate_dataframes(
        allocations=allocations,
        initial_investment=capital,
        stock_frames=frames,
        start_date=start_date,
        end_date=end_date,
    )
    chart = StockVisualizer().plot_portfolio_performance(result.portfolio_history)
    return {
        "result": result,
        "source_map": source_map,
        "chart": chart,
    }


def dataframe_to_csv_bytes(df: pd.DataFrame, include_index: bool = True) -> bytes:
    """Serialize a non-empty DataFrame into UTF-8 CSV bytes for download buttons."""
    if not isinstance(df, pd.DataFrame) or df.empty:
        raise ValueError("Cannot export empty DataFrame to CSV.")
    return df.copy().to_csv(index=include_index).encode("utf-8")


def generate_report_text(
    report_kind: str,
    payload: Dict[str, Any],
    report_format: str = "markdown",
) -> str:
    """Generate a Markdown or plain-text report from a session payload."""
    generator = ReportGenerator(default_format=report_format)

    if report_kind == "single":
        return generator.generate_single_stock_report(
            symbol=payload["symbol"],
            analytics_summary=payload["summary"],
            trend_result=payload.get("trend"),
            preprocessing_report=payload.get("preprocessing_report"),
            data_source=payload.get("data_source", "Unknown"),
            report_format=report_format,
        )

    if report_kind == "comparison":
        return generator.generate_comparison_report(
            comparison_result=payload["result"],
            data_sources=payload.get("source_map", {}),
            report_format=report_format,
        )

    if report_kind == "portfolio":
        return generator.generate_portfolio_report(
            portfolio_result=payload["result"],
            data_sources=payload.get("source_map", {}),
            report_format=report_format,
        )

    raise ValueError(
        f"Unknown report kind '{report_kind}'. Expected 'single', 'comparison', or 'portfolio'."
    )
