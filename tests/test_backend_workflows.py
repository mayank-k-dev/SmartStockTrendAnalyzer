"""Offline integration tests for all FastAPI Stage 4-7 workflow endpoints."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient

from backend.main import create_app


class TestBackendWorkflows(unittest.TestCase):
    """Exercise analysis, comparison, portfolio, storage, CSV, and report APIs."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp_dir.name)
        self.db_path = self.tmp_path / "test_analyzer.db"
        self.data_dir = self.tmp_path / "stock_data"
        self.data_dir.mkdir(parents=True, exist_ok=True)

        # Create one deterministic local CSV file inside isolated temp data_dir
        csv_lines = [
            "Date,Open,High,Low,Close,Volume",
        ]
        for day in range(1, 25):
            dt = f"2026-01-{day:02d}"
            close = 1200.0 + day * 5.0
            csv_lines.append(f"{dt},{close - 4},{close + 6},{close - 7},{close},500000")
        (self.data_dir / "RELIANCE_NS_sample.csv").write_text(
            "\n".join(csv_lines), encoding="utf-8"
        )

        self.app = create_app(db_path=self.db_path, data_dir=self.data_dir)
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self._tmp_dir.cleanup()

    def test_stocks_lists_local_csv_and_data_sources(self) -> None:
        """GET /api/stocks discovers local CSVs cleanly in the isolated data directory."""
        response = self.client.get("/api/stocks")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("Deterministic Sample Data", payload["data_source_options"])
        self.assertEqual(len(payload["saved_csv_files"]), 1)
        self.assertEqual(
            payload["saved_csv_files"][0]["filename"], "RELIANCE_NS_sample.csv"
        )

    def test_single_analysis_sample_and_short_csv_history(self) -> None:
        """POST /api/analysis handles full sample data and short CSV (<50 rows) safely."""
        sample_resp = self.client.post(
            "/api/analysis",
            json={
                "symbol": "TCS.NS",
                "source_mode": "Deterministic Sample Data",
                "period": "1y",
                "save_to_sqlite": True,
            },
        )
        self.assertEqual(sample_resp.status_code, 200)
        sample_data = sample_resp.json()
        self.assertEqual(sample_data["symbol"], "TCS.NS")
        self.assertEqual(sample_data["summary"]["total_trading_days"], 60)
        self.assertIn("Uptrend", sample_data["trend"]["label"])
        self.assertEqual(len(sample_data["series"]), 60)

        # Saved CSV has 24 rows -> SMA_20 exists, SMA_50 is None, trend is Insufficient Data
        csv_resp = self.client.post(
            "/api/analysis",
            json={
                "symbol": "RELIANCE.NS",
                "source_mode": "Saved CSV File",
                "csv_filename": "RELIANCE_NS_sample.csv",
            },
        )
        self.assertEqual(csv_resp.status_code, 200)
        csv_data = csv_resp.json()
        self.assertEqual(csv_data["summary"]["total_trading_days"], 24)
        self.assertIsNotNone(csv_data["summary"]["sma_20"])
        self.assertIsNone(csv_data["summary"]["sma_50"])
        self.assertEqual(csv_data["trend"]["label"], "Insufficient Data")

    def test_single_analysis_invalid_inputs_return_clear_errors(self) -> None:
        """Invalid tickers, inverted dates, and missing CSVs produce 400/404 errors."""
        bad_symbol = self.client.post(
            "/api/analysis",
            json={
                "symbol": "INVALID TICKER$$",
                "source_mode": "Deterministic Sample Data",
            },
        )
        self.assertEqual(bad_symbol.status_code, 400)

        bad_dates = self.client.post(
            "/api/analysis",
            json={
                "symbol": "RELIANCE.NS",
                "source_mode": "Deterministic Sample Data",
                "start_date": "2026-03-10",
                "end_date": "2026-01-10",
            },
        )
        self.assertEqual(bad_dates.status_code, 400)

        missing_csv = self.client.post(
            "/api/analysis",
            json={
                "symbol": "INFY.NS",
                "source_mode": "Saved CSV File",
                "csv_filename": "DOES_NOT_EXIST.csv",
            },
        )
        self.assertEqual(missing_csv.status_code, 404)

    def test_multi_stock_comparison_endpoint(self) -> None:
        """POST /api/comparison computes Base-100 normalized performance and metrics."""
        response = self.client.post(
            "/api/comparison",
            json={
                "symbols": ["RELIANCE.NS", "TCS.NS", "INFY.NS"],
                "source_mode": "Deterministic Sample Data",
                "period": "1y",
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["symbols"], ["RELIANCE.NS", "TCS.NS", "INFY.NS"])
        self.assertEqual(payload["common_trading_days"], 65)
        self.assertAlmostEqual(payload["normalized_series"][0]["RELIANCE.NS"], 100.0)
        self.assertAlmostEqual(payload["normalized_series"][0]["TCS.NS"], 100.0)
        self.assertEqual(len(payload["summary_table"]), 3)

        # Single-symbol comparison rejected
        too_few = self.client.post(
            "/api/comparison",
            json={
                "symbols": ["RELIANCE.NS"],
                "source_mode": "Deterministic Sample Data",
            },
        )
        self.assertIn(too_few.status_code, (400, 422))

    def test_portfolio_simulation_and_validation_rules(self) -> None:
        """POST /api/portfolio enforces 100% weights and compares equal-weight benchmark."""
        ok_resp = self.client.post(
            "/api/portfolio",
            json={
                "allocations": {"RELIANCE.NS": 60.0, "TCS.NS": 40.0},
                "initial_investment": 100000.0,
                "source_mode": "Deterministic Sample Data",
            },
        )
        self.assertEqual(ok_resp.status_code, 200)
        data = ok_resp.json()
        self.assertEqual(data["initial_investment"], 100000.0)
        self.assertEqual(len(data["allocation_breakdown"]), 2)
        self.assertEqual(len(data["portfolio_series"]), 65)
        self.assertIn("hypothetical", data["disclaimer"].lower())

        # Allocations not summing to 100% -> 400
        bad_sum = self.client.post(
            "/api/portfolio",
            json={
                "allocations": {"RELIANCE.NS": 60.0, "TCS.NS": 30.0},
                "initial_investment": 100000.0,
                "source_mode": "Deterministic Sample Data",
            },
        )
        self.assertEqual(bad_sum.status_code, 400)

        # Negative weight -> 400
        bad_neg = self.client.post(
            "/api/portfolio",
            json={
                "allocations": {"RELIANCE.NS": 120.0, "TCS.NS": -20.0},
                "initial_investment": 100000.0,
                "source_mode": "Deterministic Sample Data",
            },
        )
        self.assertEqual(bad_neg.status_code, 400)

    def test_storage_lifecycle_and_duplicate_policies(self) -> None:
        """Verify saving/loading stock rows, analyses, comparisons, portfolios, and CSV export."""
        save_resp = self.client.post(
            "/api/storage/save-stock",
            json={
                "symbol": "AAPL",
                "source_mode": "Deterministic Sample Data",
                "on_duplicate": "skip",
            },
        )
        self.assertEqual(save_resp.status_code, 200)
        self.assertEqual(save_resp.json()["inserted"], 60)

        # Second save with on_duplicate='error' must return 409 Conflict
        dup_err = self.client.post(
            "/api/storage/save-stock",
            json={
                "symbol": "AAPL",
                "source_mode": "Deterministic Sample Data",
                "on_duplicate": "error",
            },
        )
        self.assertEqual(dup_err.status_code, 409)

        # Save analysis, comparison, portfolio runs
        self.assertEqual(
            self.client.post(
                "/api/storage/save-analysis",
                json={"symbol": "AAPL", "source_mode": "SQLite Database"},
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                "/api/storage/save-comparison",
                json={
                    "symbols": ["RELIANCE.NS", "TCS.NS"],
                    "source_mode": "Deterministic Sample Data",
                },
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                "/api/storage/save-portfolio",
                json={
                    "allocations": {"RELIANCE.NS": 50.0, "TCS.NS": 50.0},
                    "initial_investment": 50000.0,
                    "source_mode": "Deterministic Sample Data",
                },
            ).status_code,
            200,
        )

        summary_resp = self.client.get("/api/storage/summary")
        self.assertEqual(summary_resp.status_code, 200)
        summary = summary_resp.json()
        self.assertEqual(len(summary["saved_stocks"]), 1)
        self.assertEqual(len(summary["recent_analyses"]), 1)
        self.assertEqual(len(summary["recent_comparisons"]), 1)
        self.assertEqual(len(summary["recent_portfolios"]), 1)

        loaded_resp = self.client.get("/api/storage/stock/AAPL")
        self.assertEqual(loaded_resp.status_code, 200)
        self.assertEqual(loaded_resp.json()["record_count"], 60)

        csv_dl = self.client.get("/api/storage/export/AAPL")
        self.assertEqual(csv_dl.status_code, 200)
        self.assertIn("text/csv", csv_dl.headers["content-type"])
        self.assertIn("Close", csv_dl.text)

    def test_csv_upload_preview_validation_analyze_and_export(self) -> None:
        """Verify CSV preview checks missing values cleanly and CSV export generates downloads."""
        valid_csv = (
            "Date,Open,High,Low,Close,Volume\n"
            "2026-02-01,100,105,98,104,12000\n"
            "2026-02-02,104,108,103,,15000\n"
            "2026-02-03,107,111,106,110,18000\n"
        ).encode("utf-8")

        preview_resp = self.client.post(
            "/api/csv/preview",
            files={"file": ("INFY_NS_test.csv", valid_csv, "text/csv")},
        )
        self.assertEqual(preview_resp.status_code, 200)
        preview = preview_resp.json()
        self.assertEqual(preview["inferred_symbol"], "INFY.NS")
        self.assertEqual(preview["total_rows"], 3)
        self.assertEqual(preview["null_counts"]["Close"], 1)
        # Missing row dropped honestly without fabrication -> 2 valid rows
        self.assertTrue(preview["is_valid_for_analysis"])
        self.assertEqual(preview["valid_rows_after_cleaning"], 2)

        analyze_resp = self.client.post(
            "/api/csv/analyze",
            files={"file": ("INFY_NS_test.csv", valid_csv, "text/csv")},
            data={"symbol": "INFY.NS", "save_to_sqlite": "true"},
        )
        self.assertEqual(analyze_resp.status_code, 200)
        analyzed = analyze_resp.json()
        self.assertEqual(analyzed["symbol"], "INFY.NS")
        self.assertEqual(analyzed["summary"]["total_trading_days"], 2)

        # Missing Close column entirely -> validation fails without crash
        bad_csv = b"Date,Open,High,Low,Volume\n2026-02-01,100,105,98,12000\n"
        bad_preview = self.client.post(
            "/api/csv/preview",
            files={"file": ("bad.csv", bad_csv, "text/csv")},
        )
        self.assertEqual(bad_preview.status_code, 200)
        self.assertFalse(bad_preview.json()["is_valid_for_analysis"])
        self.assertIn("Close", bad_preview.json()["missing_required_columns"])

        # CSV export for portfolio
        export_resp = self.client.post(
            "/api/csv/export",
            json={
                "export_kind": "portfolio",
                "allocations": {"RELIANCE.NS": 50.0, "TCS.NS": 50.0},
                "initial_investment": 100000.0,
                "source_mode": "Deterministic Sample Data",
            },
        )
        self.assertEqual(export_resp.status_code, 200)
        self.assertIn("Allocation_Pct", export_resp.text)

    def test_report_generation_and_download(self) -> None:
        """Verify Markdown and plain-text reports generate and download across all modes."""
        single_md = self.client.post(
            "/api/reports/generate",
            json={
                "report_kind": "single",
                "report_format": "markdown",
                "symbol": "RELIANCE.NS",
                "source_mode": "Deterministic Sample Data",
            },
        )
        self.assertEqual(single_md.status_code, 200)
        self.assertIn("# Stock Analysis Report: RELIANCE.NS", single_md.json()["content"])
        self.assertTrue(single_md.json()["filename"].endswith(".md"))

        comp_txt = self.client.post(
            "/api/reports/download",
            json={
                "report_kind": "comparison",
                "report_format": "text",
                "symbols": ["RELIANCE.NS", "TCS.NS"],
                "source_mode": "Deterministic Sample Data",
            },
        )
        self.assertEqual(comp_txt.status_code, 200)
        self.assertIn("text/plain", comp_txt.headers["content-type"])
        self.assertIn("attachment; filename=", comp_txt.headers["content-disposition"])

        port_md = self.client.post(
            "/api/reports/generate",
            json={
                "report_kind": "portfolio",
                "report_format": "markdown",
                "allocations": {"RELIANCE.NS": 70.0, "INFY.NS": 30.0},
                "initial_investment": 250000.0,
                "source_mode": "Deterministic Sample Data",
            },
        )
        self.assertEqual(port_md.status_code, 200)
        self.assertIn("Hypothetical", port_md.json()["content"])


if __name__ == "__main__":
    unittest.main()
