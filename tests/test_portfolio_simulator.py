"""Unit tests for PortfolioSimulator and portfolio visualization (Phase 5).

All tests use deterministic synthetic DataFrames, mocked Yahoo Finance calls,
and temporary directories so the entire suite runs offline without network access.
"""

from __future__ import annotations

from contextlib import redirect_stdout
from datetime import date
import io
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from matplotlib.figure import Figure
import pandas as pd

import app
from src.portfolio_simulator import (
    PortfolioSimulationError,
    PortfolioSimulationResult,
    PortfolioSimulator,
)
from src.stock_data_fetcher import EmptyStockDataError
from src.visualizer import StockVisualizer


def _make_stock_df(
    start: str,
    closes: list[float],
    tz: str | None = None,
) -> pd.DataFrame:
    """Build a deterministic daily OHLCV DataFrame from known closing prices."""
    dates = pd.bdate_range(start=start, periods=len(closes), name="Date")
    if tz:
        dates = dates.tz_localize(tz)
    return pd.DataFrame(
        {
            "Open": [c - 1.0 for c in closes],
            "High": [c + 2.0 for c in closes],
            "Low": [c - 2.0 for c in closes],
            "Close": closes,
            "Volume": [200_000 + i * 1_000 for i in range(len(closes))],
        },
        index=dates,
    )


class TestPortfolioSimulator(unittest.TestCase):
    """Test suite for allocation validation, portfolio math, edge cases, and charts."""

    def setUp(self) -> None:
        self.simulator = PortfolioSimulator()
        self.visualizer = StockVisualizer()

    def test_valid_allocations_and_exact_portfolio_math(self) -> None:
        """Verify hand-calculated portfolio value, P&L, return, and equal-weight benchmark."""
        # STOCKA doubles from 100 -> 200 (+100%); STOCKB rises 50 -> 75 (+50%)
        frames = {
            "STOCKA.NS": _make_stock_df("2025-01-01", [100.0, 150.0, 200.0]),
            "STOCKB.NS": _make_stock_df("2025-01-01", [50.0, 60.0, 75.0]),
        }
        allocations = {"stocka.ns": 60.0, "STOCKB.NS": 40.0}
        initial_investment = 100_000.0

        result = self.simulator.simulate_dataframes(
            allocations=allocations,
            initial_investment=initial_investment,
            stock_frames=frames,
        )

        self.assertIsInstance(result, PortfolioSimulationResult)
        self.assertEqual(result.symbols, ("STOCKA.NS", "STOCKB.NS"))
        self.assertEqual(result.trading_days, 3)

        # Day 0: 60,000 + 40,000 = 100,000
        self.assertAlmostEqual(
            result.portfolio_history["Portfolio_Value"].iloc[0], 100_000.0, places=8
        )
        # Day 1: (600 shares * 150 = 90,000) + (800 shares * 60 = 48,000) = 138,000
        self.assertAlmostEqual(
            result.portfolio_history["Portfolio_Value"].iloc[1], 138_000.0, places=8
        )
        # Day 2: (60,000 * 2.0 = 120,000) + (40,000 * 1.5 = 60,000) = 180,000
        self.assertAlmostEqual(result.final_value, 180_000.0, places=8)
        self.assertAlmostEqual(result.profit_or_loss, 80_000.0, places=8)
        self.assertAlmostEqual(result.total_return, 0.80, places=8)

        # Equal-weight benchmark (50/50): 50,000*2.0 + 50,000*1.5 = 175,000 (+75%)
        self.assertAlmostEqual(result.benchmark_final_value, 175_000.0, places=8)
        self.assertAlmostEqual(result.benchmark_profit_or_loss, 75_000.0, places=8)
        self.assertAlmostEqual(result.benchmark_total_return, 0.75, places=8)
        self.assertAlmostEqual(result.excess_return_vs_benchmark, 0.05, places=8)

        # Check breakdown table final weights (120k/180k = 66.6667%, 60k/180k = 33.3333%)
        breakdown = result.allocation_breakdown.set_index("Symbol")
        self.assertAlmostEqual(breakdown.loc["STOCKA.NS", "Shares_Purchased"], 600.0, places=8)
        self.assertAlmostEqual(breakdown.loc["STOCKB.NS", "Shares_Purchased"], 800.0, places=8)
        self.assertAlmostEqual(breakdown.loc["STOCKA.NS", "Final_Weight_Pct"], 200.0 / 3.0, places=6)
        self.assertTrue(len(result.assumptions) >= 5)

        # Verify floating-point tolerance (e.g., 33.333 + 33.333 + 33.333 = 99.999%)
        weights = PortfolioSimulator.validate_allocations(
            {"A": 33.333, "B": 33.333, "C": 33.333}
        )
        self.assertAlmostEqual(sum(weights.values()), 1.0, places=10)

        # Zero weight for one stock is allowed when non-negative and total == 100%
        zero_res = self.simulator.simulate_dataframes(
            {"STOCKA.NS": 100.0, "STOCKB.NS": 0.0},
            10_000.0,
            frames,
        )
        self.assertAlmostEqual(zero_res.final_value, 20_000.0, places=8)

    def test_invalid_allocations_and_investment_amounts_raise_value_error(self) -> None:
        """Negative weights, non-100% totals, <2 stocks, and invalid capital fail cleanly."""
        # Allocations not summing to 100%
        for bad_alloc in (
            {"RELIANCE.NS": 50.0, "TCS.NS": 40.0},      # 90%
            {"RELIANCE.NS": 60.0, "TCS.NS": 50.0},      # 110%
            {"RELIANCE.NS": 33.3, "TCS.NS": 33.3, "INFY.NS": 33.3},  # 99.9% (> 0.01% tol)
        ):
            with self.assertRaises(ValueError):
                PortfolioSimulator.validate_allocations(bad_alloc)

        # Negative allocation
        with self.assertRaises(ValueError) as neg_ctx:
            PortfolioSimulator.validate_allocations({"RELIANCE.NS": 60.0, "TCS.NS": -10.0})
        self.assertIn("cannot be negative", str(neg_ctx.exception).lower())

        # Single allocation exceeding 100%
        with self.assertRaises(ValueError) as over_ctx:
            PortfolioSimulator.validate_allocations({"RELIANCE.NS": 110.0, "TCS.NS": -10.0})
        self.assertIn("cannot exceed 100%", str(over_ctx.exception).lower())

        # Fewer than 2 stocks, duplicate tickers, non-numeric / NaN weights
        with self.assertRaises(ValueError):
            PortfolioSimulator.validate_allocations({"RELIANCE.NS": 100.0})
        with self.assertRaises(ValueError):
            PortfolioSimulator.validate_allocations({"reliance.ns": 50.0, "RELIANCE.NS": 50.0})
        with self.assertRaises(ValueError):
            PortfolioSimulator.validate_allocations({"RELIANCE.NS": True, "TCS.NS": 99.0})  # type: ignore[dict-item]
        with self.assertRaises(ValueError):
            PortfolioSimulator.validate_allocations({"RELIANCE.NS": math.nan, "TCS.NS": 50.0})

        # Invalid starting investment amounts
        for bad_amount in (0, -5000, math.nan, math.inf, False, "1000"):
            with self.assertRaises(ValueError):
                PortfolioSimulator.validate_initial_investment(bad_amount)  # type: ignore[arg-type]

    def test_unequal_date_coverage_and_missing_middle_date(self) -> None:
        """Unequal date coverage aligns to common dates without fabricating missing rows."""
        df_a = _make_stock_df("2025-01-01", [100.0 + i * 2.0 for i in range(25)])
        df_b_full = _make_stock_df("2025-01-15", [200.0 + i * 4.0 for i in range(15)])
        dropped_date = df_b_full.index[3]
        df_b = df_b_full.drop(index=dropped_date)

        result = self.simulator.simulate_dataframes(
            allocations={"STOCKA.NS": 50.0, "STOCKB.NS": 50.0},
            initial_investment=50_000.0,
            stock_frames={"STOCKA.NS": df_a, "STOCKB.NS": df_b},
        )

        self.assertEqual(result.start_date, date(2025, 1, 15))
        self.assertNotIn(dropped_date, result.portfolio_history.index)
        self.assertTrue(any("different date coverage" in n for n in result.notes))
        self.assertAlmostEqual(
            result.portfolio_history["Portfolio_Value"].iloc[0], 50_000.0, places=8
        )

    @patch("src.stock_comparator.StockDataFetcher.fetch_data")
    def test_failed_download_and_insufficient_data_report_affected_symbol(
        self,
        mock_fetch: MagicMock,
    ) -> None:
        """Failed fetch or <2 overlapping trading days reports exact symbol and clear error."""
        valid_df = _make_stock_df("2025-01-01", [100.0, 102.0, 104.0])
        mock_fetch.side_effect = [
            valid_df,
            EmptyStockDataError("No historical data found for symbol 'FAIL.NS'."),
        ]

        with self.assertRaises(PortfolioSimulationError) as ctx:
            self.simulator.simulate_symbols(
                allocations={"RELIANCE.NS": 50.0, "FAIL.NS": 50.0},
                initial_investment=10_000.0,
                period="1y",
            )
        self.assertIn("FAIL.NS", str(ctx.exception))

        # Insufficient common trading days (only 1 overlapping date)
        one_day_a = _make_stock_df("2025-01-01", [100.0, 102.0])
        one_day_b = _make_stock_df("2025-01-02", [200.0, 205.0])
        with self.assertRaises(PortfolioSimulationError) as short_ctx:
            self.simulator.simulate_dataframes(
                allocations={"A.NS": 50.0, "B.NS": 50.0},
                initial_investment=10_000.0,
                stock_frames={"A.NS": one_day_a, "B.NS": one_day_b},
            )
        self.assertIn("At least 2 common trading days", str(short_ctx.exception))

        # Missing stock DataFrame in dictionary
        with self.assertRaises(PortfolioSimulationError) as miss_ctx:
            self.simulator.simulate_dataframes(
                allocations={"A.NS": 50.0, "MISSING.NS": 50.0},
                initial_investment=10_000.0,
                stock_frames={"A.NS": one_day_a},
            )
        self.assertIn("MISSING.NS", str(miss_ctx.exception))

    def test_portfolio_chart_creation_and_input_immutability(self) -> None:
        """Simulation and chart plotting must not mutate inputs and save only if requested."""
        df_a = _make_stock_df("2025-01-01", [100.0 + i for i in range(30)], tz="Asia/Kolkata").iloc[::-1]
        df_b = _make_stock_df("2025-01-01", [200.0 + i * 2 for i in range(30)], tz="Asia/Kolkata").iloc[::-1]
        snap_a = df_a.copy(deep=True)
        snap_b = df_b.copy(deep=True)

        result = self.simulator.simulate_dataframes(
            allocations={"RELIANCE.NS": 70.0, "TCS.NS": 30.0},
            initial_investment=100_000.0,
            stock_frames={"RELIANCE.NS": df_a, "TCS.NS": df_b},
        )
        pd.testing.assert_frame_equal(df_a, snap_a)
        pd.testing.assert_frame_equal(df_b, snap_b)

        hist_snap = result.portfolio_history.copy(deep=True)
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_path = Path(tmp_dir) / "portfolio.png"
            fig = self.visualizer.plot_portfolio_performance(
                result.portfolio_history,
                output_path=out_path,
            )
            self.assertIsInstance(fig, Figure)
            ax = fig.axes[0]
            self.assertIn("Portfolio Value", ax.get_title())
            self.assertEqual(ax.get_ylabel(), "Portfolio Value")
            self.assertTrue(out_path.exists())
            self.assertGreater(out_path.stat().st_size, 0)

        pd.testing.assert_frame_equal(result.portfolio_history, hist_snap)

        # Missing Portfolio_Value column raises ValueError
        with self.assertRaises(ValueError):
            self.visualizer.plot_portfolio_performance(pd.DataFrame({"Close": [100.0]}, index=pd.bdate_range("2025-01-01", periods=1)))

    def test_offline_cli_portfolio_demos(self) -> None:
        """CLI portfolio helpers run cleanly offline with sample and saved CSV datasets."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            charts_dir = Path(tmp_dir) / "charts"
            with redirect_stdout(io.StringIO()) as buf:
                res = app.simulate_portfolio_sample(
                    allocations={"RELIANCE.NS": 60.0, "TCS.NS": 40.0},
                    initial_investment=100_000.0,
                    charts_dir=charts_dir,
                )
            output = buf.getvalue()
            self.assertEqual(res.symbols, ("RELIANCE.NS", "TCS.NS"))
            self.assertIn("Portfolio Performance Summary", output)
            self.assertIn("Equal-Weight Benchmark", output)
            self.assertTrue(
                (charts_dir / "RELIANCE_NS_TCS_NS_portfolio_performance.png").exists()
            )

            # Saved CSV portfolio simulation offline
            csv1 = Path(tmp_dir) / "RELIANCE_NS_sample.csv"
            csv2 = Path(tmp_dir) / "INFY_NS_sample.csv"
            _make_stock_df("2025-01-01", [1000.0 + i * 3.0 for i in range(30)]).to_csv(
                csv1, index_label="Date"
            )
            _make_stock_df("2025-01-01", [1500.0 + i * 1.5 for i in range(30)]).to_csv(
                csv2, index_label="Date"
            )
            with redirect_stdout(io.StringIO()) as csv_buf:
                csv_res = app.simulate_portfolio_saved_csv(
                    csv_paths=[csv1, csv2],
                    allocations={"RELIANCE.NS": 75.0, "INFY.NS": 25.0},
                    initial_investment=50_000.0,
                )
            self.assertEqual(csv_res.symbols, ("RELIANCE.NS", "INFY.NS"))
            self.assertIn("Saved CSV file", csv_buf.getvalue())


if __name__ == "__main__":
    unittest.main()
