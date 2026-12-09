"""Unit tests for StockAnalytics, TrendClassifier, and offline CLI demo (Phase 2).

Uses deterministic synthetic DataFrames and local temporary CSV files with zero
live Yahoo Finance network calls.
"""

from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd

import app
from src.stock_analytics import StockAnalytics
from src.trend_classifier import TrendClassifier


def _make_ohlcv_from_closes(closes: list[float], start: str = "2025-01-01") -> pd.DataFrame:
    """Build a valid deterministic OHLCV DataFrame from a list of closing prices."""
    dates = pd.bdate_range(start=start, periods=len(closes), name="Date")
    return pd.DataFrame(
        {
            "Open": [c - 1.0 for c in closes],
            "High": [c + 2.0 for c in closes],
            "Low": [c - 2.0 for c in closes],
            "Close": closes,
            "Volume": [100_000 + i * 1_000 for i in range(len(closes))],
        },
        index=dates,
    )


class TestStockAnalytics(unittest.TestCase):
    """Test suite for returns, SMAs, rolling volatility, and short histories."""

    def test_core_analytics_calculations_on_deterministic_data(self) -> None:
        """Verify daily returns, cumulative return, SMA-20, SMA-50, and volatility."""
        # 60 deterministic prices rising steadily with a gentle wave so returns vary
        closes = [100.0 + i * 2.0 + (i % 3) * 0.5 for i in range(60)]
        df = _make_ohlcv_from_closes(closes)

        analytics = StockAnalytics(df)
        enriched = analytics.compute_indicators()
        summary = analytics.get_summary()

        # 1. Daily Return on day 0 is NaN, day 1 matches (C1 - C0) / C0
        self.assertTrue(pd.isna(enriched["Daily_Return"].iloc[0]))
        expected_day1_ret = (closes[1] - closes[0]) / closes[0]
        self.assertAlmostEqual(enriched["Daily_Return"].iloc[1], expected_day1_ret, places=10)

        # 2. Cumulative Return matches Close[-1] / Close[0] - 1
        expected_cum_ret = (closes[-1] / closes[0]) - 1.0
        self.assertAlmostEqual(enriched["Cumulative_Return"].iloc[0], 0.0, places=10)
        self.assertAlmostEqual(summary["cumulative_return"], expected_cum_ret, places=10)

        # 3. SMA-20 requires 20 rows (first 19 rows NaN) and matches exact mean
        self.assertTrue(enriched["SMA_20"].iloc[:19].isna().all())
        expected_sma20 = sum(closes[-20:]) / 20.0
        self.assertAlmostEqual(summary["sma_20"], expected_sma20, places=10)

        # 4. SMA-50 requires 50 rows (first 49 rows NaN) and matches exact mean
        self.assertTrue(enriched["SMA_50"].iloc[:49].isna().all())
        expected_sma50 = sum(closes[-50:]) / 50.0
        self.assertAlmostEqual(summary["sma_50"], expected_sma50, places=10)

        # 5. Rolling volatility (20-day window on daily returns -> first 20 rows NaN)
        self.assertTrue(enriched["Rolling_Volatility"].iloc[:20].isna().all())
        expected_vol = enriched["Daily_Return"].iloc[-20:].std(ddof=1)
        self.assertAlmostEqual(summary["rolling_volatility"], expected_vol, places=10)
        self.assertAlmostEqual(
            summary["annualized_volatility"],
            expected_vol * np.sqrt(252),
            places=10,
        )

    def test_insufficient_rows_for_moving_averages_and_volatility(self) -> None:
        """Short histories must leave unavailable indicators as NaN/None without crashing."""
        # Case A: 1 row only
        single_row_df = _make_ohlcv_from_closes([150.0])
        single_summary = StockAnalytics(single_row_df).get_summary()
        self.assertIsNone(single_summary["latest_daily_return"])
        self.assertIsNone(single_summary["cumulative_return"])
        self.assertIsNone(single_summary["sma_20"])
        self.assertIsNone(single_summary["sma_50"])
        self.assertIsNone(single_summary["rolling_volatility"])
        self.assertFalse(single_summary["availability"]["has_sma_20"])
        self.assertFalse(single_summary["availability"]["has_sma_50"])

        # Case B: 15 rows (< 20 days)
        short_15_df = _make_ohlcv_from_closes([100.0 + i for i in range(15)])
        summary_15 = StockAnalytics(short_15_df).get_summary()
        self.assertIsNotNone(summary_15["latest_daily_return"])
        self.assertIsNotNone(summary_15["cumulative_return"])
        self.assertIsNone(summary_15["sma_20"])
        self.assertIsNone(summary_15["sma_50"])
        self.assertIsNone(summary_15["rolling_volatility"])

        # Case C: 30 rows (enough for SMA-20 and volatility, NOT enough for SMA-50)
        mid_30_df = _make_ohlcv_from_closes([100.0 + i for i in range(30)])
        summary_30 = StockAnalytics(mid_30_df).get_summary()
        self.assertIsNotNone(summary_30["sma_20"])
        self.assertIsNotNone(summary_30["rolling_volatility"])
        self.assertIsNone(summary_30["sma_50"])
        self.assertTrue(summary_30["availability"]["has_sma_20"])
        self.assertFalse(summary_30["availability"]["has_sma_50"])


class TestTrendClassifier(unittest.TestCase):
    """Test suite for rule-based, explainable TrendClassifier."""

    def setUp(self) -> None:
        self.classifier = TrendClassifier(sideways_threshold=0.01)

    def test_uptrend_classification(self) -> None:
        """Steadily rising prices above SMA-20 with SMA-20 >= 1% above SMA-50 -> Uptrend."""
        closes = [100.0 + i * 2.0 for i in range(60)]
        enriched = StockAnalytics(_make_ohlcv_from_closes(closes)).compute_indicators()

        result = self.classifier.classify(enriched)
        self.assertEqual(result.label, "Uptrend")
        self.assertGreater(result.latest_close, result.sma_20)
        self.assertGreaterEqual(result.sma_spread_pct, 0.01)
        self.assertIn("Uptrend", TrendClassifier.describe_rule())

    def test_downtrend_classification(self) -> None:
        """Steadily falling prices below SMA-20 with SMA-20 <= -1% below SMA-50 -> Downtrend."""
        closes = [300.0 - i * 2.0 for i in range(60)]
        enriched = StockAnalytics(_make_ohlcv_from_closes(closes)).compute_indicators()

        result = self.classifier.classify(enriched)
        self.assertEqual(result.label, "Downtrend")
        self.assertLess(result.latest_close, result.sma_20)
        self.assertLessEqual(result.sma_spread_pct, -0.01)

    def test_sideways_classification_flat_and_mixed(self) -> None:
        """Flat range-bound prices or mixed price/SMA signals classify as Sideways."""
        # Flat oscillating series: SMA_20 and SMA_50 nearly identical
        flat_closes = [200.0 + (1.0 if i % 2 == 0 else -1.0) for i in range(60)]
        flat_enriched = StockAnalytics(_make_ohlcv_from_closes(flat_closes)).compute_indicators()

        flat_result = self.classifier.classify(flat_enriched)
        self.assertEqual(flat_result.label, "Sideways")
        self.assertLess(abs(flat_result.sma_spread_pct), 0.01)

        # Mixed pullback: prior rally leaves SMA_20 > SMA_50 by > 1%,
        # then sharp final pullback puts Close < SMA_20 -> Sideways
        mixed_closes = [100.0 + i * 2.0 for i in range(58)] + [170.0, 165.0]
        mixed_enriched = StockAnalytics(_make_ohlcv_from_closes(mixed_closes)).compute_indicators()
        mixed_result = self.classifier.classify(mixed_enriched)
        self.assertEqual(mixed_result.label, "Sideways")

    def test_insufficient_data_classification(self) -> None:
        """Fewer than 50 trading days must return Insufficient Data safely."""
        short_closes = [100.0 + i for i in range(30)]
        enriched = StockAnalytics(_make_ohlcv_from_closes(short_closes)).compute_indicators()

        result = self.classifier.classify(enriched)
        self.assertEqual(result.label, "Insufficient Data")
        self.assertIsNone(result.sma_50)
        self.assertIsNone(result.sma_spread_pct)


class TestOfflineDemoIntegration(unittest.TestCase):
    """Verify the updated Phase 2 CLI demo works cleanly offline via sample and CSV."""

    def test_sample_demo_runs_offline(self) -> None:
        """Running app.run_phase2_analysis on built-in sample data prints full summary."""
        sample_df = app.build_sample_stock_data()
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            app.run_phase2_analysis(
                label="SAMPLE.NS",
                raw_df=sample_df,
                data_source_info="Deterministic sample",
            )
        output = buffer.getvalue()
        self.assertIn("Core Stock Analytics", output)
        self.assertIn("Trend Classification", output)
        self.assertIn("Uptrend", output)

    def test_analyze_csv_file_runs_offline(self) -> None:
        """app.analyze_csv_file loads a local CSV and displays analytics without network."""
        sample_df = app.build_sample_stock_data()
        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_path = Path(tmp_dir) / "RELIANCE_NS_sample.csv"
            sample_df.to_csv(csv_path, index=True, index_label="Date")

            buffer = io.StringIO()
            with redirect_stdout(buffer):
                app.analyze_csv_file(csv_path)

            output = buffer.getvalue()
            self.assertIn("RELIANCE.NS", output)
            self.assertIn("20-Day SMA (SMA_20)", output)
            self.assertIn("50-Day SMA (SMA_50)", output)


if __name__ == "__main__":
    unittest.main()
