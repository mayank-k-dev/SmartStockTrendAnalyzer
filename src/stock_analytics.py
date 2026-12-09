"""Core stock analytics module for Phase 2.

This module defines ``StockAnalytics``, which computes explainable technical and
return indicators on preprocessed daily stock DataFrames:
- Daily percentage returns (stored as decimal fractions, e.g. 0.015 = +1.5%)
- Cumulative return over the selected historical period
- 20-day and 50-day Simple Moving Averages (SMA-20, SMA-50)
- Rolling volatility (sample standard deviation of daily returns over a
  configurable window, defaulting to 20 trading days) and annualized volatility
  (scaled by sqrt(252) trading days/year)
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from src.data_preprocessor import StockDataPreprocessor


class StockAnalytics:
    """Compute core return, moving-average, and volatility indicators.

    Rolling volatility method:
        Uses the rolling sample standard deviation (``ddof=1``) of daily
        percentage returns over a trailing window of ``volatility_window``
        trading days (default: ``20`` trading days, roughly one trading month).
        Annualized volatility scales the daily volatility by ``sqrt(252)``.
    """

    DEFAULT_SHORT_WINDOW: int = 20
    DEFAULT_LONG_WINDOW: int = 50
    DEFAULT_VOLATILITY_WINDOW: int = 20
    TRADING_DAYS_PER_YEAR: int = 252

    def __init__(
        self,
        df: pd.DataFrame,
        short_window: int = DEFAULT_SHORT_WINDOW,
        long_window: int = DEFAULT_LONG_WINDOW,
        volatility_window: int = DEFAULT_VOLATILITY_WINDOW,
        preprocessor: Optional[StockDataPreprocessor] = None,
    ) -> None:
        """Initialize StockAnalytics with a stock DataFrame and indicator windows.

        Args:
            df: Historical daily OHLCV DataFrame (raw or already preprocessed).
            short_window: Rolling window for short-term SMA (default ``20``).
            long_window: Rolling window for long-term SMA (default ``50``).
            volatility_window: Rolling window for daily return std dev (default ``20``).
            preprocessor: Optional custom ``StockDataPreprocessor`` instance.

        Raises:
            ValueError: If window parameters are invalid or ``df`` fails
                preprocessing/validation.
        """
        if short_window < 1 or long_window < 1:
            raise ValueError("Moving average windows must be positive integers (>= 1).")
        if short_window >= long_window:
            raise ValueError(
                f"short_window ({short_window}) must be smaller than "
                f"long_window ({long_window})."
            )
        if volatility_window < 2:
            raise ValueError(
                "volatility_window must be at least 2 to compute sample standard deviation."
            )

        self.short_window = short_window
        self.long_window = long_window
        self.volatility_window = volatility_window

        self._preprocessor = preprocessor or StockDataPreprocessor()
        self.data: pd.DataFrame = self._preprocessor.preprocess(df)
        self.preprocessing_report: Optional[Dict[str, Any]] = self._preprocessor.last_report
        self.analyzed_data: Optional[pd.DataFrame] = None

    @property
    def short_sma_column(self) -> str:
        """Column name for the short-window simple moving average."""
        return f"SMA_{self.short_window}"

    @property
    def long_sma_column(self) -> str:
        """Column name for the long-window simple moving average."""
        return f"SMA_{self.long_window}"

    def compute_indicators(self) -> pd.DataFrame:
        """Calculate returns, moving averages, and rolling volatility columns.

        Insufficient historical rows leave the corresponding indicator values as
        ``NaN`` rather than using shortened partial windows, so unavailable
        indicators are never misrepresented.

        Returns:
            Copy of the preprocessed ``DataFrame`` enriched with analytics columns.
        """
        df = self.data.copy()
        close = df["Close"]

        # 1. Daily percentage return: (Close_t - Close_{t-1}) / Close_{t-1}
        # First row is NaN because there is no prior trading day.
        df["Daily_Return"] = close.pct_change()

        # 2. Cumulative return from the start of the selected period:
        # Mathematically equivalent to (1 + Daily_Return.fillna(0)).cumprod() - 1
        df["Cumulative_Return"] = (close / close.iloc[0]) - 1.0

        # 3. Simple Moving Averages (require full window via min_periods=window)
        df[self.short_sma_column] = close.rolling(
            window=self.short_window,
            min_periods=self.short_window,
        ).mean()

        df[self.long_sma_column] = close.rolling(
            window=self.long_window,
            min_periods=self.long_window,
        ).mean()

        # 4. Rolling volatility: sample std dev (ddof=1) of daily returns over window.
        # Because Daily_Return has NaN on row 0, at least (volatility_window + 1)
        # price rows are needed for the first valid rolling volatility reading.
        df["Rolling_Volatility"] = df["Daily_Return"].rolling(
            window=self.volatility_window,
            min_periods=self.volatility_window,
        ).std(ddof=1)

        # Annualize daily volatility using 252 trading days per year
        df["Annualized_Volatility"] = df["Rolling_Volatility"] * np.sqrt(
            self.TRADING_DAYS_PER_YEAR
        )

        self.analyzed_data = df
        return df.copy()

    def get_summary(self) -> Dict[str, Any]:
        """Return the latest computed metrics and indicator availability notes."""
        enriched = (
            self.analyzed_data
            if self.analyzed_data is not None
            else self.compute_indicators()
        )
        latest = enriched.iloc[-1]
        total_rows = len(enriched)

        def _optional_float(value: Any) -> Optional[float]:
            return float(value) if pd.notna(value) else None

        sma_short = _optional_float(latest[self.short_sma_column])
        sma_long = _optional_float(latest[self.long_sma_column])
        daily_return = _optional_float(latest["Daily_Return"])
        rolling_vol = _optional_float(latest["Rolling_Volatility"])
        annualized_vol = _optional_float(latest["Annualized_Volatility"])

        # A single row has no multi-day span over which to measure period return
        cumulative_return = (
            float(latest["Cumulative_Return"]) if total_rows >= 2 else None
        )

        notes: List[str] = []
        if total_rows < 2:
            notes.append(
                f"Daily and cumulative returns require at least 2 trading days "
                f"(available: {total_rows})."
            )
        if sma_short is None:
            notes.append(
                f"{self.short_sma_column} requires {self.short_window} trading days "
                f"(available: {total_rows})."
            )
        if sma_long is None:
            notes.append(
                f"{self.long_sma_column} requires {self.long_window} trading days "
                f"(available: {total_rows})."
            )
        if rolling_vol is None:
            needed_rows = self.volatility_window + 1
            notes.append(
                f"{self.volatility_window}-day rolling volatility requires at least "
                f"{needed_rows} trading days / {self.volatility_window} daily returns "
                f"(available: {total_rows})."
            )

        return {
            "start_date": enriched.index.min().date(),
            "end_date": enriched.index.max().date(),
            "total_trading_days": total_rows,
            "latest_close": float(latest["Close"]),
            "latest_daily_return": daily_return,
            "cumulative_return": cumulative_return,
            "sma_20": sma_short,
            "sma_50": sma_long,
            "short_sma_column": self.short_sma_column,
            "long_sma_column": self.long_sma_column,
            "rolling_volatility": rolling_vol,
            "annualized_volatility": annualized_vol,
            "volatility_window": self.volatility_window,
            "volatility_method": (
                f"{self.volatility_window}-day rolling std dev (ddof=1) of daily returns"
            ),
            "availability": {
                "has_daily_return": daily_return is not None,
                "has_cumulative_return": cumulative_return is not None,
                "has_sma_20": sma_short is not None,
                "has_sma_50": sma_long is not None,
                "has_volatility": rolling_vol is not None,
                "notes": notes,
            },
        }
