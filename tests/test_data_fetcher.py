"""Unit tests for StockDataFetcher (Phase 1).

All unit tests mock Yahoo Finance network calls so they run deterministically
without requiring an internet connection.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import pandas as pd

from src.stock_data_fetcher import (
    EmptyStockDataError,
    NetworkFetchError,
    StockDataFetcher,
)


def _make_sample_ohlcv(start: str, periods: int = 5, tz: str | None = "Asia/Kolkata") -> pd.DataFrame:
    """Create a realistic sample daily OHLCV DataFrame matching yfinance output."""
    dates = pd.date_range(start=start, periods=periods, freq="B", name="Date")
    if tz:
        dates = dates.tz_localize(tz)

    return pd.DataFrame(
        {
            "Open": [2800.0 + i * 10 for i in range(periods)],
            "High": [2820.0 + i * 10 for i in range(periods)],
            "Low": [2780.0 + i * 10 for i in range(periods)],
            "Close": [2810.0 + i * 10 for i in range(periods)],
            "Volume": [1_000_000 + i * 50_000 for i in range(periods)],
        },
        index=dates,
    )


class TestStockDataFetcher(unittest.TestCase):
    """Test suite covering fetching, date calculations, error handling, and CSV I/O."""

    @patch("src.stock_data_fetcher.yf.Ticker")
    def test_fetch_valid_historical_data_and_dynamic_20y_range(self, mock_ticker_cls: MagicMock) -> None:
        """Verify valid fetch returns cleaned DataFrame and computes 20y start dynamically."""
        today = date.today()
        expected_20y_start = StockDataFetcher._subtract_years(today, 20)
        expected_yf_end = (today + timedelta(days=1)).isoformat()

        # Simulate a stock whose provider history starts 5 years ago (not full 20 years)
        actual_first_date = StockDataFetcher._subtract_years(today, 5)
        sample_df = _make_sample_ohlcv(start=actual_first_date.isoformat(), periods=6)

        mock_ticker_instance = MagicMock()
        mock_ticker_instance.history.return_value = sample_df
        mock_ticker_cls.return_value = mock_ticker_instance

        fetcher = StockDataFetcher("reliance.ns", period="20y")
        result_df = fetcher.fetch_data()

        # Ticker should be normalized to uppercase and passed to yfinance
        mock_ticker_cls.assert_called_once_with("RELIANCE.NS")
        mock_ticker_instance.history.assert_called_once_with(
            start=expected_20y_start.isoformat(),
            end=expected_yf_end,
            interval="1d",
            actions=False,
        )

        # Verify DataFrame structure and timezone-naive daily Date index
        self.assertIsInstance(result_df, pd.DataFrame)
        self.assertEqual(len(result_df), 6)
        self.assertIsInstance(result_df.index, pd.DatetimeIndex)
        self.assertIsNone(result_df.index.tz)
        self.assertEqual(result_df.index.name, "Date")
        self.assertListEqual(
            list(result_df.columns), ["Open", "High", "Low", "Close", "Volume"]
        )

        # Verify actual date range detection when provider has fewer than 20 years
        summary = fetcher.get_data_summary()
        self.assertEqual(summary["requested_period"], "20y")
        self.assertEqual(summary["requested_start_date"], expected_20y_start)
        self.assertEqual(summary["actual_start_date"], sample_df.index[0].date())
        self.assertEqual(summary["actual_end_date"], sample_df.index[-1].date())
        self.assertEqual(summary["record_count"], 6)
        self.assertTrue(summary["is_partial_history"])

    @patch("src.stock_data_fetcher.yf.Ticker")
    def test_fetch_supported_periods_and_custom_dates(self, mock_ticker_cls: MagicMock) -> None:
        """Verify 1y, 5y, 10y, 20y periods and custom start/end date ranges."""
        for period in ("1y", "5y", "10y", "20y"):
            fetcher = StockDataFetcher("TCS.NS", period=period)
            self.assertEqual(fetcher.period, period)

        sample_df = _make_sample_ohlcv(start="2023-01-02", periods=10, tz=None)
        mock_ticker_instance = MagicMock()
        mock_ticker_instance.history.return_value = sample_df
        mock_ticker_cls.return_value = mock_ticker_instance

        custom_fetcher = StockDataFetcher(
            "INFY.NS",
            period=None,
            start_date="2023-01-02",
            end_date="2023-01-06",
        )
        df = custom_fetcher.fetch_data()

        # end_date="2023-01-06" must pass exclusive end="2023-01-07" to yfinance
        mock_ticker_instance.history.assert_called_once_with(
            start="2023-01-02",
            end="2023-01-07",
            interval="1d",
            actions=False,
        )
        # Rows after 2023-01-06 must be excluded
        self.assertLessEqual(df.index.max().date(), date(2023, 1, 6))
        self.assertEqual(custom_fetcher.get_default_filename(), "INFY_NS_2023-01-02_to_2023-01-06.csv")

    @patch("src.stock_data_fetcher.yf.Ticker")
    def test_handle_empty_data_raises_empty_stock_data_error(self, mock_ticker_cls: MagicMock) -> None:
        """Verify empty results from provider raise EmptyStockDataError with useful message."""
        mock_ticker_instance = MagicMock()
        mock_ticker_instance.history.return_value = pd.DataFrame()
        mock_ticker_cls.return_value = mock_ticker_instance

        fetcher = StockDataFetcher("INVALID123.NS", period="1y")
        with self.assertRaises(EmptyStockDataError) as ctx:
            fetcher.fetch_data()

        self.assertIn("INVALID123.NS", str(ctx.exception))

    @patch("src.stock_data_fetcher.yf.Ticker")
    def test_handle_network_error_raises_network_fetch_error(self, mock_ticker_cls: MagicMock) -> None:
        """Verify connection/API failures raise NetworkFetchError with helpful context."""
        mock_ticker_instance = MagicMock()
        mock_ticker_instance.history.side_effect = ConnectionError("DNS lookup failed")
        mock_ticker_cls.return_value = mock_ticker_instance

        fetcher = StockDataFetcher("RELIANCE.NS", period="1y")
        with self.assertRaises(NetworkFetchError) as ctx:
            fetcher.fetch_data()

        self.assertIn("RELIANCE.NS", str(ctx.exception))
        self.assertIn("DNS lookup failed", str(ctx.exception))

    def test_invalid_inputs_raise_value_error(self) -> None:
        """Verify invalid tickers, periods, date formats, and date ranges fail cleanly."""
        # Invalid symbols
        for bad_symbol in ("", "   ", "BAD SYMBOL", "TICKER!@#", None):
            with self.assertRaises(ValueError):
                StockDataFetcher(bad_symbol)  # type: ignore[arg-type]

        # Unsupported periods
        for bad_period in ("3y", "25y", "1m", "", True):
            with self.assertRaises(ValueError):
                StockDataFetcher("RELIANCE.NS", period=bad_period)  # type: ignore[arg-type]

        # Start date after end date
        with self.assertRaises(ValueError):
            StockDataFetcher(
                "RELIANCE.NS",
                period=None,
                start_date="2024-05-01",
                end_date="2024-01-01",
            )

        # Invalid date string format
        with self.assertRaises(ValueError):
            StockDataFetcher("RELIANCE.NS", period=None, start_date="01-05-2024")

        # Future start date
        future_date = (date.today() + timedelta(days=10)).isoformat()
        with self.assertRaises(ValueError):
            StockDataFetcher("RELIANCE.NS", period=None, start_date=future_date)

        # Neither period nor start_date supplied
        with self.assertRaises(ValueError):
            StockDataFetcher("RELIANCE.NS", period=None)

        # Saving before fetching any data
        fetcher = StockDataFetcher("RELIANCE.NS", period="1y")
        with self.assertRaises(ValueError):
            fetcher.save_to_csv()

    @patch("src.stock_data_fetcher.yf.Ticker")
    def test_save_and_load_csv_and_overwrite_protection(self, mock_ticker_cls: MagicMock) -> None:
        """Verify CSV creation, overwrite protection, and round-trip loading."""
        sample_df = _make_sample_ohlcv(start="2024-01-02", periods=5, tz="Asia/Kolkata")
        mock_ticker_instance = MagicMock()
        mock_ticker_instance.history.return_value = sample_df
        mock_ticker_cls.return_value = mock_ticker_instance

        with tempfile.TemporaryDirectory() as tmp_dir:
            data_dir = Path(tmp_dir)
            fetcher = StockDataFetcher("RELIANCE.NS", period="10y", data_dir=data_dir)
            fetched_df = fetcher.fetch_data()

            saved_path = fetcher.save_to_csv()
            self.assertEqual(saved_path.name, "RELIANCE_NS_10y.csv")
            self.assertTrue(saved_path.exists())

            # Default overwrite=False must block unintentional overwrite
            with self.assertRaises(FileExistsError):
                fetcher.save_to_csv()

            # Explicit overwrite=True should succeed
            overwritten_path = fetcher.save_to_csv(overwrite=True)
            self.assertEqual(overwritten_path, saved_path)

            # Load saved CSV using a fresh StockDataFetcher instance
            loader = StockDataFetcher("RELIANCE.NS", period="10y", data_dir=data_dir)
            loaded_df = loader.load_from_csv()

            pd.testing.assert_frame_equal(fetched_df, loaded_df, check_freq=False)
            self.assertEqual(loader.actual_start_date, fetched_df.index.min().date())
            self.assertEqual(loader.actual_end_date, fetched_df.index.max().date())

            # Missing CSV raises FileNotFoundError
            with self.assertRaises(FileNotFoundError):
                loader.load_from_csv("NON_EXISTENT.csv")

            # Empty CSV (header only) raises EmptyStockDataError
            empty_csv = data_dir / "empty.csv"
            empty_csv.write_text("Date,Open,High,Low,Close,Volume\n", encoding="utf-8")
            with self.assertRaises(EmptyStockDataError):
                loader.load_from_csv(empty_csv)

            # CSV missing Date column raises ValueError
            bad_csv = data_dir / "bad.csv"
            bad_csv.write_text("Open,Close\n100,105\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                loader.load_from_csv(bad_csv)

    def test_period_with_custom_end_date_and_leap_year_handling(self) -> None:
        """Verify period anchored to a custom end_date and Feb 29 leap-year fallback."""
        fetcher = StockDataFetcher("TCS.NS", period="1y", end_date="2024-02-29")
        self.assertEqual(fetcher.start_date, date(2023, 2, 28))
        self.assertEqual(fetcher.end_date, date(2024, 2, 29))

        # Integer and text period aliases normalize cleanly
        self.assertEqual(StockDataFetcher("INFY.NS", period=5).period, "5y")
        self.assertEqual(StockDataFetcher("INFY.NS", period="10 years").period, "10y")


if __name__ == "__main__":
    unittest.main()
