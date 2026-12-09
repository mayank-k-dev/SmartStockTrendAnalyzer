"""Bridge between FastAPI routes and existing Phase 1-6 Python modules.

All calculations, preprocessing, comparisons, portfolio simulations, SQLite
storage, and report generation live strictly in ``src/`` so zero analytics
logic is duplicated in the API layer.
"""

from __future__ import annotations

from datetime import date, datetime
import io
import math
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

# Ensure repository root is importable regardless of where uvicorn is launched
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from backend.config import PRESET_STOCKS, settings
from backend.schemas import OhlcvRecord
from src.data_preprocessor import StockDataPreprocessor
from src.portfolio_simulator import (
    PortfolioSimulationError,
    PortfolioSimulator,
)
from src.report_generator import ReportGenerator
from src.stock_analytics import StockAnalytics
from src.stock_comparator import (
    ComparisonResult,
    StockComparator,
    StockComparisonError,
)
from src.stock_data_fetcher import (
    StockDataFetcher,
    StockDataFetcherError,
)
from src.storage import StockStorage, StorageError
from src.trend_classifier import TrendClassifier
from src.ui_service import (
    DATA_SOURCE_OPTIONS,
    dataframe_to_csv_bytes,
    generate_report_text,
    infer_symbol_from_csv,
    list_saved_csv_files,
    load_single_stock_data,
)
from src.visualizer import StockVisualizer


def get_module_readiness() -> Dict[str, bool]:
    """Verify that all existing Phase 1-6 Python components are loaded."""
    return {
        "stock_data_fetcher": StockDataFetcher is not None,
        "data_preprocessor": StockDataPreprocessor is not None,
        "stock_analytics": StockAnalytics is not None,
        "trend_classifier": TrendClassifier is not None,
        "visualizer": StockVisualizer is not None,
        "stock_comparator": StockComparator is not None,
        "portfolio_simulator": PortfolioSimulator is not None,
        "storage": StockStorage is not None,
        "report_generator": ReportGenerator is not None,
    }


def get_supported_periods() -> List[str]:
    """Return supported lookback periods from Phase 1 StockDataFetcher."""
    return list(StockDataFetcher.SUPPORTED_PERIODS.keys())


def list_preset_stocks() -> List[Dict[str, object]]:
    """Return preset stocks with local CSV presence checked on disk (no fake prices)."""
    data_dir = settings.data_dir
    csv_names = (
        [p.name.upper() for p in data_dir.glob("*.csv")] if data_dir.exists() else []
    )

    items: List[Dict[str, object]] = []
    for entry in PRESET_STOCKS:
        prefix = entry["symbol"].replace(".", "_").upper()
        has_csv = any(name.startswith(prefix) for name in csv_names)
        items.append({**entry, "has_local_csv": has_csv})
    return items


def list_local_csv_metadata(data_dir: Path = settings.data_dir) -> List[Dict[str, Any]]:
    """Return metadata for CSV files inside data/stock_data/."""
    items: List[Dict[str, Any]] = []
    for path in list_saved_csv_files(data_dir):
        items.append(
            {
                "filename": path.name,
                "inferred_symbol": infer_symbol_from_csv(path),
                "size_bytes": path.stat().st_size,
            }
        )
    return items


def clean_float(value: Any) -> Optional[float]:
    """Convert numeric values to JSON-safe finite Python floats or None."""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def serialize_scalar(value: Any) -> Any:
    """Convert pandas/numpy/date objects recursively to JSON-safe Python primitives."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, pd.Timestamp):
        return value.date().isoformat()
    if isinstance(value, dict):
        return {str(k): serialize_scalar(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serialize_scalar(v) for v in value]
    if isinstance(value, int):
        return int(value)
    if isinstance(value, float):
        return clean_float(value)
    if hasattr(value, "item"):
        return serialize_scalar(value.item())
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value


def resolve_saved_csv_path(
    symbol: str,
    csv_filename: Optional[str] = None,
    data_dir: Path = settings.data_dir,
) -> Path:
    """Safely resolve a CSV file inside data_dir without allowing path traversal."""
    resolved_dir = data_dir.resolve()
    if not resolved_dir.exists():
        raise FileNotFoundError(
            f"Local stock_data directory does not exist ({resolved_dir})."
        )

    if csv_filename:
        candidate = (resolved_dir / Path(csv_filename).name).resolve()
        if candidate.parent != resolved_dir or candidate.suffix.lower() != ".csv":
            raise ValueError("Invalid CSV filename specified.")
        if not candidate.exists():
            raise FileNotFoundError(
                f"Saved CSV file '{candidate.name}' was not found in data/stock_data/."
            )
        return candidate

    clean_symbol = StockDataFetcher._validate_symbol(symbol)
    prefix = clean_symbol.replace(".", "_").upper()
    matches = sorted(
        p for p in resolved_dir.glob("*.csv") if p.name.upper().startswith(prefix)
    )
    if not matches:
        raise FileNotFoundError(
            f"No saved CSV file found matching '{clean_symbol}' in data/stock_data/."
        )
    return matches[0]


def _parse_optional_dates(
    start_date: Optional[str],
    end_date: Optional[str],
) -> Tuple[Optional[date], Optional[date]]:
    """Validate ISO start/end dates consistently using Phase 1 rules."""
    parsed_start = (
        StockDataFetcher._parse_date(start_date, "start_date")
        if start_date
        else None
    )
    parsed_end = (
        StockDataFetcher._parse_date(end_date, "end_date")
        if end_date
        else None
    )
    if parsed_start and parsed_end and parsed_start > parsed_end:
        raise ValueError(
            f"Invalid date range: start_date ({parsed_start}) cannot exceed end_date ({parsed_end})."
        )
    return parsed_start, parsed_end


def _slice_date_window(
    df: pd.DataFrame,
    parsed_start: Optional[date],
    parsed_end: Optional[date],
) -> pd.DataFrame:
    """Apply optional date filtering to CSV/sample DataFrames."""
    if parsed_start is None and parsed_end is None:
        return df

    working = df.copy()
    if not isinstance(working.index, pd.DatetimeIndex):
        working.index = pd.to_datetime(working.index)
    if parsed_start is not None:
        working = working.loc[working.index >= pd.Timestamp(parsed_start)]
    if parsed_end is not None:
        working = working.loc[working.index <= pd.Timestamp(parsed_end)]
    if working.empty:
        raise ValueError(
            f"No trading records remain within the selected range "
            f"({parsed_start or 'earliest'} to {parsed_end or 'latest'})."
        )
    return working


def records_to_dataframe(records: Sequence[OhlcvRecord]) -> pd.DataFrame:
    """Convert OHLCV record models into a clean Date-indexed DataFrame."""
    if not records:
        raise ValueError("OHLCV records payload cannot be empty.")

    rows = []
    for item in records:
        row: Dict[str, Any] = {
            "Date": item.date,
            "Open": item.open,
            "High": item.high,
            "Low": item.low,
            "Close": item.close,
            "Volume": 0.0 if item.volume is None else item.volume,
        }
        if item.adj_close is not None:
            row["Adj Close"] = item.adj_close
        rows.append(row)

    df = pd.DataFrame(rows)
    df["Date"] = pd.to_datetime(df["Date"])
    return df.set_index("Date").sort_index()


def _serialize_analysis_series(analyzed_df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Serialize processed DataFrame with Phase 2 indicators for JSON charts."""
    points: List[Dict[str, Any]] = []
    for dt_idx, row in analyzed_df.iterrows():
        date_str = pd.Timestamp(dt_idx).strftime("%Y-%m-%d")
        close_val = clean_float(row.get("Close"))
        if close_val is None:
            continue
        points.append(
            {
                "date": date_str,
                "open": clean_float(row.get("Open")),
                "high": clean_float(row.get("High")),
                "low": clean_float(row.get("Low")),
                "close": close_val,
                "volume": clean_float(row.get("Volume")),
                "daily_return": clean_float(row.get("Daily_Return")),
                "cumulative_return": clean_float(row.get("Cumulative_Return")),
                "sma_20": clean_float(row.get("SMA_20")),
                "sma_50": clean_float(row.get("SMA_50")),
                "rolling_volatility": clean_float(row.get("Rolling_Volatility")),
            }
        )
    return points


def _build_single_analysis_payload(
    symbol: str,
    raw_df: pd.DataFrame,
    data_source: str,
    fetch_metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Run Phases 2 & 3 analytics + TrendClassifier and serialize cleanly."""
    clean_symbol = StockDataFetcher._validate_symbol(symbol)
    preprocessor = StockDataPreprocessor()
    analytics = StockAnalytics(raw_df, preprocessor=preprocessor)
    analyzed_df = analytics.compute_indicators()
    summary = analytics.get_summary()
    trend = TrendClassifier().classify(analyzed_df)

    trend_dict = trend.to_dict()
    trend_dict["rule_description"] = TrendClassifier.describe_rule()

    return {
        "symbol": clean_symbol,
        "data_source": data_source,
        "fetch_metadata": serialize_scalar(fetch_metadata or {}),
        "preprocessing_report": serialize_scalar(analytics.preprocessing_report or {}),
        "summary": serialize_scalar(summary),
        "trend": serialize_scalar(trend_dict),
        "series": _serialize_analysis_series(analyzed_df),
        "disclaimer": (
            "All indicators summarize historical daily market data only and do NOT "
            "predict future prices or constitute financial advice."
        ),
    }


def execute_single_analysis(
    symbol: str,
    source_mode: str,
    period: Optional[str] = "1y",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    csv_filename: Optional[str] = None,
    save_to_sqlite: bool = False,
    db_path: Path = settings.db_path,
    data_dir: Path = settings.data_dir,
) -> Dict[str, Any]:
    """Load historical data from selected source and compute Phase 2 analytics & trend."""
    clean_symbol = StockDataFetcher._validate_symbol(symbol)
    parsed_start, parsed_end = _parse_optional_dates(start_date, end_date)

    resolved_csv: Optional[Path] = None
    if source_mode == "Saved CSV File":
        resolved_csv = resolve_saved_csv_path(
            clean_symbol, csv_filename=csv_filename, data_dir=data_dir
        )

    effective_period = None if parsed_start is not None else (period or "1y")
    raw_df, data_source, fetch_meta = load_single_stock_data(
        symbol=clean_symbol,
        source_mode=source_mode,
        period=effective_period,
        start_date=parsed_start,
        end_date=parsed_end,
        csv_path=resolved_csv,
        db_path=db_path,
    )

    if source_mode in {"Saved CSV File", "Deterministic Sample Data"} and (
        parsed_start is not None or parsed_end is not None
    ):
        raw_df = _slice_date_window(raw_df, parsed_start, parsed_end)
        fetch_meta = {
            **fetch_meta,
            "requested_start_date": parsed_start or raw_df.index.min().date(),
            "requested_end_date": parsed_end or raw_df.index.max().date(),
            "actual_start_date": raw_df.index.min().date(),
            "actual_end_date": raw_df.index.max().date(),
            "record_count": len(raw_df),
        }

    result = _build_single_analysis_payload(
        symbol=clean_symbol,
        raw_df=raw_df,
        data_source=data_source,
        fetch_metadata=fetch_meta,
    )

    if save_to_sqlite:
        storage = StockStorage(db_path)
        storage.save_stock_data(
            clean_symbol, raw_df, data_source=data_source, on_duplicate="skip"
        )
        preprocessor = StockDataPreprocessor()
        analytics = StockAnalytics(raw_df, preprocessor=preprocessor)
        analyzed_df = analytics.compute_indicators()
        trend = TrendClassifier().classify(analyzed_df)
        storage.save_analysis_result(
            clean_symbol,
            analytics.get_summary(),
            trend_result=trend,
            data_source=data_source,
        )

    return result


def _load_multi_frames_for_api(
    symbols: Sequence[str],
    source_mode: str,
    period: Optional[str] = "1y",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    csv_filenames: Optional[Dict[str, str]] = None,
    db_path: Path = settings.db_path,
    data_dir: Path = settings.data_dir,
) -> Tuple[Dict[str, pd.DataFrame], Dict[str, str], Optional[date], Optional[date]]:
    """Resolve and load 2+ stock DataFrames cleanly for Comparison / Portfolio."""
    clean_symbols = StockComparator.validate_symbols(symbols)
    parsed_start, parsed_end = _parse_optional_dates(start_date, end_date)
    effective_period = None if parsed_start is not None else (period or "1y")

    if source_mode == "Deterministic Sample Data":
        from src.ui_service import build_sample_multi_stock

        frames = build_sample_multi_stock(clean_symbols)
        if parsed_start is not None or parsed_end is not None:
            frames = {
                sym: _slice_date_window(df, parsed_start, parsed_end)
                for sym, df in frames.items()
            }
        source_map = {
            sym: "Built-in deterministic sample data (65 trading days)"
            for sym in clean_symbols
        }
        return frames, source_map, parsed_start, parsed_end

    frames: Dict[str, pd.DataFrame] = {}
    source_map: Dict[str, str] = {}
    failures: List[str] = []

    for sym in clean_symbols:
        try:
            csv_path = None
            if source_mode == "Saved CSV File":
                requested_name = csv_filenames.get(sym) if csv_filenames else None
                csv_path = resolve_saved_csv_path(
                    sym, csv_filename=requested_name, data_dir=data_dir
                )
            df, label, _meta = load_single_stock_data(
                symbol=sym,
                source_mode=source_mode,
                period=effective_period,
                start_date=parsed_start,
                end_date=parsed_end,
                csv_path=csv_path,
                db_path=db_path,
            )
            if source_mode == "Saved CSV File" and (
                parsed_start is not None or parsed_end is not None
            ):
                df = _slice_date_window(df, parsed_start, parsed_end)
            frames[sym] = df
            source_map[sym] = label
        except (StockDataFetcherError, StorageError, FileNotFoundError, ValueError) as exc:
            failures.append(f"{sym}: {exc}")

    if failures:
        raise StockComparisonError("Data retrieval failed for: " + " | ".join(failures))

    return frames, source_map, parsed_start, parsed_end


def _serialize_wide_series(df: pd.DataFrame, symbols: Sequence[str]) -> List[Dict[str, Any]]:
    """Serialize a date-indexed multi-stock DataFrame for Recharts/Lightweight Charts."""
    rows: List[Dict[str, Any]] = []
    for dt_idx, row in df.iterrows():
        entry: Dict[str, Any] = {"date": pd.Timestamp(dt_idx).strftime("%Y-%m-%d")}
        for sym in symbols:
            entry[sym] = clean_float(row.get(sym))
        rows.append(entry)
    return rows


def execute_comparison(
    symbols: Sequence[str],
    source_mode: str,
    period: Optional[str] = "1y",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    csv_filenames: Optional[Dict[str, str]] = None,
    db_path: Path = settings.db_path,
    data_dir: Path = settings.data_dir,
) -> Tuple[ComparisonResult, Dict[str, str], Dict[str, Any]]:
    """Execute Phase 4 multi-stock comparison and return domain result + JSON payload."""
    frames, source_map, parsed_start, parsed_end = _load_multi_frames_for_api(
        symbols=symbols,
        source_mode=source_mode,
        period=period,
        start_date=start_date,
        end_date=end_date,
        csv_filenames=csv_filenames,
        db_path=db_path,
        data_dir=data_dir,
    )
    comparator = StockComparator()
    result = comparator.compare_dataframes(
        frames,
        start_date=parsed_start,
        end_date=parsed_end,
    )

    summary_rows = [
        serialize_scalar(row) for row in result.summary_table.to_dict(orient="records")
    ]
    payload = {
        "symbols": list(result.symbols),
        "source_map": source_map,
        "common_start_date": result.common_start_date.isoformat(),
        "common_end_date": result.common_end_date.isoformat(),
        "common_trading_days": int(result.common_trading_days),
        "volatility_method": result.volatility_method,
        "notes": list(result.notes),
        "summary_table": summary_rows,
        "normalized_series": _serialize_wide_series(
            result.normalized_performance, result.symbols
        ),
        "closing_prices_series": _serialize_wide_series(
            result.closing_prices, result.symbols
        ),
        "disclaimer": (
            "Base-100 normalized historical performance across the common overlapping "
            "trading dates. Does not predict future returns."
        ),
    }
    return result, source_map, payload


def execute_portfolio_simulation(
    allocations: Dict[str, float],
    initial_investment: float,
    source_mode: str,
    period: Optional[str] = "1y",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    csv_filenames: Optional[Dict[str, str]] = None,
    db_path: Path = settings.db_path,
    data_dir: Path = settings.data_dir,
):
    """Execute Phase 5 hypothetical portfolio simulation and serialize output."""
    normalized_weights = PortfolioSimulator.validate_allocations(allocations)
    capital = PortfolioSimulator.validate_initial_investment(initial_investment)
    symbols = list(normalized_weights.keys())

    try:
        frames, source_map, parsed_start, parsed_end = _load_multi_frames_for_api(
            symbols=symbols,
            source_mode=source_mode,
            period=period,
            start_date=start_date,
            end_date=end_date,
            csv_filenames=csv_filenames,
            db_path=db_path,
            data_dir=data_dir,
        )
    except StockComparisonError as exc:
        raise PortfolioSimulationError(str(exc)) from exc

    simulator = PortfolioSimulator()
    result = simulator.simulate_dataframes(
        allocations=allocations,
        initial_investment=capital,
        stock_frames=frames,
        start_date=parsed_start,
        end_date=parsed_end,
    )

    series_rows: List[Dict[str, Any]] = []
    for dt_idx, row in result.portfolio_history.iterrows():
        series_rows.append(
            {
                "date": pd.Timestamp(dt_idx).strftime("%Y-%m-%d"),
                "Portfolio_Value": clean_float(row.get("Portfolio_Value")),
                "Benchmark_Value": clean_float(row.get("Benchmark_Value")),
                "Portfolio_Return": clean_float(row.get("Portfolio_Return")),
                "Benchmark_Return": clean_float(row.get("Benchmark_Return")),
                "Portfolio_Daily_Return": clean_float(row.get("Portfolio_Daily_Return")),
            }
        )

    payload = {
        "symbols": list(result.symbols),
        "allocations_pct": serialize_scalar(result.allocations_pct),
        "initial_investment": float(result.initial_investment),
        "start_date": result.start_date.isoformat(),
        "end_date": result.end_date.isoformat(),
        "trading_days": int(result.trading_days),
        "final_value": float(result.final_value),
        "profit_or_loss": float(result.profit_or_loss),
        "total_return": float(result.total_return),
        "benchmark_final_value": float(result.benchmark_final_value),
        "benchmark_profit_or_loss": float(result.benchmark_profit_or_loss),
        "benchmark_total_return": float(result.benchmark_total_return),
        "excess_return_vs_benchmark": float(result.excess_return_vs_benchmark),
        "allocation_breakdown": [
            serialize_scalar(r)
            for r in result.allocation_breakdown.to_dict(orient="records")
        ],
        "portfolio_series": series_rows,
        "assumptions": list(result.assumptions),
        "notes": list(result.notes),
        "source_map": source_map,
        "disclaimer": (
            "Strictly a historical hypothetical simulation — NOT a price prediction, "
            "investment advice, or buy/sell recommendation."
        ),
    }
    return result, source_map, payload


def parse_uploaded_csv_bytes(file_bytes: bytes, filename: str) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Inspect and validate uploaded CSV bytes without fabricating missing prices."""
    if not filename or not filename.lower().endswith(".csv"):
        raise ValueError("Uploaded file must have a .csv extension.")
    if not file_bytes:
        raise ValueError("Uploaded CSV file is empty.")
    if len(file_bytes) > settings.max_csv_upload_bytes:
        raise ValueError(
            f"CSV file exceeds maximum allowed size of "
            f"{settings.max_csv_upload_bytes // (1024 * 1024)} MB."
        )

    try:
        raw_df = pd.read_csv(io.BytesIO(file_bytes))
    except Exception as exc:
        raise ValueError(f"Could not parse CSV file '{filename}': {exc}") from exc

    if raw_df.empty:
        raise ValueError(f"CSV file '{filename}' contains no data rows.")

    inferred_symbol = infer_symbol_from_csv(filename) or "UPLOADED"
    columns_detected = [str(col) for col in raw_df.columns]

    date_col_detected: Optional[str] = None
    working = raw_df.copy()
    if "Date" in working.columns:
        date_col_detected = "Date"
    elif len(working.columns) > 0 and (
        str(working.columns[0]).startswith("Unnamed")
        or str(working.columns[0]).strip().lower() == "date"
    ):
        date_col_detected = str(working.columns[0])
        if date_col_detected != "Date":
            working = working.rename(columns={date_col_detected: "Date"})

    required_cols = list(StockDataPreprocessor.DEFAULT_REQUIRED_COLUMNS)
    missing_cols = [col for col in required_cols if col not in working.columns]

    null_counts: Dict[str, int] = {
        col: int(working[col].isna().sum()) for col in working.columns
    }
    duplicate_date_count = 0
    if "Date" in working.columns:
        parsed_dates = pd.to_datetime(working["Date"], errors="coerce")
        duplicate_date_count = int(parsed_dates.dropna().duplicated().sum())

    # Prepare frame for StockDataPreprocessor validation if Date column exists
    prep_candidate = working.copy()
    if "Date" in prep_candidate.columns:
        prep_candidate = prep_candidate.set_index("Date")

    is_valid_for_analysis = False
    valid_rows_after_cleaning = 0
    validation_message = "Ready for Phase 2 analytics."

    if missing_cols:
        validation_message = (
            f"Missing required column(s): {', '.join(missing_cols)}. "
            f"Required columns: Date, {', '.join(required_cols)}."
        )
    elif date_col_detected is None:
        validation_message = (
            "Could not detect a Date column (expected 'Date' header or date index column)."
        )
    else:
        try:
            cleaned = StockDataPreprocessor().preprocess(prep_candidate)
            is_valid_for_analysis = True
            valid_rows_after_cleaning = len(cleaned)
            dropped = len(raw_df) - valid_rows_after_cleaning
            if dropped > 0:
                validation_message = (
                    f"Valid CSV with {valid_rows_after_cleaning} usable rows "
                    f"({dropped} incomplete/duplicate row(s) will be removed safely without fabricating values)."
                )
        except ValueError as exc:
            validation_message = str(exc)

    preview_records = [
        serialize_scalar(row) for row in raw_df.head(10).to_dict(orient="records")
    ]
    preview_meta = {
        "filename": Path(filename).name,
        "inferred_symbol": inferred_symbol,
        "total_rows": len(raw_df),
        "columns_detected": columns_detected,
        "date_column_detected": date_col_detected,
        "missing_required_columns": missing_cols,
        "null_counts": null_counts,
        "duplicate_date_count": duplicate_date_count,
        "is_valid_for_analysis": is_valid_for_analysis,
        "validation_message": validation_message,
        "valid_rows_after_cleaning": valid_rows_after_cleaning,
        "preview_rows": preview_records,
    }
    return prep_candidate, preview_meta


__all__ = [
    "DATA_SOURCE_OPTIONS",
    "PortfolioSimulationError",
    "StockComparisonError",
    "StockDataFetcherError",
    "StorageError",
    "clean_float",
    "dataframe_to_csv_bytes",
    "execute_comparison",
    "execute_portfolio_simulation",
    "execute_single_analysis",
    "generate_report_text",
    "get_module_readiness",
    "get_supported_periods",
    "list_local_csv_metadata",
    "list_preset_stocks",
    "parse_uploaded_csv_bytes",
    "records_to_dataframe",
    "resolve_saved_csv_path",
    "serialize_scalar",
]
