"""Unit tests for StockVisualizer (Phase 3).

Uses deterministic synthetic DataFrames and temporary directories so all tests
run offline with zero Yahoo Finance network calls and zero leftover chart files.
"""

from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest

from matplotlib.figure import Figure
import numpy as np
import pandas as pd

import app
from src.stock_analytics import StockAnalytics
from src.visualizer import StockVisualizer


def _make_analyzed_df(num_days: int = 60, with_volume: bool = True) -> pd.DataFrame:
    """Create a deterministic analyzed DataFrame via Phase 2 StockAnalytics."""
    dates = pd.bdate_range(start="2025-01-01", periods=num_days, name="Date")
    closes = [100.0 + i * 1.5 + ((i % 3) - 1) * 0.8 for i in range(num_days)]
    volumes = [1_000_000 + i * 10_000 for i in range(num_days)] if with_volume else [0] * num_days

    raw = pd.DataFrame(
        {
            "Open": [c - 1.0 for c in closes],
            "High": [c + 2.0 for c in closes],
            "Low": [c - 2.0 for c in closes],
            "Close": closes,
            "Volume": volumes,
        },
        index=dates,
    )
    return StockAnalytics(raw).compute_indicators()


class TestStockVisualizer(unittest.TestCase):
    """Test suite verifying Phase 3 Matplotlib charts and error handling."""

    def setUp(self) -> None:
        self.visualizer = StockVisualizer()

    def test_all_charts_created_and_saved_when_output_dir_given(self) -> None:
        """All 5 charts render cleanly from analyzed data and save when requested."""
        analyzed = _make_analyzed_df(num_days=65, with_volume=True)

        # In-memory creation without saving anywhere
        charts = self.visualizer.generate_all_charts(analyzed, symbol="RELIANCE.NS")
        self.assertSetEqual(
            set(charts.keys()),
            {"closing_price", "moving_averages", "daily_returns", "rolling_volatility", "volume"},
        )
        for name, fig in charts.items():
            self.assertIsInstance(fig, Figure, msg=f"{name} should return a Figure")
            ax = fig.axes[0]
            self.assertIn("RELIANCE.NS", ax.get_title())
            self.assertTrue(bool(ax.get_xlabel()))
            self.assertTrue(bool(ax.get_ylabel()))

        # Saving explicitly to caller-provided temporary directory
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_dir = Path(tmp_dir) / "charts"
            saved_charts = self.visualizer.generate_all_charts(
                analyzed,
                symbol="RELIANCE.NS",
                output_dir=out_dir,
            )
            self.assertEqual(len(saved_charts), 5)
            for name in saved_charts:
                expected_file = out_dir / f"RELIANCE_NS_{name}.png"
                self.assertTrue(expected_file.exists(), msg=f"Missing {expected_file}")
                self.assertGreater(expected_file.stat().st_size, 0)

    def test_missing_optional_columns_and_short_history_do_not_crash(self) -> None:
        """Missing indicators, missing/zero volume, or short history must not crash."""
        # Case 1: Short 12-day analyzed DataFrame (SMA_20, SMA_50, Rolling_Volatility are all NaN)
        short_analyzed = _make_analyzed_df(num_days=12, with_volume=True)
        short_charts = self.visualizer.generate_all_charts(short_analyzed, symbol="TCS.NS")
        self.assertIn("closing_price", short_charts)
        self.assertIn("moving_averages", short_charts)
        self.assertIn("daily_returns", short_charts)
        self.assertIn("rolling_volatility", short_charts)
        self.assertIn("volume", short_charts)

        # Moving averages chart should still plot Close and display a helpful note
        ma_ax = short_charts["moving_averages"].axes[0]
        self.assertEqual(len(ma_ax.lines), 1)
        self.assertTrue(any("unavailable" in txt.get_text() for txt in ma_ax.texts))

        # Rolling volatility should show an unavailable notice instead of crashing
        vol_ax = short_charts["rolling_volatility"].axes[0]
        self.assertTrue(any("unavailable" in txt.get_text() for txt in vol_ax.texts))

        # Case 2: Minimal DataFrame with only Date + Close (no SMAs, returns, volatility, or Volume)
        minimal_df = pd.DataFrame(
            {"Close": [100.0, 102.0, 101.5]},
            index=pd.bdate_range("2025-02-01", periods=3, name="Date"),
        )
        self.assertIsNone(self.visualizer.plot_volume(minimal_df))
        minimal_charts = self.visualizer.generate_all_charts(minimal_df, symbol="INFY.NS")
        self.assertNotIn("volume", minimal_charts)
        self.assertEqual(len(minimal_charts), 4)

        # Case 3: All-zero Volume (e.g., index data) omits volume chart cleanly
        zero_vol_df = _make_analyzed_df(num_days=25, with_volume=False)
        self.assertIsNone(self.visualizer.plot_volume(zero_vol_df))
        self.assertNotIn("volume", self.visualizer.generate_all_charts(zero_vol_df))

    def test_empty_or_invalid_inputs_raise_value_error(self) -> None:
        """Empty DataFrames, bad types, missing Close, and invalid config raise ValueError."""
        with self.assertRaises(ValueError):
            StockVisualizer(figsize=(0, 5))
        with self.assertRaises(ValueError):
            StockVisualizer(dpi=-10)

        with self.assertRaises(ValueError):
            self.visualizer.plot_closing_price(None)  # type: ignore[arg-type]

        with self.assertRaises(ValueError):
            self.visualizer.plot_closing_price(pd.DataFrame())

        # Missing Close column
        no_close_df = pd.DataFrame(
            {"Open": [100.0, 101.0], "Volume": [1000, 1200]},
            index=pd.bdate_range("2025-01-01", periods=2, name="Date"),
        )
        with self.assertRaises(ValueError):
            self.visualizer.plot_closing_price(no_close_df)
        with self.assertRaises(ValueError):
            self.visualizer.plot_moving_averages(no_close_df)

        # Numeric RangeIndex without Date column
        numeric_idx_df = pd.DataFrame({"Close": [100.0, 102.0]})
        with self.assertRaises(ValueError):
            self.visualizer.plot_closing_price(numeric_idx_df)

        # Close column with all NaN values
        nan_close_df = pd.DataFrame(
            {"Close": [np.nan, np.nan]},
            index=pd.bdate_range("2025-01-01", periods=2, name="Date"),
        )
        with self.assertRaises(ValueError):
            self.visualizer.plot_closing_price(nan_close_df)

    def test_chart_generation_does_not_modify_input_dataframe(self) -> None:
        """Generating charts must leave unsorted/tz-aware input DataFrame untouched."""
        analyzed = _make_analyzed_df(num_days=55, with_volume=True)
        # Deliberately reverse row order and localize timezone to ensure visualizer
        # makes a defensive copy instead of sorting/localizing in place.
        unsorted_tz = analyzed.iloc[::-1].copy()
        unsorted_tz.index = unsorted_tz.index.tz_localize("Asia/Kolkata")
        snapshot = unsorted_tz.copy(deep=True)

        charts = self.visualizer.generate_all_charts(unsorted_tz, symbol="RELIANCE.NS")
        self.assertEqual(len(charts), 5)
        pd.testing.assert_frame_equal(unsorted_tz, snapshot)

    def test_demo_phase3_visualization_exports_to_requested_directory(self) -> None:
        """app.run_phase3_visualization saves PNG charts only when directory is passed."""
        sample_df = app.build_sample_stock_data()
        analyzed = StockAnalytics(sample_df).compute_indicators()

        with tempfile.TemporaryDirectory() as tmp_dir:
            charts_dir = Path(tmp_dir)
            with redirect_stdout(io.StringIO()):
                app.run_phase3_visualization(
                    symbol="SAMPLE.NS",
                    analyzed_df=analyzed,
                    data_source_info="Deterministic sample",
                    charts_dir=charts_dir,
                )
            generated = sorted(p.name for p in charts_dir.glob("*.png"))
            self.assertEqual(
                generated,
                [
                    "SAMPLE_NS_closing_price.png",
                    "SAMPLE_NS_daily_returns.png",
                    "SAMPLE_NS_moving_averages.png",
                    "SAMPLE_NS_rolling_volatility.png",
                    "SAMPLE_NS_volume.png",
                ],
            )


if __name__ == "__main__":
    unittest.main()
