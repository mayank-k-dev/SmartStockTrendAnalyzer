"""Workflow helpers bridging FastAPI storage, CSV, and reporting routes to src/."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from backend.config import settings
from backend.schemas import (
    CsvExportRequest,
    OhlcvRecord,
    ReportRequest,
    SaveAnalysisRequest,
    SaveComparisonRequest,
    SavePortfolioRequest,
    SaveStockRequest,
)
from backend.services.engine import (
    _build_single_analysis_payload,
    _load_multi_frames_for_api,
    _parse_optional_dates,
    _slice_date_window,
    dataframe_to_csv_bytes,
    generate_report_text,
    parse_uploaded_csv_bytes,
    records_to_dataframe,
    resolve_saved_csv_path,
)
from src.data_preprocessor import StockDataPreprocessor
from src.portfolio_simulator import PortfolioSimulator
from src.stock_analytics import StockAnalytics
from src.stock_comparator import StockComparator
from src.stock_data_fetcher import StockDataFetcher
from src.storage import StockStorage
from src.trend_classifier import TrendClassifier
from src.ui_service import load_single_stock_data


def _safe_filename_slug(text: str) -> str:
    """Convert symbol or list of symbols into a clean filename-safe slug."""
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", text.strip()).strip("_") or "stock"


def _resolve_single_raw_df(
    *,
    symbol: str,
    source_mode: str,
    period: Optional[str],
    start_date: Optional[str],
    end_date: Optional[str],
    csv_filename: Optional[str],
    records: Optional[List[OhlcvRecord]],
    data_source_label: Optional[str],
    db_path: Path,
    data_dir: Path,
) -> Tuple[str, pd.DataFrame, str]:
    """Load raw OHLCV DataFrame from client rows or selected backend data source."""
    clean_symbol = StockDataFetcher._validate_symbol(symbol)

    if records:
        df = records_to_dataframe(records)
        cleaned = StockDataPreprocessor().preprocess(df)
        label = (data_source_label or source_mode or "Validated API Records").strip()
        return clean_symbol, cleaned, label

    parsed_start, parsed_end = _parse_optional_dates(start_date, end_date)
    csv_path = (
        resolve_saved_csv_path(clean_symbol, csv_filename=csv_filename, data_dir=data_dir)
        if source_mode == "Saved CSV File"
        else None
    )
    effective_period = None if parsed_start is not None else (period or "1y")
    raw_df, resolved_label, _meta = load_single_stock_data(
        symbol=clean_symbol,
        source_mode=source_mode,
        period=effective_period,
        start_date=parsed_start,
        end_date=parsed_end,
        csv_path=csv_path,
        db_path=db_path,
    )
    if source_mode in {"Saved CSV File", "Deterministic Sample Data"} and (
        parsed_start is not None or parsed_end is not None
    ):
        raw_df = _slice_date_window(raw_df, parsed_start, parsed_end)
    return clean_symbol, raw_df, (data_source_label or resolved_label)


def _resolve_multi_raw_frames(
    *,
    symbols: List[str],
    source_mode: str,
    period: Optional[str],
    start_date: Optional[str],
    end_date: Optional[str],
    csv_filenames: Optional[Dict[str, str]],
    frames: Optional[Dict[str, List[OhlcvRecord]]],
    data_sources: Optional[Dict[str, str]],
    db_path: Path,
    data_dir: Path,
) -> Tuple[Dict[str, pd.DataFrame], Dict[str, str], Any, Any]:
    """Resolve raw OHLCV frames for multi-stock comparison or portfolio actions."""
    clean_symbols = StockComparator.validate_symbols(symbols)
    parsed_start, parsed_end = _parse_optional_dates(start_date, end_date)

    if frames:
        resolved_frames: Dict[str, pd.DataFrame] = {}
        missing_syms: List[str] = []
        for sym in clean_symbols:
            rows = frames.get(sym)
            if not rows:
                missing_syms.append(sym)
                continue
            df = records_to_dataframe(rows)
            resolved_frames[sym] = StockDataPreprocessor().preprocess(df)
        if missing_syms:
            raise ValueError(
                f"Missing historical rows for symbol(s): {', '.join(missing_syms)}."
            )
        resolved_sources = {
            sym: (data_sources or {}).get(sym, source_mode) for sym in clean_symbols
        }
        return resolved_frames, resolved_sources, parsed_start, parsed_end

    loaded_frames, loaded_sources, parsed_start, parsed_end = _load_multi_frames_for_api(
        symbols=clean_symbols,
        source_mode=source_mode,
        period=period,
        start_date=start_date,
        end_date=end_date,
        csv_filenames=csv_filenames,
        db_path=db_path,
        data_dir=data_dir,
    )
    return loaded_frames, loaded_sources, parsed_start, parsed_end


def save_stock_to_sqlite(
    payload: SaveStockRequest,
    db_path: Path = settings.db_path,
    data_dir: Path = settings.data_dir,
) -> Dict[str, Any]:
    """Validate/load stock OHLCV rows and persist them into SQLite."""
    clean_symbol, raw_df, label = _resolve_single_raw_df(
        symbol=payload.symbol,
        source_mode=payload.source_mode,
        period=payload.period,
        start_date=payload.start_date,
        end_date=payload.end_date,
        csv_filename=payload.csv_filename,
        records=payload.records,
        data_source_label=payload.data_source if payload.records else None,
        db_path=db_path,
        data_dir=data_dir,
    )
    storage = StockStorage(db_path)
    counts = storage.save_stock_data(
        clean_symbol,
        raw_df,
        data_source=label,
        on_duplicate=payload.on_duplicate,
    )
    return {"symbol": clean_symbol, "data_source": label, **counts}


def save_analysis_to_sqlite(
    payload: SaveAnalysisRequest,
    db_path: Path = settings.db_path,
    data_dir: Path = settings.data_dir,
) -> int:
    """Run Phase 2 analytics + trend classification and persist summary to SQLite."""
    clean_symbol, raw_df, label = _resolve_single_raw_df(
        symbol=payload.symbol,
        source_mode=payload.source_mode,
        period=payload.period,
        start_date=payload.start_date,
        end_date=payload.end_date,
        csv_filename=payload.csv_filename,
        records=payload.records,
        data_source_label=payload.data_source,
        db_path=db_path,
        data_dir=data_dir,
    )
    analytics = StockAnalytics(raw_df, preprocessor=StockDataPreprocessor())
    analyzed = analytics.compute_indicators()
    summary = analytics.get_summary()
    trend = TrendClassifier().classify(analyzed)

    storage = StockStorage(db_path)
    return storage.save_analysis_result(
        clean_symbol, summary, trend_result=trend, data_source=label
    )


def save_comparison_to_sqlite(
    payload: SaveComparisonRequest,
    db_path: Path = settings.db_path,
    data_dir: Path = settings.data_dir,
) -> int:
    """Compute Phase 4 comparison through Python core and persist to SQLite."""
    frames, source_map, parsed_start, parsed_end = _resolve_multi_raw_frames(
        symbols=payload.symbols,
        source_mode=payload.source_mode,
        period=payload.period,
        start_date=payload.start_date,
        end_date=payload.end_date,
        csv_filenames=payload.csv_filenames,
        frames=payload.frames,
        data_sources=payload.data_sources,
        db_path=db_path,
        data_dir=data_dir,
    )
    result = StockComparator().compare_dataframes(
        frames, start_date=parsed_start, end_date=parsed_end
    )
    storage = StockStorage(db_path)
    return storage.save_comparison_result(result, data_sources=source_map)


def save_portfolio_to_sqlite(
    payload: SavePortfolioRequest,
    db_path: Path = settings.db_path,
    data_dir: Path = settings.data_dir,
) -> int:
    """Run Phase 5 portfolio simulation through Python core and persist to SQLite."""
    weights = PortfolioSimulator.validate_allocations(payload.allocations)
    capital = PortfolioSimulator.validate_initial_investment(payload.initial_investment)
    symbols = list(weights.keys())

    frames, source_map, parsed_start, parsed_end = _resolve_multi_raw_frames(
        symbols=symbols,
        source_mode=payload.source_mode,
        period=payload.period,
        start_date=payload.start_date,
        end_date=payload.end_date,
        csv_filenames=payload.csv_filenames,
        frames=payload.frames,
        data_sources=payload.data_sources,
        db_path=db_path,
        data_dir=data_dir,
    )
    result = PortfolioSimulator().simulate_dataframes(
        allocations=payload.allocations,
        initial_investment=capital,
        stock_frames=frames,
        start_date=parsed_start,
        end_date=parsed_end,
    )
    storage = StockStorage(db_path)
    return storage.save_portfolio_simulation(result, data_sources=source_map)


def analyze_uploaded_csv(
    file_bytes: bytes,
    filename: str,
    symbol_override: Optional[str] = None,
    save_to_sqlite: bool = False,
    db_path: Path = settings.db_path,
) -> Dict[str, Any]:
    """Validate uploaded CSV via StockDataPreprocessor and compute Phase 2 analytics."""
    raw_df, preview_meta = parse_uploaded_csv_bytes(file_bytes, filename)
    if not preview_meta["is_valid_for_analysis"]:
        raise ValueError(preview_meta["validation_message"])

    chosen_symbol = (symbol_override or "").strip() or preview_meta["inferred_symbol"]
    clean_symbol = StockDataFetcher._validate_symbol(chosen_symbol)
    source_label = f"Uploaded CSV ({preview_meta['filename']})"

    cleaned_df = StockDataPreprocessor().preprocess(raw_df)
    fetch_meta = {
        "symbol": clean_symbol,
        "requested_period": "uploaded_csv",
        "actual_start_date": cleaned_df.index.min().date(),
        "actual_end_date": cleaned_df.index.max().date(),
        "record_count": len(cleaned_df),
        "is_partial_history": False,
    }
    payload = _build_single_analysis_payload(
        symbol=clean_symbol,
        raw_df=cleaned_df,
        data_source=source_label,
        fetch_metadata=fetch_meta,
    )

    if save_to_sqlite:
        storage = StockStorage(db_path)
        storage.save_stock_data(
            clean_symbol, cleaned_df, data_source=source_label, on_duplicate="skip"
        )
        analytics = StockAnalytics(cleaned_df, preprocessor=StockDataPreprocessor())
        analyzed_df = analytics.compute_indicators()
        trend = TrendClassifier().classify(analyzed_df)
        storage.save_analysis_result(
            clean_symbol,
            analytics.get_summary(),
            trend_result=trend,
            data_source=source_label,
        )

    return payload


def build_csv_export(
    payload: CsvExportRequest,
    db_path: Path = settings.db_path,
    data_dir: Path = settings.data_dir,
) -> Tuple[bytes, str]:
    """Produce CSV bytes and download filename for single, comparison, or portfolio."""
    if payload.export_kind == "single":
        if not payload.symbol:
            raise ValueError("symbol is required for single-stock CSV export.")
        clean_symbol, raw_df, _label = _resolve_single_raw_df(
            symbol=payload.symbol,
            source_mode=payload.source_mode,
            period=payload.period,
            start_date=payload.start_date,
            end_date=payload.end_date,
            csv_filename=payload.csv_filename,
            records=payload.records,
            data_source_label=None,
            db_path=db_path,
            data_dir=data_dir,
        )
        analyzed = StockAnalytics(raw_df, preprocessor=StockDataPreprocessor()).compute_indicators()
        csv_bytes = dataframe_to_csv_bytes(analyzed, include_index=True)
        filename = f"{_safe_filename_slug(clean_symbol)}_analytics.csv"
        return csv_bytes, filename

    if payload.export_kind == "comparison":
        if not payload.symbols or len(payload.symbols) < 2:
            raise ValueError("At least two symbols are required for comparison CSV export.")
        frames, _sources, parsed_start, parsed_end = _resolve_multi_raw_frames(
            symbols=payload.symbols,
            source_mode=payload.source_mode,
            period=payload.period,
            start_date=payload.start_date,
            end_date=payload.end_date,
            csv_filenames=payload.csv_filenames,
            frames=payload.frames,
            data_sources=None,
            db_path=db_path,
            data_dir=data_dir,
        )
        result = StockComparator().compare_dataframes(
            frames, start_date=parsed_start, end_date=parsed_end
        )
        csv_bytes = dataframe_to_csv_bytes(result.summary_table, include_index=False)
        slug = "_vs_".join(_safe_filename_slug(s) for s in result.symbols)
        return csv_bytes, f"comparison_{slug}.csv"

    if payload.export_kind == "portfolio":
        if not payload.allocations or payload.initial_investment is None:
            raise ValueError(
                "allocations and initial_investment are required for portfolio CSV export."
            )
        weights = PortfolioSimulator.validate_allocations(payload.allocations)
        capital = PortfolioSimulator.validate_initial_investment(payload.initial_investment)
        frames, _sources, parsed_start, parsed_end = _resolve_multi_raw_frames(
            symbols=list(weights.keys()),
            source_mode=payload.source_mode,
            period=payload.period,
            start_date=payload.start_date,
            end_date=payload.end_date,
            csv_filenames=payload.csv_filenames,
            frames=payload.frames,
            data_sources=None,
            db_path=db_path,
            data_dir=data_dir,
        )
        result = PortfolioSimulator().simulate_dataframes(
            allocations=payload.allocations,
            initial_investment=capital,
            stock_frames=frames,
            start_date=parsed_start,
            end_date=parsed_end,
        )
        csv_bytes = dataframe_to_csv_bytes(result.allocation_breakdown, include_index=False)
        return csv_bytes, "portfolio_simulation_breakdown.csv"

    raise ValueError(f"Unsupported export_kind '{payload.export_kind}'.")


def build_report_output(
    payload: ReportRequest,
    db_path: Path = settings.db_path,
    data_dir: Path = settings.data_dir,
) -> Dict[str, Any]:
    """Generate a Markdown or plain-text report strictly using Phase 6 ReportGenerator."""
    ext = "md" if payload.report_format == "markdown" else "txt"
    content_type = (
        "text/markdown; charset=utf-8"
        if payload.report_format == "markdown"
        else "text/plain; charset=utf-8"
    )

    if payload.report_kind == "single":
        if not payload.symbol:
            raise ValueError("symbol is required for a single-stock report.")
        clean_symbol, raw_df, label = _resolve_single_raw_df(
            symbol=payload.symbol,
            source_mode=payload.source_mode,
            period=payload.period,
            start_date=payload.start_date,
            end_date=payload.end_date,
            csv_filename=payload.csv_filename,
            records=payload.records,
            data_source_label=payload.data_source_label,
            db_path=db_path,
            data_dir=data_dir,
        )
        prep = StockDataPreprocessor()
        analytics = StockAnalytics(raw_df, preprocessor=prep)
        analyzed = analytics.compute_indicators()
        summary = analytics.get_summary()
        trend = TrendClassifier().classify(analyzed)
        content = generate_report_text(
            report_kind="single",
            payload={
                "symbol": clean_symbol,
                "summary": summary,
                "trend": trend,
                "preprocessing_report": analytics.preprocessing_report,
                "data_source": label,
            },
            report_format=payload.report_format,
        )
        filename = f"{_safe_filename_slug(clean_symbol)}_analysis_report.{ext}"
        return {
            "report_kind": "single",
            "report_format": payload.report_format,
            "filename": filename,
            "content_type": content_type,
            "content": content,
        }

    if payload.report_kind == "comparison":
        if not payload.symbols or len(payload.symbols) < 2:
            raise ValueError("At least two symbols are required for a comparison report.")
        frames, source_map, parsed_start, parsed_end = _resolve_multi_raw_frames(
            symbols=payload.symbols,
            source_mode=payload.source_mode,
            period=payload.period,
            start_date=payload.start_date,
            end_date=payload.end_date,
            csv_filenames=payload.csv_filenames,
            frames=payload.frames,
            data_sources=payload.data_sources,
            db_path=db_path,
            data_dir=data_dir,
        )
        result = StockComparator().compare_dataframes(
            frames, start_date=parsed_start, end_date=parsed_end
        )
        content = generate_report_text(
            report_kind="comparison",
            payload={"result": result, "source_map": source_map},
            report_format=payload.report_format,
        )
        slug = "_vs_".join(_safe_filename_slug(s) for s in result.symbols)
        return {
            "report_kind": "comparison",
            "report_format": payload.report_format,
            "filename": f"comparison_{slug}_report.{ext}",
            "content_type": content_type,
            "content": content,
        }

    if payload.report_kind == "portfolio":
        if not payload.allocations or payload.initial_investment is None:
            raise ValueError(
                "allocations and initial_investment are required for a portfolio report."
            )
        weights = PortfolioSimulator.validate_allocations(payload.allocations)
        capital = PortfolioSimulator.validate_initial_investment(payload.initial_investment)
        frames, source_map, parsed_start, parsed_end = _resolve_multi_raw_frames(
            symbols=list(weights.keys()),
            source_mode=payload.source_mode,
            period=payload.period,
            start_date=payload.start_date,
            end_date=payload.end_date,
            csv_filenames=payload.csv_filenames,
            frames=payload.frames,
            data_sources=payload.data_sources,
            db_path=db_path,
            data_dir=data_dir,
        )
        result = PortfolioSimulator().simulate_dataframes(
            allocations=payload.allocations,
            initial_investment=capital,
            stock_frames=frames,
            start_date=parsed_start,
            end_date=parsed_end,
        )
        content = generate_report_text(
            report_kind="portfolio",
            payload={"result": result, "source_map": source_map},
            report_format=payload.report_format,
        )
        return {
            "report_kind": "portfolio",
            "report_format": payload.report_format,
            "filename": f"portfolio_simulation_report.{ext}",
            "content_type": content_type,
            "content": content,
        }

    raise ValueError(f"Unsupported report_kind '{payload.report_kind}'.")
