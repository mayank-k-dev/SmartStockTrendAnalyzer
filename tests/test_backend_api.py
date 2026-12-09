"""Unit tests for the FastAPI backend endpoints (Stage 1)."""

from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from backend.main import create_app


class TestBackendAPI(unittest.TestCase):
    """Verify FastAPI health, preset stocks, module readiness, and CORS headers."""

    def setUp(self) -> None:
        self.client = TestClient(create_app())

    def test_health_endpoint_confirms_running_and_modules_ready(self) -> None:
        """GET /api/health returns 200 OK and reports all Phase 1-6 modules ready."""
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        payload = response.json()

        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["service"], "Smart Stock Trend Analyzer API")
        self.assertTrue(all(payload["modules_ready"].values()))
        self.assertEqual(payload["supported_periods"], ["1y", "5y", "10y", "20y"])

    def test_stocks_endpoint_returns_presets_without_fake_prices(self) -> None:
        """GET /api/stocks returns supported preset symbols with zero fabricated prices."""
        response = self.client.get("/api/stocks")
        self.assertEqual(response.status_code, 200)
        payload = response.json()

        self.assertGreaterEqual(payload["count"], 3)
        symbols = {item["symbol"] for item in payload["stocks"]}
        self.assertTrue({"RELIANCE.NS", "TCS.NS", "INFY.NS"}.issubset(symbols))

        for item in payload["stocks"]:
            self.assertNotIn("price", item)
            self.assertNotIn("close", item)
            self.assertIn("has_local_csv", item)

    def test_cors_headers_allow_nextjs_localhost(self) -> None:
        """CORS allows http://localhost:3000 requests from the Next.js frontend."""
        response = self.client.options(
            "/api/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers.get("access-control-allow-origin"),
            "http://localhost:3000",
        )


if __name__ == "__main__":
    unittest.main()
