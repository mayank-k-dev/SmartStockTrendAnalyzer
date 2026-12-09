"""Integration and UI tests for Streamlit app and UI service helpers (Phase 7).

All tests run offline using deterministic sample data, temporary SQLite files,
mocked Yahoo Finance calls, and Streamlit's built-in ``AppTest`` runner.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
import tempfile
import unittest

import pandas as pd
from streamlit.testing.v1 import AppTest

from src.portfolio_simulator import PortfolioSimulationError
from src.stock_comparator import StockComparisonError
from src.storage import StockStorage
from src.ui_service import (
    dataframe_to_csv_bytes,
    generate_report_text,
    infer_symbol_from_csv,
    load_single_stock_data,
    parse_symbol_list,
    run_comparison_pipeline,
    run_portfolio_pipeline,
    run_single_stock_pipeline,
)


class TestUIServiceHelpers(unittest.TestCase):
    """Unit tests for UI service orchestration functions in src/ui_service.py."""

    def test_parse_symbol_list_and_csv_inference(self) -> None:
        """Symbol parsing normalizes commas/whitespace and validates distinct tickers."""
        self.assertEqual(parse_symbol_list("reliance.ns, tcs.ns"), ["RELIANCE.NS", "TCS.NS"])
        self.assertEqual(parse_symbol_list("INFY.NS TCS.NS"), ["INFY.NS", "TCS.NS"])
        self.assertEqual(infer_symbol_from_csv("data/stock_data/RELIANCE_NS_10y.csv"), "RELIANCE.NS")

        with self.assertRaises(ValueError):
            parse_symbol_list("RELIANCE.NS")
        with self.assertRaises(ValueError):
            parse_symbol_list("")

    def test_single_stock_pipeline_offline_and_mocked_live(self) -> None:
        """Single-stock UI pipeline works with sample, saved CSV, and mocked live fetch."""
        sample_df, src_label, meta = load_single_stock_data(
            symbol="SAMPLE.NS",
            source_mode="Deterministic Sample Data",
        )
        self.assertIn("sample", src_label.lower())
        self.assertEqual(meta["record_count"], 60)

        payload = run_single_stock_pipeline("SAMPLE.NS", sample_df, src_label, meta)
        self.assertEqual(payload["trend"].label, "Uptrend")
        self.assertEqual(set(payload["charts"].keys()), {
            "closing_price",
            "moving_averages",
            "daily_returns",
            "rolling_volatility",
            "volume",
        })

        # CSV export bytes & report text
        csv_bytes = dataframe_to_csv_bytes(payload["analyzed_df"], include_index=True)
        self.assertIn(b"Close", csv_bytes)
        md_report = generate_report_text("single", payload, report_format="markdown")
        self.assertIn("# Stock Analysis Report: SAMPLE.NS", md_report)

        # Mocked live fetch wrapper should be called and return defensive copy
        def _fake_live_fetch(sym, period, start_dt, end_dt):
            return sample_df.copy(), {
                "symbol": sym,
                "actual_start_date": date(2026, 1, 1),
                "actual_end_date": date(2026, 3, 25),
                "record_count": len(sample_df),
                "is_partial_history": False,
            }

        live_df, live_label, _ = load_single_stock_data(
            symbol="RELIANCE.NS",
            source_mode="Live Yahoo Finance",
            period="1y",
            live_fetch_fn=_fake_live_fetch,
        )
        self.assertEqual(live_label, "Live Yahoo Finance (yfinance)")
        self.assertEqual(len(live_df), len(sample_df))

    def test_comparison_and_portfolio_pipelines_offline(self) -> None:
        """Comparison and portfolio UI pipelines reuse Phases 4-6 end-to-end."""
        comp_payload = run_comparison_pipeline(
            symbols=["RELIANCE.NS", "TCS.NS"],
            source_mode="Deterministic Sample Data",
        )
        self.assertEqual(comp_payload["result"].symbols, ("RELIANCE.NS", "TCS.NS"))
        comp_md = generate_report_text("comparison", comp_payload, report_format="markdown")
        self.assertIn("Multi-Stock Comparison Report", comp_md)

        port_payload = run_portfolio_pipeline(
            allocations={"RELIANCE.NS": 60.0, "TCS.NS": 40.0},
            initial_investment=100_000.0,
            source_mode="Deterministic Sample Data",
        )
        self.assertAlmostEqual(port_payload["result"].initial_investment, 100_000.0)
        port_txt = generate_report_text("portfolio", port_payload, report_format="text")
        self.assertIn("HYPOTHETICAL HISTORICAL SIMULATION ONLY", port_txt)

        # Invalid allocations fail cleanly before fetching
        with self.assertRaises(ValueError):
            run_portfolio_pipeline(
                allocations={"RELIANCE.NS": 50.0, "TCS.NS": 30.0},
                initial_investment=100_000.0,
                source_mode="Deterministic Sample Data",
            )

        # Missing SQLite symbol fails with clear comparison/portfolio error
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "empty.db"
            StockStorage(db_path)
            with self.assertRaises(StockComparisonError):
                run_comparison_pipeline(
                    symbols=["RELIANCE.NS", "TCS.NS"],
                    source_mode="SQLite Database",
                    db_path=db_path,
                )
            with self.assertRaises(PortfolioSimulationError):
                run_portfolio_pipeline(
                    allocations={"RELIANCE.NS": 50.0, "TCS.NS": 50.0},
                    initial_investment=50_000.0,
                    source_mode="SQLite Database",
                    db_path=db_path,
                )


class TestStreamlitAppIntegration(unittest.TestCase):
    """End-to-end offline tests of app.py using Streamlit AppTest."""

    def test_streamlit_all_four_tabs_offline_end_to_end(self) -> None:
        """Exercise Single Stock, Comparison, Portfolio, and Storage/Reports tabs."""
        app_path = Path(__file__).resolve().parent.parent / "app.py"
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "ui_test.db"

            at = AppTest.from_file(str(app_path)).run(timeout=20)
            self.assertEqual(len(at.exception), 0)
            self.assertEqual(len(at.tabs), 4)

            # Configure sidebar SQLite DB path in temp dir so workspace stays untouched
            at.sidebar.text_input(key="sidebar_db_path").set_value(str(db_path)).run(timeout=20)
            self.assertEqual(len(at.exception), 0)

            # 1. Tab 1: Single Stock Analysis using Deterministic Sample Data
            at.selectbox(key="single_source").set_value("Deterministic Sample Data").run(timeout=20)
            at.button(key="btn_run_single").click().run(timeout=20)
            self.assertEqual(len(at.exception), 0)
            self.assertTrue(
                any("RELIANCE.NS" in msg.value for msg in at.success),
                msg="Single stock analysis should display RELIANCE.NS success banner",
            )

            # 2. Tab 2: Multi-Stock Comparison using Deterministic Sample Data
            at.selectbox(key="comp_source").set_value("Deterministic Sample Data").run(timeout=20)
            at.button(key="btn_run_comp").click().run(timeout=20)
            self.assertEqual(len(at.exception), 0)
            self.assertTrue(
                any("Compared" in msg.value for msg in at.success),
                msg="Stock comparison should display success banner",
            )

            # 3. Tab 3: Portfolio Simulator — first test invalid total (80% + 50% = 130%)
            at.selectbox(key="port_source").set_value("Deterministic Sample Data").run(timeout=20)
            at.number_input(key="port_alloc_RELIANCE.NS").set_value(80.0).run(timeout=20)
            at.button(key="btn_run_port").click().run(timeout=20)
            self.assertEqual(len(at.exception), 0)
            self.assertTrue(
                any("100" in err.value for err in at.error),
                msg="Invalid allocation total must show a user-friendly error",
            )

            # Now set valid 60% / 40% allocations and run simulation
            at.number_input(key="port_alloc_RELIANCE.NS").set_value(60.0).run(timeout=20)
            at.number_input(key="port_alloc_TCS.NS").set_value(40.0).run(timeout=20)
            at.button(key="btn_run_port").click().run(timeout=20)
            self.assertEqual(len(at.exception), 0)
            self.assertTrue(
                any("Hypothetical Portfolio Simulation" in msg.value for msg in at.success),
                msg="Valid portfolio simulation should succeed",
            )

            # 4. Tab 4: Save all three results to temporary SQLite DB and reload offline
            at.button(key="btn_save_single_db").click().run(timeout=20)
            at.button(key="btn_save_comp_db").click().run(timeout=20)
            at.button(key="btn_save_port_db").click().run(timeout=20)
            self.assertEqual(len(at.exception), 0)
            self.assertTrue(db_path.exists())

            storage = StockStorage(db_path)
            self.assertEqual(len(storage.list_saved_stocks()), 2)
            self.assertEqual(len(storage.get_analysis_results()), 1)
            self.assertEqual(len(storage.get_comparison_results()), 1)
            self.assertEqual(len(storage.get_portfolio_simulations()), 1)

            # Load stored stock back from SQLite in Tab 4
            at.button(key="btn_load_from_db").click().run(timeout=20)
            self.assertEqual(len(at.exception), 0)
            self.assertTrue(
                any("from SQLite" in msg.value for msg in at.success),
                msg="Loading stored stock from SQLite should succeed",
            )


if __name__ == "__main__":
    unittest.main()
