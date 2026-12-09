"""Unit tests for StockDataPreprocessor (Phase 2).

Uses small deterministic sample DataFrames with zero network calls.
"""

from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from src.data_preprocessor import StockDataPreprocessor


class TestStockDataPreprocessor(unittest.TestCase):
    """Test suite for StockDataPreprocessor validation and cleaning logic."""

    def setUp(self) -> None:
        self.preprocessor = StockDataPreprocessor()

    def test_valid_data_sorts_ascending_and_sets_numeric_dtypes(self) -> None:
        """Unsorted dates and numeric string columns should clean and sort ascending."""
        raw = pd.DataFrame(
            {
                "Date": ["2025-01-03", "2025-01-01", "2025-01-02"],
                "Open": ["102.0", "100.0", "101.0"],
                "High": [105, 102, 103],
                "Low": [99, 98, 100],
                "Close": ["104.5", "101.0", "102.5"],
                "Volume": ["1500", "1000", "1200"],
            }
        )

        cleaned = self.preprocessor.preprocess(raw)

        self.assertIsInstance(cleaned.index, pd.DatetimeIndex)
        self.assertEqual(cleaned.index.name, "Date")
        self.assertTrue(cleaned.index.is_monotonic_increasing)
        self.assertListEqual(
            [d.strftime("%Y-%m-%d") for d in cleaned.index],
            ["2025-01-01", "2025-01-02", "2025-01-03"],
        )
        self.assertEqual(cleaned["Close"].dtype, np.dtype("float64"))
        self.assertEqual(cleaned["Volume"].dtype, np.dtype("int64"))
        self.assertEqual(self.preprocessor.last_report["final_rows"], 3)
        self.assertEqual(self.preprocessor.last_report["duplicates_removed"], 0)
        self.assertEqual(self.preprocessor.last_report["missing_rows_removed"], 0)

    def test_missing_values_are_dropped_not_fabricated(self) -> None:
        """Rows with missing price/volume values must be dropped, never filled."""
        dates = pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-06"])
        raw = pd.DataFrame(
            {
                "Open": [100.0, 102.0, 103.0, 104.0],
                "High": [105.0, 106.0, 107.0, 108.0],
                "Low": [99.0, 100.0, 101.0, 102.0],
                "Close": [101.0, np.nan, 105.0, 106.0],
                "Volume": [1000, 1100, np.nan, 1300],
            },
            index=dates,
        )

        cleaned = self.preprocessor.preprocess(raw)

        # Dates 2025-01-02 (missing Close) and 2025-01-03 (missing Volume) must be dropped
        self.assertEqual(len(cleaned), 2)
        self.assertListEqual(
            [d.strftime("%Y-%m-%d") for d in cleaned.index],
            ["2025-01-01", "2025-01-06"],
        )
        self.assertEqual(self.preprocessor.last_report["missing_rows_removed"], 2)

    def test_duplicate_dates_keep_latest_record_and_report_count(self) -> None:
        """Duplicate dates should be deduplicated cleanly keeping the latest entry."""
        dates = pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-02", "2025-01-03"])
        raw = pd.DataFrame(
            {
                "Open": [100.0, 101.0, 101.5, 103.0],
                "High": [102.0, 103.0, 104.0, 105.0],
                "Low": [99.0, 100.0, 100.5, 102.0],
                "Close": [101.0, 102.0, 103.5, 104.0],
                "Volume": [1000, 1200, 1500, 1600],
            },
            index=dates,
        )

        cleaned = self.preprocessor.preprocess(raw)

        self.assertEqual(len(cleaned), 3)
        self.assertFalse(cleaned.index.has_duplicates)
        self.assertEqual(cleaned.loc[pd.Timestamp("2025-01-02"), "Close"], 103.5)
        self.assertEqual(self.preprocessor.last_report["duplicates_removed"], 1)

    def test_empty_and_invalid_inputs_raise_value_error(self) -> None:
        """Empty DataFrames, invalid columns, bad types, and non-positive prices raise ValueError."""
        # Non-DataFrame
        with self.assertRaises(ValueError):
            self.preprocessor.preprocess(None)  # type: ignore[arg-type]

        # Empty DataFrame
        with self.assertRaises(ValueError):
            self.preprocessor.preprocess(pd.DataFrame())

        # Missing required columns (no Volume / High / Low)
        dates = pd.to_datetime(["2025-01-01", "2025-01-02"])
        missing_col_df = pd.DataFrame({"Close": [100.0, 102.0]}, index=dates)
        with self.assertRaises(ValueError) as ctx:
            self.preprocessor.preprocess(missing_col_df)
        self.assertIn("Missing required column", str(ctx.exception))

        # Numeric RangeIndex without Date column
        numeric_idx_df = pd.DataFrame(
            {
                "Open": [100.0, 101.0],
                "High": [102.0, 103.0],
                "Low": [99.0, 100.0],
                "Close": [101.0, 102.0],
                "Volume": [1000, 1100],
            }
        )
        with self.assertRaises(ValueError):
            self.preprocessor.preprocess(numeric_idx_df)

        # Completely non-numeric price column
        bad_numeric_df = pd.DataFrame(
            {
                "Open": ["bad", "text"],
                "High": [102.0, 103.0],
                "Low": [99.0, 100.0],
                "Close": [101.0, 102.0],
                "Volume": [1000, 1100],
            },
            index=dates,
        )
        with self.assertRaises(ValueError):
            self.preprocessor.preprocess(bad_numeric_df)

        # Non-positive Close price
        zero_price_df = pd.DataFrame(
            {
                "Open": [100.0, 101.0],
                "High": [102.0, 103.0],
                "Low": [99.0, 100.0],
                "Close": [101.0, 0.0],
                "Volume": [1000, 1100],
            },
            index=dates,
        )
        with self.assertRaises(ValueError):
            self.preprocessor.preprocess(zero_price_df)

        # All rows missing values -> empty after cleaning
        all_nan_df = pd.DataFrame(
            {
                "Open": [np.nan, np.nan],
                "High": [102.0, 103.0],
                "Low": [99.0, 100.0],
                "Close": [101.0, 102.0],
                "Volume": [1000, 1100],
            },
            index=dates,
        )
        with self.assertRaises(ValueError):
            self.preprocessor.preprocess(all_nan_df)


if __name__ == "__main__":
    unittest.main()
