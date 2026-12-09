"""Unit tests for StockStorage (SQLite persistence and CSV export) in Phase 6.

All tests use isolated temporary directories and temporary SQLite databases so
they never depend on internet connectivity or touch real workspace datasets.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
import tempfile
import unittest

import pandas as pd

from src.portfolio_simulator import PortfolioSimulator
from src.stock_analytics import StockAnalytics
from src.stock_comparator import StockComparator
from src.storage import (
    DuplicateRecordError,
    RecordNotFoundError,
    StockStorage,
    StorageError,
)
from src.trend_classifier import TrendClassifier


def _make_sample_df(
    start: str = "2025-01-01",
    num_days: int = 10,
    base_close: float = 100.0,
    tz: str | None = None,
) -> pd.DataFrame:
    """Create a deterministic daily OHLCV DataFrame."""
    dates = pd.bdate_range(start=start, periods=num_days, name="Date")
    if tz:
        dates = dates.tz_localize(tz)
    closes = [base_close + i * 2.0 for i in range(num_days)]
    return pd.DataFrame(
        {
            "Open": [c - 1.0 for c in closes],
            "High": [c + 2.0 for c in closes],
            "Low": [c - 2.0 for c in closes],
            "Close": closes,
            "Volume": [500_000 + i * 1_000 for i in range(num_days)],
        },
        index=dates,
    )


class TestStockStorage(unittest.TestCase):
    """Test suite for SQLite table initialization, CRUD, duplicates, and CSV export."""

    def test_database_initialization_creates_expected_tables(self) -> None:
        """Initializing StockStorage creates all four required SQLite tables."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "test.db"
            storage = StockStorage(db_path)

            self.assertTrue(db_path.exists())
            self.assertSetEqual(
                set(storage.list_tables()),
                {
                    "stock_prices",
                    "analysis_results",
                    "comparison_results",
                    "portfolio_simulations",
                },
            )

    def test_save_load_stock_data_and_immutability(self) -> None:
        """Stock prices save cleanly, retrieve by date range, and never mutate inputs."""
        unsorted_tz_df = _make_sample_df(
            start="2025-01-01", num_days=12, base_close=1200.0, tz="Asia/Kolkata"
        ).iloc[::-1]
        snapshot = unsorted_tz_df.copy(deep=True)

        with tempfile.TemporaryDirectory() as tmp_dir:
            storage = StockStorage(Path(tmp_dir) / "stocks.db")
            counts = storage.save_stock_data(
                "reliance.ns", unsorted_tz_df, data_source="Deterministic sample"
            )
            self.assertEqual(counts, {"inserted": 12, "skipped": 0, "updated": 0})
            pd.testing.assert_frame_equal(unsorted_tz_df, snapshot)

            loaded_all = storage.load_stock_data("RELIANCE.NS")
            self.assertEqual(len(loaded_all), 12)
            self.assertTrue(loaded_all.index.is_monotonic_increasing)
            self.assertAlmostEqual(float(loaded_all["Close"].iloc[0]), 1200.0)

            # Date-range filtered retrieval
            filtered = storage.load_stock_data(
                "RELIANCE.NS", start_date="2025-01-06", end_date="2025-01-10"
            )
            self.assertGreaterEqual(filtered.index.min().date(), date(2025, 1, 6))
            self.assertLessEqual(filtered.index.max().date(), date(2025, 1, 10))

            # Saved stock catalog summary
            catalog = storage.list_saved_stocks()
            self.assertEqual(len(catalog), 1)
            self.assertEqual(catalog[0]["symbol"], "RELIANCE.NS")
            self.assertEqual(catalog[0]["record_count"], 12)

    def test_duplicate_record_policies_skip_replace_and_error(self) -> None:
        """Duplicate (symbol, date) saves follow explicit skip/replace/error rules."""
        df_initial = _make_sample_df(start="2025-01-01", num_days=5, base_close=100.0)
        df_overlap = _make_sample_df(start="2025-01-03", num_days=5, base_close=999.0)

        with tempfile.TemporaryDirectory() as tmp_dir:
            storage = StockStorage(Path(tmp_dir) / "dup.db")
            storage.save_stock_data("TCS.NS", df_initial, data_source="Initial")

            # Default 'skip' preserves existing overlapping dates and inserts only new dates
            skip_counts = storage.save_stock_data("TCS.NS", df_overlap, on_duplicate="skip")
            self.assertEqual(skip_counts["skipped"], 3)
            self.assertEqual(skip_counts["inserted"], 2)
            self.assertEqual(skip_counts["updated"], 0)
            loaded_after_skip = storage.load_stock_data("TCS.NS")
            self.assertEqual(len(loaded_after_skip), 7)
            # Original overlapping row (2025-01-03) stays at 104.0 rather than 999.0
            self.assertAlmostEqual(
                float(loaded_after_skip.loc[pd.Timestamp("2025-01-03"), "Close"]), 104.0
            )

            # 'error' rejects overlap explicitly
            with self.assertRaises(DuplicateRecordError):
                storage.save_stock_data("TCS.NS", df_overlap, on_duplicate="error")

            # 'replace' explicitly updates overlapping rows
            replace_counts = storage.save_stock_data(
                "TCS.NS", df_overlap, data_source="Updated", on_duplicate="replace"
            )
            self.assertEqual(replace_counts["updated"], 5)
            loaded_after_replace = storage.load_stock_data("TCS.NS")
            self.assertAlmostEqual(
                float(loaded_after_replace.loc[pd.Timestamp("2025-01-03"), "Close"]), 999.0
            )

    def test_save_and_retrieve_analysis_comparison_and_portfolio_results(self) -> None:
        """Phase 2 analysis, Phase 4 comparison, and Phase 5 portfolio results persist cleanly."""
        df_a = _make_sample_df(start="2025-01-01", num_days=55, base_close=100.0)
        df_b = _make_sample_df(start="2025-01-01", num_days=55, base_close=200.0)

        analytics = StockAnalytics(df_a)
        enriched = analytics.compute_indicators()
        summary = analytics.get_summary()
        trend = TrendClassifier().classify(enriched)

        comparison = StockComparator().compare_dataframes(
            {"RELIANCE.NS": df_a, "TCS.NS": df_b}
        )
        portfolio = PortfolioSimulator().simulate_dataframes(
            allocations={"RELIANCE.NS": 60.0, "TCS.NS": 40.0},
            initial_investment=100_000.0,
            stock_frames={"RELIANCE.NS": df_a, "TCS.NS": df_b},
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            storage = StockStorage(Path(tmp_dir) / "results.db")

            analysis_id = storage.save_analysis_result(
                "RELIANCE.NS", summary, trend_result=trend, data_source="Sample"
            )
            comp_id = storage.save_comparison_result(
                comparison, data_sources={"RELIANCE.NS": "Sample", "TCS.NS": "Sample"}
            )
            port_id = storage.save_portfolio_simulation(
                portfolio, data_sources={"RELIANCE.NS": "Sample", "TCS.NS": "Sample"}
            )

            self.assertGreaterEqual(analysis_id, 1)
            self.assertGreaterEqual(comp_id, 1)
            self.assertGreaterEqual(port_id, 1)

            saved_analyses = storage.get_analysis_results(symbol="RELIANCE.NS")
            self.assertEqual(len(saved_analyses), 1)
            self.assertEqual(saved_analyses[0]["trend_label"], trend.label)

            saved_comps = storage.get_comparison_results()
            self.assertEqual(len(saved_comps), 1)
            self.assertEqual(saved_comps[0]["symbols"], ["RELIANCE.NS", "TCS.NS"])

            saved_ports = storage.get_portfolio_simulations()
            self.assertEqual(len(saved_ports), 1)
            self.assertAlmostEqual(saved_ports[0]["final_value"], portfolio.final_value)
            self.assertEqual(
                saved_ports[0]["allocations_pct"],
                {"RELIANCE.NS": 60.0, "TCS.NS": 40.0},
            )

    def test_csv_export_and_overwrite_protection(self) -> None:
        """Exporting stored stock data to CSV works and blocks accidental overwrite."""
        df = _make_sample_df(start="2025-01-01", num_days=5, base_close=150.0)
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            storage = StockStorage(tmp / "export.db")
            storage.save_stock_data("INFY.NS", df, data_source="Sample")

            csv_out = tmp / "exports" / "infy.csv"
            written = storage.export_stock_data_to_csv("INFY.NS", csv_out)
            self.assertTrue(written.exists())

            read_back = pd.read_csv(written, index_col="Date", parse_dates=True)
            self.assertEqual(len(read_back), 5)

            with self.assertRaises(FileExistsError):
                storage.export_stock_data_to_csv("INFY.NS", csv_out, overwrite=False)

            storage.export_stock_data_to_csv("INFY.NS", csv_out, overwrite=True)

    def test_invalid_inputs_and_database_errors(self) -> None:
        """Invalid symbols, missing records, :memory:, and corrupt DB raise clean errors."""
        with self.assertRaises(ValueError):
            StockStorage("")
        with self.assertRaises(ValueError):
            StockStorage(":memory:")

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            storage = StockStorage(tmp / "errors.db")

            with self.assertRaises(RecordNotFoundError):
                storage.load_stock_data("NONEXISTENT.NS")

            with self.assertRaises(ValueError):
                storage.load_stock_data(
                    "RELIANCE.NS", start_date="2025-05-01", end_date="2025-01-01"
                )

            with self.assertRaises(ValueError):
                storage.save_stock_data(
                    "RELIANCE.NS",
                    _make_sample_df(num_days=3),
                    on_duplicate="invalid_mode",
                )

            with self.assertRaises(ValueError):
                storage.export_dataframe_to_csv(pd.DataFrame(), tmp / "empty.csv")

            # Corrupt non-SQLite file must raise StorageError cleanly
            corrupt_path = tmp / "corrupt.db"
            corrupt_path.write_text("NOT A SQLITE FILE", encoding="utf-8")
            with self.assertRaises(StorageError):
                StockStorage(corrupt_path)


if __name__ == "__main__":
    unittest.main()
