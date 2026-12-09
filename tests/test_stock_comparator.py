"""Unit tests for StockComparator and comparison visualization (Phase 4).

All tests use deterministic sample DataFrames, mocked Yahoo Finance calls, and
temporary directories so the suite runs offline without network connectivity.
"""

from __future__ import annotations

from contextlib import redirect_stdout
from datetime import date
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from matplotlib.figure import Figure
import pandas as pd

import app
from src.stock_analytics import StockAnalytics
from src.stock_comparator import (
    ComparisonResult,
    StockComparator,
    StockComparisonError,
)
from src.visualizer import StockVisualizer


def _make_stock_df(
    start: str,
    closes: list[float],
    tz: str | None = None,
) -> pd.DataFrame:
    """Create a deterministic daily OHLCV DataFrame from closing prices."""
    dates = pd.bdate_range(start=start, periods=len(closes), name="Date")
    if tz:
        dates = dates.tz_localize(tz)
    return pd.DataFrame(
        {
            "Open": [c - 1.0 for c in closes],
            "High": [c + 2.0 for c in closes],
            "Low": [c - 2.0 for c in closes],
            "Close": closes,
            "Volume": [500_000 + i * 5_000 for i in range(len(closes))],
        },
        index=dates,
    )


class TestStockComparator(unittest.TestCase):
    """Test suite for multi-stock comparison, normalization, alignment, and errors."""

    def setUp(self) -> None:
        self.comparator = StockComparator()
        self.visualizer = StockVisualizer()

    def test_compare_three_stocks_and_normalized_performance(self) -> None:
        """Compare 3 stocks with vastly different price levels via Base-100 normalization."""
        # Stock A: 200 -> 260 (+30%), Stock B: 4000 -> 4400 (+10%), Stock C: 1000 -> 850 (-15%)
        n_days = 60
        closes_a = [200.0 + i * (60.0 / (n_days - 1)) for i in range(n_days)]
        closes_b = [4000.0 + i * (400.0 / (n_days - 1)) for i in range(n_days)]
        closes_c = [1000.0 - i * (150.0 / (n_days - 1)) for i in range(n_days)]

        frames = {
            "STOCKA.NS": _make_stock_df("2025-01-01", closes_a),
            "STOCKB.NS": _make_stock_df("2025-01-01", closes_b),
            "STOCKC.NS": _make_stock_df("2025-01-01", closes_c),
        }

        result = self.comparator.compare_dataframes(frames)

        self.assertIsInstance(result, ComparisonResult)
        self.assertEqual(result.symbols, ("STOCKA.NS", "STOCKB.NS", "STOCKC.NS"))
        self.assertEqual(result.common_trading_days, n_days)

        # Normalized performance must start at exactly 100.0 for every stock
        norm = result.normalized_performance
        for sym in result.symbols:
            self.assertAlmostEqual(norm[sym].iloc[0], 100.0, places=10)

        self.assertAlmostEqual(norm["STOCKA.NS"].iloc[-1], 130.0, places=8)
        self.assertAlmostEqual(norm["STOCKB.NS"].iloc[-1], 110.0, places=8)
        self.assertAlmostEqual(norm["STOCKC.NS"].iloc[-1], 85.0, places=8)

        # Check summary table values match Phase 2 analytics
        table = result.summary_table.set_index("Symbol")
        self.assertAlmostEqual(table.loc["STOCKA.NS", "Total_Return"], 0.30, places=8)
        self.assertAlmostEqual(table.loc["STOCKB.NS", "Total_Return"], 0.10, places=8)
        self.assertAlmostEqual(table.loc["STOCKC.NS", "Total_Return"], -0.15, places=8)
        self.assertEqual(table.loc["STOCKA.NS", "Trend"], "Uptrend")
        self.assertEqual(table.loc["STOCKC.NS", "Trend"], "Downtrend")

        # Verify Avg_Daily_Return matches Phase 2 Daily_Return mean
        expected_avg_a = (
            StockAnalytics(frames["STOCKA.NS"])
            .compute_indicators()["Daily_Return"]
            .dropna()
            .mean()
        )
        self.assertAlmostEqual(
            table.loc["STOCKA.NS", "Avg_Daily_Return"], expected_avg_a, places=10
        )
        self.assertIn("20-day rolling std dev", result.volatility_method)

    def test_unequal_starting_dates_align_without_fabricating_prices(self) -> None:
        """Stocks with different start/end dates or missing days align cleanly to overlap."""
        # STOCKA has 70 days starting 2025-01-01; STOCKB starts later on 2025-02-03 (47 days)
        dates_a = pd.bdate_range(start="2025-01-01", periods=70, name="Date")
        df_a = pd.DataFrame(
            {
                "Open": [100.0 + i for i in range(70)],
                "High": [102.0 + i for i in range(70)],
                "Low": [98.0 + i for i in range(70)],
                "Close": [100.0 + i * 2.0 for i in range(70)],
                "Volume": [1_000_000] * 70,
            },
            index=dates_a,
        )

        # Start STOCKB later and also drop one middle date to verify inner alignment
        df_b_full = _make_stock_df("2025-02-03", [500.0 + i * 5.0 for i in range(55)])
        dropped_mid_date = df_b_full.index[5]
        df_b = df_b_full.drop(index=dropped_mid_date)

        result = self.comparator.compare_dataframes({"STOCKA.NS": df_a, "STOCKB.NS": df_b})

        # Common start must be STOCKB's first date (2025-02-03), common end is STOCKA's last date
        self.assertEqual(result.common_start_date, date(2025, 2, 3))
        self.assertEqual(result.common_end_date, dates_a[-1].date())
        # Dropped middle date must NOT be fabricated/filled
        self.assertNotIn(dropped_mid_date, result.closing_prices.index)
        self.assertTrue(result.summary_table["History_Trimmed"].all())
        self.assertTrue(any("different date coverage" in note for note in result.notes))

        # Both normalized series still start at exactly 100.0 on the first common date
        self.assertAlmostEqual(result.normalized_performance["STOCKA.NS"].iloc[0], 100.0)
        self.assertAlmostEqual(result.normalized_performance["STOCKB.NS"].iloc[0], 100.0)

    def test_invalid_inputs_and_non_overlapping_dates_raise_value_error(self) -> None:
        """Invalid symbols, <2 stocks, duplicate tickers, or disjoint ranges fail clearly."""
        df1 = _make_stock_df("2025-01-01", [100.0, 102.0, 104.0])
        df2 = _make_stock_df("2025-06-02", [200.0, 205.0, 210.0])

        # Fewer than 2 stocks
        with self.assertRaises(ValueError):
            self.comparator.compare_dataframes({"RELIANCE.NS": df1})

        # Duplicate symbols differing only by case
        with self.assertRaises(ValueError):
            self.comparator.compare_dataframes({"reliance.ns": df1, "RELIANCE.NS": df2})

        # Invalid ticker format
        with self.assertRaises(ValueError):
            self.comparator.validate_symbols(["RELIANCE.NS", "BAD SYMBOL!"])

        # Disjoint / non-overlapping date ranges
        with self.assertRaises(ValueError) as ctx:
            self.comparator.compare_dataframes({"RELIANCE.NS": df1, "TCS.NS": df2})
        self.assertIn("No overlapping comparison date range", str(ctx.exception))

        # Invalid data (missing required column) names the offending symbol
        bad_df = df1[["Close"]].copy()
        with self.assertRaises(ValueError) as bad_ctx:
            self.comparator.compare_dataframes({"RELIANCE.NS": df1, "TCS.NS": bad_df})
        self.assertIn("TCS.NS", str(bad_ctx.exception))

    @patch("src.stock_comparator.StockDataFetcher.fetch_data")
    def test_failed_stock_download_reports_exact_failed_symbol(
        self,
        mock_fetch: MagicMock,
    ) -> None:
        """If one stock fails to download, StockComparisonError names that symbol."""
        valid_df = _make_stock_df("2025-01-01", [100.0 + i for i in range(60)])
        from src.stock_data_fetcher import EmptyStockDataError

        # First call succeeds (RELIANCE.NS), second fails (BROKEN.NS)
        mock_fetch.side_effect = [
            valid_df,
            EmptyStockDataError("No historical data found for symbol 'BROKEN.NS'."),
        ]

        with self.assertRaises(StockComparisonError) as ctx:
            self.comparator.compare_symbols(["RELIANCE.NS", "BROKEN.NS"], period="1y")

        self.assertIn("BROKEN.NS", str(ctx.exception))

    def test_comparison_chart_creation_and_input_immutability(self) -> None:
        """Comparison and chart generation must not mutate inputs and should save PNG on request."""
        df_a = _make_stock_df("2025-01-01", [100.0 + i for i in range(55)], tz="Asia/Kolkata").iloc[::-1]
        df_b = _make_stock_df("2025-01-01", [300.0 + i * 0.5 for i in range(55)], tz="Asia/Kolkata").iloc[::-1]
        snap_a = df_a.copy(deep=True)
        snap_b = df_b.copy(deep=True)

        result = self.comparator.compare_dataframes({"RELIANCE.NS": df_a, "TCS.NS": df_b})
        pd.testing.assert_frame_equal(df_a, snap_a)
        pd.testing.assert_frame_equal(df_b, snap_b)

        norm_snap = result.normalized_performance.copy(deep=True)
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_path = Path(tmp_dir) / "comparison.png"
            fig = self.visualizer.plot_normalized_comparison(
                result.normalized_performance,
                output_path=out_path,
            )
            self.assertIsInstance(fig, Figure)
            ax = fig.axes[0]
            self.assertIn("Base = 100", ax.get_title())
            self.assertEqual(ax.get_ylabel(), "Normalized Value (Base = 100)")
            self.assertTrue(out_path.exists())
            self.assertGreater(out_path.stat().st_size, 0)

        pd.testing.assert_frame_equal(result.normalized_performance, norm_snap)

        # Chart should fail cleanly when fewer than 2 stock columns exist
        with self.assertRaises(ValueError):
            self.visualizer.plot_normalized_comparison(result.normalized_performance[["RELIANCE.NS"]])

    def test_offline_cli_comparison_demos(self) -> None:
        """CLI comparison helpers run cleanly offline using sample and saved CSV data."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            charts_dir = Path(tmp_dir) / "charts"
            with redirect_stdout(io.StringIO()) as buf:
                result = app.compare_stocks_sample(
                    ["RELIANCE.NS", "TCS.NS"],
                    charts_dir=charts_dir,
                )
            output = buf.getvalue()
            self.assertEqual(result.symbols, ("RELIANCE.NS", "TCS.NS"))
            self.assertIn("RELIANCE.NS", output)
            self.assertIn("TCS.NS", output)
            self.assertIn("deterministic sample", output.lower())
            self.assertTrue((charts_dir / "RELIANCE_NS_vs_TCS_NS_normalized_comparison.png").exists())

            # Test saved CSV multi-stock comparison offline
            csv1 = Path(tmp_dir) / "RELIANCE_NS_sample.csv"
            csv2 = Path(tmp_dir) / "INFY_NS_sample.csv"
            _make_stock_df("2025-01-01", [1000.0 + i * 2.0 for i in range(55)]).to_csv(csv1, index_label="Date")
            _make_stock_df("2025-01-01", [1500.0 + i * 1.0 for i in range(55)]).to_csv(csv2, index_label="Date")

            with redirect_stdout(io.StringIO()) as csv_buf:
                csv_result = app.compare_stocks_saved_csv([csv1, csv2])
            self.assertEqual(csv_result.symbols, ("RELIANCE.NS", "INFY.NS"))
            self.assertIn("Saved CSV file", csv_buf.getvalue())


if __name__ == "__main__":
    unittest.main()
