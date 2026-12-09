"""Historical stock data fetcher and local CSV storage module.

This module defines the ``StockDataFetcher`` class used in Phase 1 of the
Smart Stock Trend Analyzer project. It retrieves daily OHLCV (Open, High, Low,
Close, Volume) historical market data from Yahoo Finance via ``yfinance`` and
manages saving/loading datasets as local CSV files.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
import re
from typing import Any, Dict, Optional, Tuple, Union

import pandas as pd
import yfinance as yf

# Default directory where downloaded CSV datasets are stored:
# <project_root>/data/stock_data
DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "stock_data"

# Regex allowing standard Yahoo Finance tickers (e.g., RELIANCE.NS, BRK-B, ^NSEI)
_TICKER_PATTERN = re.compile(r"^[A-Za-z0-9.^=-]+$")

# Standard OHLCV columns kept in clean order when available
_STANDARD_COLUMNS = ["Open", "High", "Low", "Close", "Adj Close", "Volume"]


class StockDataFetcherError(Exception):
    """Base exception raised by StockDataFetcher for operational errors."""


class EmptyStockDataError(StockDataFetcherError, ValueError):
    """Raised when Yahoo Finance returns no rows for a symbol or date range."""


class NetworkFetchError(StockDataFetcherError, ConnectionError):
    """Raised when fetching stock data fails due to network or API issues."""


class StockDataFetcher:
    """Fetch daily historical stock data from Yahoo Finance and cache it as CSV.

    Attributes:
        symbol: Normalized uppercase Yahoo Finance ticker (e.g., ``RELIANCE.NS``).
        period: Canonical period string (``'1y'``, ``'5y'``, ``'10y'``, ``'20y'``)
            or ``None`` when initialized purely with custom dates.
        start_date: Requested start date (inclusive).
        end_date: Requested end date (inclusive).
        data_dir: Directory path used for saving and loading CSV files.
        data: Most recently fetched or loaded ``pandas.DataFrame``.
        actual_start_date: Earliest trading date actually present in ``data``.
        actual_end_date: Latest trading date actually present in ``data``.
    """

    # Supported preset lookback periods mapped to number of calendar years
    SUPPORTED_PERIODS: Dict[str, int] = {
        "1y": 1,
        "5y": 5,
        "10y": 10,
        "20y": 20,
    }

    def __init__(
        self,
        symbol: str,
        period: Optional[Union[str, int]] = "1y",
        start_date: Optional[Union[str, date, datetime]] = None,
        end_date: Optional[Union[str, date, datetime]] = None,
        data_dir: Union[str, Path] = DEFAULT_DATA_DIR,
    ) -> None:
        """Initialize the fetcher with a stock ticker and requested date range.

        Args:
            symbol: Stock ticker symbol (e.g., ``'RELIANCE.NS'``, ``'TCS.NS'``).
            period: Historical lookback period. Supports ``'1y'``, ``'5y'``,
                ``'10y'``, ``'20y'`` (or integers ``1``, ``5``, ``10``, ``20``).
                Pass ``None`` when specifying custom ``start_date``/``end_date``.
            start_date: Optional custom start date (``'YYYY-MM-DD'`` or ``date``).
            end_date: Optional custom end date (``'YYYY-MM-DD'`` or ``date``).
                Defaults to today's date when ``start_date`` is given alone.
            data_dir: Folder where CSV files will be saved and loaded.

        Raises:
            ValueError: If the symbol, period, or date range is invalid.
        """
        self.symbol = self._validate_symbol(symbol)
        self.data_dir = Path(data_dir)

        self.period: Optional[str] = None
        self.is_custom_range: bool = False
        self.start_date: date
        self.end_date: date

        self._configure_date_range(period=period, start_date=start_date, end_date=end_date)

        # Populated after fetch_data() or load_from_csv()
        self.data: Optional[pd.DataFrame] = None
        self.actual_start_date: Optional[date] = None
        self.actual_end_date: Optional[date] = None

    @staticmethod
    def _validate_symbol(symbol: str) -> str:
        """Validate and normalize a Yahoo Finance ticker symbol."""
        if not isinstance(symbol, str):
            raise ValueError("Stock symbol must be a non-empty string.")

        cleaned = symbol.strip().upper()
        if not cleaned:
            raise ValueError("Stock symbol cannot be empty.")

        if not _TICKER_PATTERN.match(cleaned):
            raise ValueError(
                f"Invalid stock symbol '{symbol}'. Use letters, digits, or standard "
                "ticker characters like '.' (e.g., 'RELIANCE.NS') without spaces."
            )
        return cleaned

    @classmethod
    def normalize_period(cls, period: Union[str, int]) -> str:
        """Normalize user period input into canonical form ('1y', '5y', '10y', '20y')."""
        if isinstance(period, bool):
            raise ValueError("Period cannot be a boolean value.")

        if isinstance(period, int):
            candidate = f"{period}y"
        elif isinstance(period, str):
            raw = period.strip().lower()
            # Allow beginner-friendly aliases such as "1 year", "10 years", "5"
            raw = raw.replace("years", "y").replace("year", "y").replace(" ", "")
            candidate = f"{raw}y" if raw.isdigit() else raw
        else:
            raise ValueError(
                "Period must be a string or integer such as '1y', '5y', '10y', or '20y'."
            )

        if candidate not in cls.SUPPORTED_PERIODS:
            supported = ", ".join(cls.SUPPORTED_PERIODS.keys())
            raise ValueError(
                f"Unsupported period '{period}'. Supported periods are: {supported}."
            )
        return candidate

    @staticmethod
    def _parse_date(value: Union[str, date, datetime], field_name: str) -> date:
        """Parse a date string ('YYYY-MM-DD'), datetime, or date into a date object."""
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, str):
            text = value.strip()
            try:
                return datetime.strptime(text, "%Y-%m-%d").date()
            except ValueError as exc:
                raise ValueError(
                    f"Invalid {field_name} '{value}'. Expected format 'YYYY-MM-DD'."
                ) from exc

        raise ValueError(
            f"Invalid {field_name} type ({type(value).__name__}). "
            "Expected 'YYYY-MM-DD' string or datetime.date."
        )

    @staticmethod
    def _subtract_years(reference_date: date, years: int) -> date:
        """Subtract N calendar years from reference_date without hardcoding years.

        Handles leap days (Feb 29) by falling back to Feb 28 in non-leap years.
        """
        target_year = reference_date.year - years
        try:
            return reference_date.replace(year=target_year)
        except ValueError:
            # Feb 29 -> Feb 28 when target_year is not a leap year
            return reference_date.replace(year=target_year, day=28)

    def _configure_date_range(
        self,
        period: Optional[Union[str, int]],
        start_date: Optional[Union[str, date, datetime]],
        end_date: Optional[Union[str, date, datetime]],
    ) -> None:
        """Validate and compute start_date and end_date dynamically."""
        today = date.today()

        # Case 1: Custom date range (start_date provided)
        if start_date is not None:
            parsed_start = self._parse_date(start_date, "start_date")
            parsed_end = (
                self._parse_date(end_date, "end_date")
                if end_date is not None
                else today
            )

            if parsed_start > parsed_end:
                raise ValueError(
                    f"Invalid date range: start_date ({parsed_start}) cannot be after "
                    f"end_date ({parsed_end})."
                )
            if parsed_start > today:
                raise ValueError(
                    f"Invalid start_date ({parsed_start}): cannot be in the future."
                )
            if parsed_end > today:
                raise ValueError(
                    f"Invalid end_date ({parsed_end}): cannot be in the future."
                )

            self.period = None
            self.is_custom_range = True
            self.start_date = parsed_start
            self.end_date = parsed_end
            return

        # Case 2: end_date provided without start_date
        if end_date is not None:
            if period is None:
                raise ValueError(
                    "start_date is required when end_date is provided without a period."
                )
            canonical_period = self.normalize_period(period)
            parsed_end = self._parse_date(end_date, "end_date")
            if parsed_end > today:
                raise ValueError(
                    f"Invalid end_date ({parsed_end}): cannot be in the future."
                )

            years = self.SUPPORTED_PERIODS[canonical_period]
            self.period = canonical_period
            self.is_custom_range = True
            self.end_date = parsed_end
            self.start_date = self._subtract_years(parsed_end, years)
            return

        # Case 3: Standard preset period (1y, 5y, 10y, 20y) anchored dynamically to today
        if period is None:
            raise ValueError(
                "Either a period ('1y', '5y', '10y', '20y') or a custom start_date "
                "must be provided."
            )

        canonical_period = self.normalize_period(period)
        years = self.SUPPORTED_PERIODS[canonical_period]

        self.period = canonical_period
        self.is_custom_range = False
        self.end_date = today
        # Dynamically calculate start date relative to current date (never hardcoded)
        self.start_date = self._subtract_years(today, years)

    @property
    def actual_date_range(self) -> Optional[Tuple[date, date]]:
        """Return (actual_start_date, actual_end_date) if data is available."""
        if self.actual_start_date is None or self.actual_end_date is None:
            return None
        return (self.actual_start_date, self.actual_end_date)

    @property
    def record_count(self) -> int:
        """Return the number of daily records currently held in memory."""
        return len(self.data) if self.data is not None else 0

    def fetch_data(
        self,
        period: Optional[Union[str, int]] = None,
        start_date: Optional[Union[str, date, datetime]] = None,
        end_date: Optional[Union[str, date, datetime]] = None,
    ) -> pd.DataFrame:
        """Fetch daily historical stock data from Yahoo Finance.

        Optionally overrides the instance's period or custom date range for this call.

        Args:
            period: Optional period override (``'1y'``, ``'5y'``, ``'10y'``, ``'20y'``).
            start_date: Optional custom start date override (``'YYYY-MM-DD'`` or ``date``).
            end_date: Optional custom end date override (``'YYYY-MM-DD'`` or ``date``).

        Returns:
            A cleaned ``pandas.DataFrame`` indexed by daily ``Date`` (timezone-naive).

        Raises:
            ValueError: If overridden date parameters are invalid.
            EmptyStockDataError: If no data is returned (e.g., invalid ticker or
                non-trading date range).
            NetworkFetchError: If a network, timeout, or Yahoo API transport error occurs.
        """
        if period is not None or start_date is not None or end_date is not None:
            effective_period = (
                period
                if period is not None
                else (None if start_date is not None else self.period)
            )
            self._configure_date_range(
                period=effective_period, start_date=start_date, end_date=end_date
            )

        # IMPORTANT: yfinance treats the `end` parameter as EXCLUSIVE ([start, end)).
        # Adding 1 day ensures the requested end_date (including today's latest
        # available trading session) is included in the returned dataset.
        yf_start = self.start_date.isoformat()
        yf_end = (self.end_date + timedelta(days=1)).isoformat()

        raw_df = self._download_from_yfinance(yf_start, yf_end)
        cleaned_df = self._clean_dataframe(raw_df)

        if cleaned_df.empty:
            raise EmptyStockDataError(
                f"No historical data found for symbol '{self.symbol}' between "
                f"{self.start_date} and {self.end_date}. Please check that the "
                "ticker symbol is valid on Yahoo Finance (for NSE stocks, append '.NS', "
                "e.g., 'RELIANCE.NS') and that trading occurred during this range."
            )

        self._update_loaded_data(cleaned_df)
        return self.data.copy()

    def _download_from_yfinance(self, start_str: str, end_str: str) -> pd.DataFrame:
        """Invoke yfinance for daily ('1d') bars while surfacing network errors."""
        # yfinance 1.x hides network/API exceptions by default and returns an empty
        # DataFrame. Temporarily disable hide_exceptions when available so real
        # network failures can be reported clearly to the user.
        yf_config = getattr(yf, "config", None)
        debug_cfg = getattr(yf_config, "debug", None) if yf_config is not None else None
        had_hide_setting = debug_cfg is not None and hasattr(debug_cfg, "hide_exceptions")
        prev_hide_setting = getattr(debug_cfg, "hide_exceptions", True) if had_hide_setting else True

        if had_hide_setting:
            debug_cfg.hide_exceptions = False

        try:
            ticker = yf.Ticker(self.symbol)
            # interval="1d" strictly requests daily historical prices
            raw_df = ticker.history(
                start=start_str,
                end=end_str,
                interval="1d",
                actions=False,
            )
        except Exception as exc:
            exc_name = type(exc).__name__
            exc_text = str(exc)

            # Map Yahoo "missing prices / invalid ticker" errors cleanly
            if "PricesMissing" in exc_name or "No data found" in exc_text or "404" in exc_text:
                raise EmptyStockDataError(
                    f"No historical data found for symbol '{self.symbol}' between "
                    f"{self.start_date} and {self.end_date}. Verify the ticker symbol "
                    "on Yahoo Finance (e.g., 'RELIANCE.NS')."
                ) from exc

            if "RateLimit" in exc_name or "Too Many Requests" in exc_text or "429" in exc_text:
                raise NetworkFetchError(
                    f"Yahoo Finance rate limit reached while fetching '{self.symbol}'. "
                    "Please wait a moment and try again."
                ) from exc

            # Treat connection, DNS, SSL, timeout, and HTTP errors as network failures
            raise NetworkFetchError(
                f"Network or API error while fetching '{self.symbol}' from Yahoo Finance: "
                f"{exc_text or exc_name}. Please check your internet connection."
            ) from exc
        finally:
            if had_hide_setting:
                debug_cfg.hide_exceptions = prev_hide_setting

        if raw_df is None or not isinstance(raw_df, pd.DataFrame):
            raise EmptyStockDataError(
                f"Yahoo Finance did not return a valid DataFrame for '{self.symbol}'."
            )
        return raw_df

    def _clean_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Standardize the fetched DataFrame index, columns, and date bounds."""
        if df.empty:
            return pd.DataFrame()

        cleaned = df.copy()

        # Support DataFrames where Date arrived as a regular column instead of the index
        if "Date" in cleaned.columns and not isinstance(cleaned.index, pd.DatetimeIndex):
            cleaned = cleaned.set_index("Date")

        # Handle MultiIndex columns if produced by external/mocked yf.download calls
        if isinstance(cleaned.columns, pd.MultiIndex):
            cleaned.columns = cleaned.columns.get_level_values(0)

        cleaned.index = pd.to_datetime(cleaned.index)

        # Strip exchange timezone (e.g., Asia/Kolkata) so CSV exports and date
        # comparisons remain clean and timezone-independent
        if cleaned.index.tz is not None:
            cleaned.index = cleaned.index.tz_localize(None)

        # Normalize timestamps to midnight (YYYY-MM-DD) for daily bars
        cleaned.index = cleaned.index.normalize()
        cleaned.index.name = "Date"

        # Sort chronologically and remove any duplicate dates
        cleaned = cleaned.sort_index()
        cleaned = cleaned[~cleaned.index.duplicated(keep="last")]

        # Remove completely empty rows
        cleaned = cleaned.dropna(how="all")

        # Ensure dates respect requested bounds (when custom historical end_date is
        # before today, trim strictly to end_date; for today, allow exchange TZ offset)
        mask = cleaned.index.date >= self.start_date
        if self.end_date < date.today():
            mask = mask & (cleaned.index.date <= self.end_date)
        cleaned = cleaned.loc[mask]

        # Put standard OHLCV columns first while keeping any extra columns
        ordered_cols = [col for col in _STANDARD_COLUMNS if col in cleaned.columns]
        extra_cols = [col for col in cleaned.columns if col not in ordered_cols]
        cleaned = cleaned[ordered_cols + extra_cols]

        return cleaned

    def _update_loaded_data(self, df: pd.DataFrame) -> None:
        """Store DataFrame and update detected actual date range."""
        self.data = df
        self.actual_start_date = df.index.min().date()
        self.actual_end_date = df.index.max().date()

    def get_default_filename(self) -> str:
        """Return a descriptive CSV filename, e.g. 'RELIANCE_NS_10y.csv'."""
        safe_symbol = re.sub(r"[^A-Za-z0-9]+", "_", self.symbol).strip("_")
        if self.period and not self.is_custom_range:
            range_tag = self.period
        else:
            range_tag = f"{self.start_date.isoformat()}_to_{self.end_date.isoformat()}"
        return f"{safe_symbol}_{range_tag}.csv"

    def get_csv_path(self, filename: Optional[Union[str, Path]] = None) -> Path:
        """Resolve the full path inside data_dir (or absolute path if provided)."""
        if filename is None:
            return self.data_dir / self.get_default_filename()

        candidate = Path(filename)
        if candidate.is_absolute():
            return candidate
        return self.data_dir / candidate

    def save_to_csv(
        self,
        data: Optional[pd.DataFrame] = None,
        filename: Optional[Union[str, Path]] = None,
        overwrite: bool = False,
    ) -> Path:
        """Save fetched stock data to a CSV file inside data/stock_data/.

        Args:
            data: Optional DataFrame to save. Uses ``self.data`` when omitted.
            filename: Optional custom filename or absolute path. Defaults to
                ``<SYMBOL>_<PERIOD>.csv`` (e.g., ``RELIANCE_NS_10y.csv``).
            overwrite: If ``False`` (default), raises ``FileExistsError`` when the
                target file already exists so existing datasets are not overwritten
                unintentionally.

        Returns:
            ``Path`` to the written CSV file.

        Raises:
            ValueError: If there is no non-empty data to save.
            FileExistsError: If the target CSV already exists and ``overwrite=False``.
        """
        df_to_save = data if data is not None else self.data
        if df_to_save is None or df_to_save.empty:
            raise ValueError(
                "No stock data available to save. Call fetch_data() first or pass a "
                "non-empty DataFrame."
            )

        target_path = self.get_csv_path(filename)
        if target_path.exists() and not overwrite:
            raise FileExistsError(
                f"Dataset '{target_path}' already exists. Inspect it or pass "
                "overwrite=True if replacing it is appropriate."
            )

        target_path.parent.mkdir(parents=True, exist_ok=True)
        df_to_save.to_csv(target_path, index=True, index_label="Date")
        return target_path

    def load_from_csv(
        self,
        filename: Optional[Union[str, Path]] = None,
    ) -> pd.DataFrame:
        """Load previously saved stock data from a CSV file.

        Args:
            filename: Optional filename inside ``data_dir`` or a file path.
                Defaults to ``self.get_default_filename()``.

        Returns:
            A ``pandas.DataFrame`` indexed by ``Date``.

        Raises:
            FileNotFoundError: If the CSV file does not exist.
            EmptyStockDataError: If the CSV file contains no records.
            ValueError: If the CSV file is missing a valid ``Date`` column.
        """
        if filename is not None and Path(filename).exists():
            source_path = Path(filename)
        else:
            source_path = self.get_csv_path(filename)

        if not source_path.exists():
            raise FileNotFoundError(
                f"Saved stock dataset not found at '{source_path}'."
            )

        loaded_df = pd.read_csv(source_path)
        if loaded_df.empty:
            raise EmptyStockDataError(f"CSV file '{source_path}' contains no stock rows.")

        if "Date" not in loaded_df.columns:
            raise ValueError(
                f"CSV file '{source_path}' is missing the required 'Date' column."
            )

        loaded_df["Date"] = pd.to_datetime(loaded_df["Date"])
        loaded_df = loaded_df.set_index("Date").sort_index()
        loaded_df.index = loaded_df.index.normalize()
        loaded_df.index.name = "Date"

        self._update_loaded_data(loaded_df)
        return self.data.copy()

    def get_data_summary(self) -> Dict[str, Any]:
        """Return metadata comparing requested range with actual returned data."""
        is_partial = False
        if self.actual_start_date is not None:
            # Allow a small calendar buffer (~10 days) for initial weekends/holidays
            is_partial = (self.actual_start_date - self.start_date).days > 10

        return {
            "symbol": self.symbol,
            "requested_period": self.period or "custom",
            "requested_start_date": self.start_date,
            "requested_end_date": self.end_date,
            "actual_start_date": self.actual_start_date,
            "actual_end_date": self.actual_end_date,
            "record_count": self.record_count,
            "is_partial_history": is_partial,
        }
