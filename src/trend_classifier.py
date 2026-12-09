"""Rule-based, explainable trend classification module for Phase 2.

This module classifies a stock's recent market trend into ``Uptrend``,
``Downtrend``, ``Sideways``, or ``Insufficient Data`` using simple, transparent
moving-average crossover and price-position rules (no machine learning or price
prediction).

Exact classification rule (default ``sideways_threshold = 0.01``, i.e. 1.0%):
1. Check whether both ``SMA_20`` and ``SMA_50`` are available on the latest
   trading day. If either is missing (e.g., fewer than 50 trading days), return
   ``"Insufficient Data"``.
2. Compute the relative spread between the short and long moving averages:
   ``sma_spread_pct = (SMA_20 - SMA_50) / SMA_50``.
3. Classify:
   - **Uptrend**: ``Close > SMA_20`` AND ``sma_spread_pct >= +0.01``
     (SMA-20 is at least 1.0% above SMA-50, and latest price confirms momentum
     above SMA-20).
   - **Downtrend**: ``Close < SMA_20`` AND ``sma_spread_pct <= -0.01``
     (SMA-20 is at least 1.0% below SMA-50, and latest price confirms weakness
     below SMA-20).
   - **Sideways**: All other cases — either ``|sma_spread_pct| < 0.01``
     (moving averages are within +-1.0% of each other, indicating flat /
     range-bound action) or price and moving averages conflict (mixed /
     consolidation phase).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any, Dict, Optional

import pandas as pd


@dataclass(frozen=True)
class TrendClassification:
    """Structured, explainable output returned by ``TrendClassifier``."""

    label: str
    reason: str
    as_of_date: date
    latest_close: float
    sma_20: Optional[float]
    sma_50: Optional[float]
    sma_spread_pct: Optional[float]
    sideways_threshold: float

    def to_dict(self) -> Dict[str, Any]:
        """Convert the trend result into a plain dictionary."""
        return asdict(self)


class TrendClassifier:
    """Classify recent stock price trends using explainable SMA crossover rules."""

    DEFAULT_SIDEWAYS_THRESHOLD: float = 0.01  # 1.0% deadband between SMA-20 and SMA-50

    def __init__(
        self,
        short_sma_col: str = "SMA_20",
        long_sma_col: str = "SMA_50",
        sideways_threshold: float = DEFAULT_SIDEWAYS_THRESHOLD,
    ) -> None:
        """Initialize the rule-based trend classifier.

        Args:
            short_sma_col: Column name for short-term moving average (default ``SMA_20``).
            long_sma_col: Column name for long-term moving average (default ``SMA_50``).
            sideways_threshold: Minimum relative gap ``|SMA_20 - SMA_50| / SMA_50``
                required to call an Uptrend or Downtrend (default ``0.01`` = 1.0%).

        Raises:
            ValueError: If ``sideways_threshold`` is negative.
        """
        if sideways_threshold < 0:
            raise ValueError("sideways_threshold must be non-negative (>= 0.0).")

        self.short_sma_col = short_sma_col
        self.long_sma_col = long_sma_col
        self.sideways_threshold = float(sideways_threshold)

    @classmethod
    def describe_rule(cls, sideways_threshold: float = DEFAULT_SIDEWAYS_THRESHOLD) -> str:
        """Return a human-readable summary of the classification rule and thresholds."""
        pct = sideways_threshold * 100
        return (
            f"Uptrend if Close > SMA_20 and (SMA_20 - SMA_50)/SMA_50 >= +{pct:.1f}%; "
            f"Downtrend if Close < SMA_20 and (SMA_20 - SMA_50)/SMA_50 <= -{pct:.1f}%; "
            f"Sideways if within +-{pct:.1f}% band or price/SMA signals are mixed; "
            f"Insufficient Data if SMA_20 or SMA_50 is unavailable."
        )

    def classify(self, analyzed_df: pd.DataFrame) -> TrendClassification:
        """Classify the latest market trend from an analytics DataFrame.

        Args:
            analyzed_df: DataFrame produced by ``StockAnalytics.compute_indicators()``.

        Returns:
            A ``TrendClassification`` instance with label, plain-English reason,
            and the exact indicator values evaluated.

        Raises:
            ValueError: If ``analyzed_df`` is invalid, empty, or missing required
                columns (``Close``, ``short_sma_col``, ``long_sma_col``).
        """
        if not isinstance(analyzed_df, pd.DataFrame) or analyzed_df.empty:
            raise ValueError("analyzed_df must be a non-empty pandas DataFrame.")

        required = ("Close", self.short_sma_col, self.long_sma_col)
        missing = [col for col in required if col not in analyzed_df.columns]
        if missing:
            raise ValueError(
                f"Missing required column(s) for trend classification: {', '.join(missing)}."
            )

        latest = analyzed_df.iloc[-1]
        as_of = pd.Timestamp(analyzed_df.index[-1]).date()
        close_val = float(latest["Close"])

        short_raw = latest[self.short_sma_col]
        long_raw = latest[self.long_sma_col]

        # Do not guess a trend when moving averages lack enough historical rows
        if pd.isna(short_raw) or pd.isna(long_raw):
            return TrendClassification(
                label="Insufficient Data",
                reason=(
                    f"Cannot classify trend as of {as_of}: both {self.short_sma_col} "
                    f"and {self.long_sma_col} are required, but only "
                    f"{len(analyzed_df)} trading day(s) are available."
                ),
                as_of_date=as_of,
                latest_close=close_val,
                sma_20=float(short_raw) if pd.notna(short_raw) else None,
                sma_50=float(long_raw) if pd.notna(long_raw) else None,
                sma_spread_pct=None,
                sideways_threshold=self.sideways_threshold,
            )

        sma_20 = float(short_raw)
        sma_50 = float(long_raw)
        sma_spread_pct = (sma_20 - sma_50) / sma_50
        threshold_pct = self.sideways_threshold * 100
        spread_pct_display = sma_spread_pct * 100

        # Rule 1: Confirmed Uptrend
        if close_val > sma_20 and sma_spread_pct >= self.sideways_threshold:
            return TrendClassification(
                label="Uptrend",
                reason=(
                    f"Latest Close ({close_val:.2f}) is above {self.short_sma_col} "
                    f"({sma_20:.2f}), and {self.short_sma_col} is {spread_pct_display:+.2f}% "
                    f"above {self.long_sma_col} ({sma_50:.2f}), exceeding the "
                    f"+{threshold_pct:.1f}% threshold."
                ),
                as_of_date=as_of,
                latest_close=close_val,
                sma_20=sma_20,
                sma_50=sma_50,
                sma_spread_pct=sma_spread_pct,
                sideways_threshold=self.sideways_threshold,
            )

        # Rule 2: Confirmed Downtrend
        if close_val < sma_20 and sma_spread_pct <= -self.sideways_threshold:
            return TrendClassification(
                label="Downtrend",
                reason=(
                    f"Latest Close ({close_val:.2f}) is below {self.short_sma_col} "
                    f"({sma_20:.2f}), and {self.short_sma_col} is {spread_pct_display:+.2f}% "
                    f"below {self.long_sma_col} ({sma_50:.2f}), breaching the "
                    f"-{threshold_pct:.1f}% threshold."
                ),
                as_of_date=as_of,
                latest_close=close_val,
                sma_20=sma_20,
                sma_50=sma_50,
                sma_spread_pct=sma_spread_pct,
                sideways_threshold=self.sideways_threshold,
            )

        # Rule 3: Sideways (flat spread within threshold OR mixed price/SMA signal)
        if abs(sma_spread_pct) < self.sideways_threshold:
            detail = (
                f"{self.short_sma_col} ({sma_20:.2f}) and {self.long_sma_col} "
                f"({sma_50:.2f}) differ by only {spread_pct_display:+.2f}%, which is "
                f"inside the +-{threshold_pct:.1f}% sideways band."
            )
        else:
            detail = (
                f"Moving averages show a {spread_pct_display:+.2f}% spread "
                f"({self.short_sma_col}={sma_20:.2f} vs {self.long_sma_col}={sma_50:.2f}), "
                f"but Close ({close_val:.2f}) does not confirm the same direction "
                "(mixed/consolidation signal)."
            )

        return TrendClassification(
            label="Sideways",
            reason=detail,
            as_of_date=as_of,
            latest_close=close_val,
            sma_20=sma_20,
            sma_50=sma_50,
            sma_spread_pct=sma_spread_pct,
            sideways_threshold=self.sideways_threshold,
        )
