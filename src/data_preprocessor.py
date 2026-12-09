"""Data preprocessing and validation module for Phase 2.

This module prepares historical daily stock DataFrames (typically returned by
``StockDataFetcher``) for downstream analytics. It validates required columns,
enforces ascending date ordering, removes duplicate dates and incomplete rows
without fabricating missing values, and ensures proper numeric data types.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Sequence, Tuple

import numpy as np
import pandas as pd


class StockDataPreprocessor:
    """Validate and clean daily OHLCV stock price DataFrames.

    Design principles:
    - Never invent or fill missing stock prices/volumes (no forward-fill,
      backfill, or zero replacement).
    - Sort records chronologically by ``Date`` in ascending order.
    - Keep only rows with valid, finite numeric values in required columns.
    """

    DEFAULT_REQUIRED_COLUMNS: Tuple[str, ...] = (
        "Open",
        "High",
        "Low",
        "Close",
        "Volume",
    )
    PRICE_COLUMNS: Tuple[str, ...] = ("Open", "High", "Low", "Close", "Adj Close")

    def __init__(
        self,
        required_columns: Sequence[str] = DEFAULT_REQUIRED_COLUMNS,
    ) -> None:
        """Initialize the preprocessor with the columns required for analysis.

        Args:
            required_columns: Column names that must exist and contain valid
                non-null numeric values after preprocessing.
        """
        if not required_columns:
            raise ValueError("required_columns cannot be empty.")
        self.required_columns: Tuple[str, ...] = tuple(required_columns)
        self.last_report: Optional[Dict[str, Any]] = None

    def preprocess(self, df: pd.DataFrame) -> pd.DataFrame:
        """Validate, clean, and sort a historical stock DataFrame.

        Args:
            df: Historical daily OHLCV DataFrame (e.g., from ``StockDataFetcher``).

        Returns:
            A cleaned ``pandas.DataFrame`` indexed by ascending timezone-naive
            ``Date`` with numeric price/volume columns and no duplicate dates or
            missing values in required columns.

        Raises:
            ValueError: If ``df`` is not a valid non-empty DataFrame, is missing
                required columns, has unparseable dates, contains non-numeric or
                non-positive prices, or has no valid rows left after cleaning.
        """
        if not isinstance(df, pd.DataFrame):
            raise ValueError(
                f"Expected a pandas DataFrame, got {type(df).__name__}."
            )

        if df.empty:
            raise ValueError("Input stock DataFrame is empty; cannot preprocess.")

        working = df.copy()
        initial_rows = len(working)

        # 1. Validate required columns exist before processing values
        missing_cols = [
            col for col in self.required_columns if col not in working.columns
        ]
        if missing_cols:
            raise ValueError(
                "Missing required column(s): "
                f"{', '.join(missing_cols)}. "
                f"Required columns are: {', '.join(self.required_columns)}."
            )

        # 2. Normalize the Date index cleanly
        working = self._normalize_date_index(working)

        # 3. Convert price and volume columns to numeric types without fabricating values
        working = self._convert_numeric_columns(working)

        # 4. Drop rows missing required OHLCV values (never impute/fabricate prices)
        before_missing_drop = len(working)
        working = working.dropna(subset=list(self.required_columns))
        missing_rows_removed = before_missing_drop - len(working)

        if working.empty:
            raise ValueError(
                "No valid stock records remain after removing rows with missing "
                "price or volume values."
            )

        # 5. Sort chronologically (oldest -> newest) before deduplicating
        working = working.sort_index(ascending=True)

        # 6. Remove duplicate dates safely, keeping the latest record per trading date
        before_dedup = len(working)
        working = working[~working.index.duplicated(keep="last")]
        duplicates_removed = before_dedup - len(working)

        # 7. Validate numeric bounds and finalize exact dtypes
        working = self._validate_numeric_bounds_and_dtypes(working)

        # 8. Order standard columns first while preserving any extra columns
        preferred_order = [
            col
            for col in ("Open", "High", "Low", "Close", "Adj Close", "Volume")
            if col in working.columns
        ]
        other_cols = [col for col in working.columns if col not in preferred_order]
        working = working[preferred_order + other_cols]

        self.last_report = {
            "initial_rows": initial_rows,
            "missing_rows_removed": missing_rows_removed,
            "duplicates_removed": duplicates_removed,
            "final_rows": len(working),
            "start_date": working.index.min().date(),
            "end_date": working.index.max().date(),
        }
        return working

    @staticmethod
    def _normalize_date_index(df: pd.DataFrame) -> pd.DataFrame:
        """Ensure the DataFrame uses a valid, timezone-naive DatetimeIndex named Date."""
        working = df.copy()

        # Support DataFrames that carry Date as a column instead of the index
        if "Date" in working.columns and not isinstance(working.index, pd.DatetimeIndex):
            working = working.set_index("Date")

        # Reject plain numeric indexes (RangeIndex / int64) when no Date column exists,
        # because pd.to_datetime() would silently convert integers to 1970 timestamps.
        if not isinstance(working.index, pd.DatetimeIndex) and pd.api.types.is_numeric_dtype(
            working.index
        ):
            raise ValueError(
                "DataFrame must have a DatetimeIndex or a 'Date' column; "
                "received a numeric index."
            )

        parsed_dates = pd.to_datetime(working.index, errors="coerce")
        if parsed_dates.isna().any():
            raise ValueError(
                "DataFrame contains invalid or missing date values in its index."
            )

        if parsed_dates.tz is not None:
            parsed_dates = parsed_dates.tz_localize(None)

        working.index = parsed_dates.normalize()
        working.index.name = "Date"
        return working

    def _convert_numeric_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Convert required and optional price/volume columns to numeric types."""
        working = df.copy()
        numeric_targets = list(
            dict.fromkeys(
                [
                    col
                    for col in (*self.required_columns, *self.PRICE_COLUMNS, "Volume")
                    if col in working.columns
                ]
            )
        )

        for col in numeric_targets:
            original_non_null = working[col].notna().sum()
            converted = pd.to_numeric(working[col], errors="coerce")
            converted_non_null = converted.notna().sum()

            # If a column had values and EVERY value failed numeric conversion,
            # reject it immediately instead of silently dropping the whole dataset.
            if original_non_null > 0 and converted_non_null == 0:
                raise ValueError(
                    f"Column '{col}' contains non-numeric values that cannot be parsed."
                )

            working[col] = converted

        return working

    def _validate_numeric_bounds_and_dtypes(self, df: pd.DataFrame) -> pd.DataFrame:
        """Verify finite positive prices, non-negative volumes, and clean dtypes."""
        working = df.copy()

        for col in self.PRICE_COLUMNS:
            if col not in working.columns:
                continue
            series = working[col].astype("float64")
            # Ignore NaNs only when column is optional (e.g. Adj Close); required columns
            # already have zero NaNs at this stage.
            non_null = series.dropna()
            if not np.isfinite(non_null).all():
                raise ValueError(f"Price column '{col}' contains infinite values.")
            if (non_null <= 0).any():
                raise ValueError(
                    f"Price column '{col}' contains non-positive values (<= 0)."
                )
            working[col] = series

        if "Volume" in working.columns:
            vol_series = working["Volume"].astype("float64")
            non_null_vol = vol_series.dropna()
            if not np.isfinite(non_null_vol).all():
                raise ValueError("Column 'Volume' contains infinite values.")
            if (non_null_vol < 0).any():
                raise ValueError("Column 'Volume' cannot contain negative values.")

            # Store Volume as int64 when all values are whole numbers with no NaNs
            if vol_series.notna().all() and np.all(np.equal(np.mod(vol_series, 1), 0)):
                working["Volume"] = vol_series.astype("int64")
            else:
                working["Volume"] = vol_series

        return working
