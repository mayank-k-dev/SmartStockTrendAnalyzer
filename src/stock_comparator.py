"""Multi-stock comparison module for Phase 4.

This module defines ``StockComparator`` and ``ComparisonResult`` to compare two
or more stocks fairly over a common overlapping date range by reusing:
- Phase 1 ``StockDataFetcher`` for Yahoo Finance retrieval
- Phase 2 ``StockDataPreprocessor``, ``StockAnalytics``, and ``TrendClassifier``
  for validation, daily/cumulative returns, volatility, and trend rules

Raw share prices are never compared as equivalent values across stocks. Instead,
each stock's closing price is percentage-normalized to a common base of ``100.0``
on the first common comparison date so relative performance can be compared fairly.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import pandas as pd

from src.data_preprocessor import StockDataPreprocessor
from src.stock_analytics import StockAnalytics
from src.stock_data_fetcher import (
    DEFAULT_DATA_DIR,
    StockDataFetcher,
    StockDataFetcherError,
)
from src.trend_classifier import TrendClassification, TrendClassifier


class StockComparisonError(StockDataFetcherError):
    """Raised when multi-stock comparison fails (e.g., a symbol download fails)."""


@dataclass(frozen=True)
class ComparisonResult:
    """Structured result containing aligned comparison data, metrics, and metadata."""

    symbols: Tuple[str, ...]
    common_start_date: date
    common_end_date: date
    common_trading_days: int
    closing_prices: pd.DataFrame
    normalized_performance: pd.DataFrame
    summary_table: pd.DataFrame
    per_stock_analytics: Dict[str, Dict[str, Any]]
    volatility_method: str
    notes: Tuple[str, ...]


class StockComparator:
    """Compare two or more stocks over a common historical period."""

    NORMALIZED_BASE: float = 100.0

    def __init__(
        self,
        short_window: int = StockAnalytics.DEFAULT_SHORT_WINDOW,
        long_window: int = StockAnalytics.DEFAULT_LONG_WINDOW,
        volatility_window: int = StockAnalytics.DEFAULT_VOLATILITY_WINDOW,
        sideways_threshold: float = TrendClassifier.DEFAULT_SIDEWAYS_THRESHOLD,
    ) -> None:
        """Initialize comparator with shared analytics and trend parameters."""
        self.short_window = short_window
        self.long_window = long_window
        self.volatility_window = volatility_window
        self.sideways_threshold = sideways_threshold

    @staticmethod
    def validate_symbols(symbols: Sequence[str]) -> List[str]:
        """Validate and deduplicate a list of at least two stock symbols."""
        if not isinstance(symbols, Sequence) or isinstance(symbols, (str, bytes)):
            raise ValueError("symbols must be a list or sequence of stock ticker strings.")

        normalized: List[str] = []
        seen = set()
        for raw_symbol in symbols:
            clean_symbol = StockDataFetcher._validate_symbol(raw_symbol)
            if clean_symbol in seen:
                raise ValueError(
                    f"Duplicate stock symbol '{clean_symbol}' provided. "
                    "Please provide distinct stocks to compare."
                )
            seen.add(clean_symbol)
            normalized.append(clean_symbol)

        if len(normalized) < 2:
            raise ValueError(
                "At least two distinct stock symbols are required for comparison."
            )
        return normalized

    @staticmethod
    def _parse_optional_date(
        value: Optional[Union[str, date, datetime]],
        field_name: str,
    ) -> Optional[date]:
        """Parse an optional comparison bound date into datetime.date."""
        if value is None:
            return None
        return StockDataFetcher._parse_date(value, field_name)

    def compare_symbols(
        self,
        symbols: Sequence[str],
        period: Optional[Union[str, int]] = "1y",
        start_date: Optional[Union[str, date, datetime]] = None,
        end_date: Optional[Union[str, date, datetime]] = None,
        data_dir: Union[str, Path] = DEFAULT_DATA_DIR,
    ) -> ComparisonResult:
        """Fetch live Yahoo Finance data for each symbol and compare them.

        If any stock download fails or returns empty data, raises
        ``StockComparisonError`` naming the exact failed stock(s) rather than
        silently omitting any symbol.
        """
        clean_symbols = self.validate_symbols(symbols)

        fetched_frames: Dict[str, pd.DataFrame] = {}
        failures: List[str] = []

        for symbol in clean_symbols:
            try:
                fetcher = StockDataFetcher(
                    symbol=symbol,
                    period=period,
                    start_date=start_date,
                    end_date=end_date,
                    data_dir=data_dir,
                )
                fetched_frames[symbol] = fetcher.fetch_data()
            except StockDataFetcherError as exc:
                failures.append(f"{symbol}: {exc}")
            except Exception as exc:
                failures.append(f"{symbol}: {exc}")

        if failures:
            raise StockComparisonError(
                "Comparison failed because data retrieval failed for: "
                + " | ".join(failures)
            )

        return self.compare_dataframes(
            fetched_frames,
            start_date=start_date,
            end_date=end_date,
        )

    def compare_dataframes(
        self,
        stock_frames: Dict[str, pd.DataFrame],
        start_date: Optional[Union[str, date, datetime]] = None,
        end_date: Optional[Union[str, date, datetime]] = None,
    ) -> ComparisonResult:
        """Compare pre-loaded or sample stock DataFrames over their common date range.

        Args:
            stock_frames: Mapping of ``symbol -> OHLCV DataFrame``. Must contain
                at least two distinct valid symbols.
            start_date: Optional lower bound for comparison (``'YYYY-MM-DD'`` or ``date``).
            end_date: Optional upper bound for comparison (``'YYYY-MM-DD'`` or ``date``).

        Returns:
            A ``ComparisonResult`` with aligned prices, normalized performance
            (base = 100), summary metrics table, and per-stock analytics.

        Raises:
            ValueError: If fewer than 2 stocks are given, inputs fail validation,
                or there is no overlapping trading date range across the stocks.
        """
        if not isinstance(stock_frames, dict) or len(stock_frames) < 2:
            raise ValueError(
                "stock_frames must be a dictionary containing at least two stocks."
            )

        clean_symbols = self.validate_symbols(list(stock_frames.keys()))
        bound_start = self._parse_optional_date(start_date, "start_date")
        bound_end = self._parse_optional_date(end_date, "end_date")
        if bound_start is not None and bound_end is not None and bound_start > bound_end:
            raise ValueError(
                f"Invalid comparison range: start_date ({bound_start}) cannot be "
                f"after end_date ({bound_end})."
            )

        # Preprocess each stock independently without mutating caller DataFrames
        preprocessed: Dict[str, pd.DataFrame] = {}
        original_ranges: Dict[str, Tuple[date, date, int]] = {}

        for raw_sym, df in stock_frames.items():
            symbol = StockDataFetcher._validate_symbol(raw_sym)
            try:
                preprocessor = StockDataPreprocessor()
                clean_df = preprocessor.preprocess(df)
            except ValueError as exc:
                raise ValueError(f"Invalid data for '{symbol}': {exc}") from exc

            preprocessed[symbol] = clean_df
            original_ranges[symbol] = (
                clean_df.index.min().date(),
                clean_df.index.max().date(),
                len(clean_df),
            )

        # Compute overlapping comparison bounds across all stocks
        common_start = max(orig[0] for orig in original_ranges.values())
        common_end = min(orig[1] for orig in original_ranges.values())

        if bound_start is not None:
            common_start = max(common_start, bound_start)
        if bound_end is not None:
            common_end = min(common_end, bound_end)

        if common_start > common_end:
            range_desc = "; ".join(
                f"{sym}: {orig[0]} to {orig[1]}"
                for sym, orig in original_ranges.items()
            )
            raise ValueError(
                "No overlapping comparison date range exists across the selected "
                f"stocks ({range_desc})."
            )

        # Slice each stock strictly to [common_start, common_end] without filling dates
        sliced_frames: Dict[str, pd.DataFrame] = {}
        for symbol in clean_symbols:
            df = preprocessed[symbol]
            mask = (df.index.date >= common_start) & (df.index.date <= common_end)
            sliced = df.loc[mask].copy()
            if sliced.empty:
                raise ValueError(
                    f"Stock '{symbol}' has no trading records inside the common "
                    f"comparison period ({common_start} to {common_end})."
                )
            sliced_frames[symbol] = sliced

        # Build aligned common-trading-date Close matrix using inner join so missing
        # trading days on one exchange are never forward-filled or fabricated.
        close_series_map = {
            symbol: sliced_frames[symbol]["Close"].rename(symbol)
            for symbol in clean_symbols
        }
        aligned_close = pd.concat(close_series_map.values(), axis=1, join="inner").sort_index()

        if aligned_close.empty:
            raise ValueError(
                "The selected stocks share zero common trading dates between "
                f"{common_start} and {common_end}."
            )

        actual_common_start = aligned_close.index.min().date()
        actual_common_end = aligned_close.index.max().date()

        # Normalize each stock's performance so first available Close in the
        # comparison period equals 100.0 (enables fair relative comparison).
        normalized_df = (aligned_close / aligned_close.iloc[0]) * self.NORMALIZED_BASE

        # Reuse Phase 2 StockAnalytics and TrendClassifier for each stock over the
        # common comparison range.
        summary_rows: List[Dict[str, Any]] = []
        per_stock_analytics: Dict[str, Dict[str, Any]] = {}
        notes: List[str] = []
        volatility_method = (
            f"{self.volatility_window}-day rolling std dev (ddof=1) of daily returns"
        )

        # Track if any stock had to be trimmed due to unequal starting/ending dates
        earliest_orig_start = min(orig[0] for orig in original_ranges.values())
        latest_orig_end = max(orig[1] for orig in original_ranges.values())
        if actual_common_start > earliest_orig_start or actual_common_end < latest_orig_end:
            details = ", ".join(
                f"{sym} ({original_ranges[sym][0]} to {original_ranges[sym][1]})"
                for sym in clean_symbols
            )
            notes.append(
                f"Stocks had different date coverage ({details}); comparison was "
                f"aligned to the common overlapping range {actual_common_start} to "
                f"{actual_common_end} ({len(aligned_close)} common trading days)."
            )

        for symbol in clean_symbols:
            # Align each stock's comparison slice to the common trading dates when computing
            # comparison-period return metrics, or run analytics on its sliced common window.
            common_slice = sliced_frames[symbol].loc[aligned_close.index].copy()
            analytics = StockAnalytics(
                common_slice,
                short_window=self.short_window,
                long_window=self.long_window,
                volatility_window=self.volatility_window,
            )
            enriched = analytics.compute_indicators()
            summary = analytics.get_summary()
            volatility_method = summary["volatility_method"]

            # Average daily return reuses Phase 2's Daily_Return column directly
            valid_daily_returns = enriched["Daily_Return"].dropna()
            avg_daily_return = (
                float(valid_daily_returns.mean())
                if not valid_daily_returns.empty
                else None
            )

            classifier = TrendClassifier(
                short_sma_col=analytics.short_sma_column,
                long_sma_col=analytics.long_sma_column,
                sideways_threshold=self.sideways_threshold,
            )
            trend: TrendClassification = classifier.classify(enriched)

            orig_start, orig_end, orig_days = original_ranges[symbol]
            was_trimmed = (orig_start < actual_common_start) or (orig_end > actual_common_end)

            start_close = float(aligned_close[symbol].iloc[0])
            latest_close = float(aligned_close[symbol].iloc[-1])
            norm_end = float(normalized_df[symbol].iloc[-1])

            summary_rows.append(
                {
                    "Symbol": symbol,
                    "Start_Date": actual_common_start,
                    "End_Date": actual_common_end,
                    "Trading_Days": len(aligned_close),
                    "Start_Close": start_close,
                    "Latest_Close": latest_close,
                    "Normalized_End": norm_end,
                    "Total_Return": summary["cumulative_return"],
                    "Avg_Daily_Return": avg_daily_return,
                    "Rolling_Volatility_20d": summary["rolling_volatility"],
                    "Annualized_Volatility": summary["annualized_volatility"],
                    "Trend": trend.label,
                    "Trend_Reason": trend.reason,
                    "Original_Start_Date": orig_start,
                    "Original_End_Date": orig_end,
                    "Original_Trading_Days": orig_days,
                    "History_Trimmed": was_trimmed,
                }
            )

            per_stock_analytics[symbol] = {
                "summary": summary,
                "avg_daily_return": avg_daily_return,
                "trend": trend,
                "normalized_end": norm_end,
                "original_range": (orig_start, orig_end, orig_days),
                "history_trimmed": was_trimmed,
                "analyzed_data": enriched,
            }

            for avail_note in summary["availability"]["notes"]:
                notes.append(f"{symbol}: {avail_note}")

        summary_table = pd.DataFrame(summary_rows)

        return ComparisonResult(
            symbols=tuple(clean_symbols),
            common_start_date=actual_common_start,
            common_end_date=actual_common_end,
            common_trading_days=len(aligned_close),
            closing_prices=aligned_close,
            normalized_performance=normalized_df,
            summary_table=summary_table,
            per_stock_analytics=per_stock_analytics,
            volatility_method=volatility_method,
            notes=tuple(notes),
        )
