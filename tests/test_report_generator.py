"""Unit tests for ReportGenerator and Phase 6 offline CLI workflow.

Uses deterministic data and temporary directories so all tests run offline.
"""

from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest

import pandas as pd

import app
from src.portfolio_simulator import PortfolioSimulator
from src.report_generator import ReportGenerator
from src.stock_analytics import StockAnalytics
from src.stock_comparator import StockComparator
from src.storage import StockStorage
from src.trend_classifier import TrendClassifier


def _make_df(start: str = "2025-01-01", num_days: int = 60, base: float = 100.0) -> pd.DataFrame:
    """Create a deterministic daily OHLCV DataFrame."""
    dates = pd.bdate_range(start=start, periods=num_days, name="Date")
    closes = [base + i * 2.0 for i in range(num_days)]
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


class TestReportGenerator(unittest.TestCase):
    """Test suite for Markdown/plain-text report generation and Phase 6 CLI flow."""

    def setUp(self) -> None:
        self.generator = ReportGenerator()

    def test_single_stock_report_markdown_and_text_and_missing_indicators(self) -> None:
        """Single-stock reports render metrics, handle missing indicators, and save safely."""
        short_df = _make_df(num_days=12, base=500.0)
        analytics = StockAnalytics(short_df)
        enriched = analytics.compute_indicators()
        summary = analytics.get_summary()
        trend = TrendClassifier().classify(enriched)

        with tempfile.TemporaryDirectory() as tmp_dir:
            md_path = Path(tmp_dir) / "short_report.md"
            md_content = self.generator.generate_single_stock_report(
                symbol="TCS.NS",
                analytics_summary=summary,
                trend_result=trend,
                preprocessing_report=analytics.preprocessing_report,
                data_source="Deterministic sample (12 days)",
                report_format="markdown",
                output_path=md_path,
            )

            self.assertTrue(md_path.exists())
            self.assertIn("# Stock Analysis Report: TCS.NS", md_content)
            self.assertIn("Unavailable (insufficient data)", md_content)
            self.assertIn("Insufficient Data", md_content)
            self.assertIn("do NOT predict future prices", md_content)

            # Default overwrite=False blocks replacing existing report
            with self.assertRaises(FileExistsError):
                self.generator.generate_single_stock_report(
                    symbol="TCS.NS",
                    analytics_summary=summary,
                    output_path=md_path,
                    overwrite=False,
                )

            # Plain text format without trend_result must report unavailable cleanly
            txt_content = self.generator.generate_single_stock_report(
                symbol="TCS.NS",
                analytics_summary=summary,
                trend_result=None,
                report_format="text",
            )
            self.assertIn("Stock Analysis Report: TCS.NS", txt_content)
            self.assertIn("Unavailable", txt_content)

    def test_comparison_and_portfolio_reports(self) -> None:
        """Multi-stock comparison and hypothetical portfolio reports include required sections."""
        df_a = _make_df(num_days=55, base=100.0)
        df_b = _make_df(num_days=55, base=300.0)
        sources = {"RELIANCE.NS": "Deterministic sample", "TCS.NS": "Deterministic sample"}

        comp = StockComparator().compare_dataframes({"RELIANCE.NS": df_a, "TCS.NS": df_b})
        comp_report = self.generator.generate_comparison_report(comp, data_sources=sources)
        self.assertIn("Multi-Stock Comparison Report: RELIANCE.NS, TCS.NS", comp_report)
        self.assertIn("Base = 100", comp_report)
        self.assertIn("Uptrend", comp_report)

        port = PortfolioSimulator().simulate_dataframes(
            allocations={"RELIANCE.NS": 60.0, "TCS.NS": 40.0},
            initial_investment=100_000.0,
            stock_frames={"RELIANCE.NS": df_a, "TCS.NS": df_b},
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            port_path = Path(tmp_dir) / "portfolio_report.md"
            port_report = self.generator.generate_portfolio_report(
                port,
                data_sources=sources,
                output_path=port_path,
            )
            self.assertTrue(port_path.exists())
            self.assertIn("HYPOTHETICAL HISTORICAL SIMULATION ONLY", port_report)
            self.assertIn("100,000.00", port_report)
            self.assertIn("Equal-Weight Benchmark", port_report)
            self.assertIn("Assumptions, Limitations & Disclaimer", port_report)

    def test_invalid_report_inputs_raise_value_error(self) -> None:
        """Unsupported formats and invalid inputs raise ValueError cleanly."""
        with self.assertRaises(ValueError):
            ReportGenerator(default_format="pdf")
        with self.assertRaises(ValueError):
            self.generator.generate_single_stock_report("RELIANCE.NS", {})
        with self.assertRaises(ValueError):
            self.generator.generate_comparison_report("not_a_comparison")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            self.generator.generate_portfolio_report("not_a_portfolio")  # type: ignore[arg-type]

    def test_end_to_end_offline_phase6_cli_helpers(self) -> None:
        """Verify saving to SQLite, loading offline, exporting CSV, and reporting via app helpers."""
        sample_df = app.build_sample_stock_data()
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            db_path = tmp / "phase6.db"
            csv_export = tmp / "exported.csv"
            report_out = tmp / "sample_report.md"

            with redirect_stdout(io.StringIO()):
                app._handle_single_stock_phase6(
                    symbol="SAMPLE.NS",
                    raw_df=sample_df,
                    data_source="Built-in deterministic sample data",
                    db_path=db_path,
                    save_db=True,
                )
                loaded_enriched = app.load_and_analyze_from_db(
                    symbol="SAMPLE.NS",
                    db_path=db_path,
                    export_csv=csv_export,
                    report_path=report_out,
                    report_format="markdown",
                )

            self.assertFalse(loaded_enriched.empty)
            self.assertTrue(csv_export.exists())
            self.assertTrue(report_out.exists())
            self.assertIn("SAMPLE.NS", report_out.read_text(encoding="utf-8"))

            with redirect_stdout(io.StringIO()) as list_buf:
                app.list_database_contents(db_path)
            self.assertIn("SAMPLE.NS", list_buf.getvalue())

            storage = StockStorage(db_path)
            self.assertEqual(len(storage.get_analysis_results("SAMPLE.NS")), 1)


if __name__ == "__main__":
    unittest.main()
