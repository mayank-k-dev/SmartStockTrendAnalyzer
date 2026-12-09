"""Persistent SQLite and CSV storage module for Phase 6.

This module defines ``StockStorage``, which manages persistent storage in a
configurable SQLite database using Python's built-in ``sqlite3`` library along
with safe CSV export helpers.

Tables managed:
1. ``stock_prices``          — Daily OHLCV history keyed by ``(symbol, date)``
2. ``analysis_results``      — Saved Phase 2 single-stock analytics & trend summaries
3. ``comparison_results``    — Saved Phase 4 multi-stock comparison summaries
4. ``portfolio_simulations`` — Saved Phase 5 hypothetical portfolio inputs & outputs

Security and data-integrity safeguards:
- All SQL statements use parameterized ``?`` placeholders (never string concatenation).
- Existing ``stock_prices`` rows are NOT silently overwritten; callers choose
  ``on_duplicate='skip'`` (default), ``'replace'``, or ``'error'``.
- CSV exports do not overwrite existing files unless ``overwrite=True``.
- Never stores credentials or API keys.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional, Tuple, Union

import pandas as pd

from src.data_preprocessor import StockDataPreprocessor
from src.portfolio_simulator import PortfolioSimulationResult
from src.stock_comparator import ComparisonResult
from src.stock_data_fetcher import StockDataFetcher
from src.trend_classifier import TrendClassification

# Default SQLite database path inside data/
DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "smart_stock_analyzer.db"


class StorageError(Exception):
    """Base exception raised for SQLite or CSV storage failures."""


class DuplicateRecordError(StorageError):
    """Raised when duplicate database records are encountered under 'error' policy."""


class RecordNotFoundError(StorageError, LookupError):
    """Raised when requested stock or simulation records are not found in storage."""


class StockStorage:
    """Manage SQLite persistence and CSV exports for Smart Stock Trend Analyzer."""

    VALID_DUPLICATE_POLICIES = {"skip", "replace", "error"}

    def __init__(self, db_path: Union[str, Path] = DEFAULT_DB_PATH) -> None:
        """Initialize storage and ensure database tables exist.

        Args:
            db_path: Path to the SQLite database file (created automatically if
                missing). Pass ``':memory:'`` only if persistence across separate
                connections is not required; file paths are recommended.
        """
        if isinstance(db_path, str) and not db_path.strip():
            raise ValueError("db_path cannot be an empty string.")
        if str(db_path).strip() == ":memory:":
            raise ValueError(
                "Please supply a file path for db_path (':memory:' is not supported "
                "because connections are opened and closed per operation)."
            )

        self.db_path = Path(db_path)
        self.initialize_database()

    def _connect(self) -> sqlite3.Connection:
        """Open a SQLite connection to the configured database path."""
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            return conn
        except (sqlite3.Error, OSError) as exc:
            raise StorageError(
                f"Failed to connect to SQLite database '{self.db_path}': {exc}"
            ) from exc

    @staticmethod
    def _utc_now_iso() -> str:
        """Return a UTC ISO-8601 timestamp string for audit metadata."""
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def initialize_database(self) -> None:
        """Create required SQLite tables if they do not already exist."""
        ddl_statements = (
            """
            CREATE TABLE IF NOT EXISTS stock_prices (
                symbol TEXT NOT NULL,
                date TEXT NOT NULL,
                open REAL NOT NULL,
                high REAL NOT NULL,
                low REAL NOT NULL,
                close REAL NOT NULL,
                adj_close REAL,
                volume INTEGER,
                data_source TEXT NOT NULL DEFAULT 'unknown',
                saved_at TEXT NOT NULL,
                PRIMARY KEY (symbol, date)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS analysis_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                data_source TEXT NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                trading_days INTEGER NOT NULL,
                latest_close REAL NOT NULL,
                latest_daily_return REAL,
                cumulative_return REAL,
                sma_20 REAL,
                sma_50 REAL,
                rolling_volatility REAL,
                annualized_volatility REAL,
                volatility_window INTEGER NOT NULL,
                trend_label TEXT NOT NULL,
                trend_reason TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS comparison_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbols_json TEXT NOT NULL,
                common_start_date TEXT NOT NULL,
                common_end_date TEXT NOT NULL,
                common_trading_days INTEGER NOT NULL,
                volatility_method TEXT NOT NULL,
                summary_table_json TEXT NOT NULL,
                notes_json TEXT NOT NULL,
                data_sources_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS portfolio_simulations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbols_json TEXT NOT NULL,
                allocations_json TEXT NOT NULL,
                initial_investment REAL NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                trading_days INTEGER NOT NULL,
                final_value REAL NOT NULL,
                profit_or_loss REAL NOT NULL,
                total_return REAL NOT NULL,
                benchmark_final_value REAL NOT NULL,
                benchmark_profit_or_loss REAL NOT NULL,
                benchmark_total_return REAL NOT NULL,
                excess_return_vs_benchmark REAL NOT NULL,
                breakdown_json TEXT NOT NULL,
                assumptions_json TEXT NOT NULL,
                data_sources_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
        )

        conn = self._connect()
        try:
            with conn:
                for stmt in ddl_statements:
                    conn.execute(stmt)
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to initialize SQLite tables: {exc}") from exc
        finally:
            conn.close()

    def list_tables(self) -> List[str]:
        """Return the user-defined table names present in the SQLite database."""
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
            return [str(row["name"]) for row in rows]
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to list database tables: {exc}") from exc
        finally:
            conn.close()

    def save_stock_data(
        self,
        symbol: str,
        df: pd.DataFrame,
        data_source: str = "unknown",
        on_duplicate: str = "skip",
    ) -> Dict[str, int]:
        """Save historical daily stock records to ``stock_prices`` safely.

        Args:
            symbol: Stock ticker symbol (e.g., ``'RELIANCE.NS'``).
            df: OHLCV DataFrame (never modified by this method).
            data_source: Label describing origin (e.g., ``'Live Yahoo Finance'``).
            on_duplicate: Behavior when ``(symbol, date)`` already exists:
                - ``'skip'`` (default): keeps existing rows unchanged without overwriting.
                - ``'replace'``: updates existing rows explicitly.
                - ``'error'``: raises ``DuplicateRecordError`` if any row already exists.

        Returns:
            Dictionary with counts ``{'inserted': int, 'skipped': int, 'updated': int}``.
        """
        clean_symbol = StockDataFetcher._validate_symbol(symbol)
        if on_duplicate not in self.VALID_DUPLICATE_POLICIES:
            allowed = ", ".join(sorted(self.VALID_DUPLICATE_POLICIES))
            raise ValueError(
                f"Invalid on_duplicate policy '{on_duplicate}'. Choose from: {allowed}."
            )

        clean_df = StockDataPreprocessor().preprocess(df)
        saved_at = self._utc_now_iso()
        source_label = str(data_source).strip() or "unknown"

        rows_to_save: List[Tuple[Any, ...]] = []
        has_adj_close = "Adj Close" in clean_df.columns
        for dt_idx, row in clean_df.iterrows():
            date_str = pd.Timestamp(dt_idx).strftime("%Y-%m-%d")
            adj_val = (
                float(row["Adj Close"])
                if has_adj_close and pd.notna(row["Adj Close"])
                else None
            )
            vol_val = int(row["Volume"]) if pd.notna(row["Volume"]) else None
            rows_to_save.append(
                (
                    clean_symbol,
                    date_str,
                    float(row["Open"]),
                    float(row["High"]),
                    float(row["Low"]),
                    float(row["Close"]),
                    adj_val,
                    vol_val,
                    source_label,
                    saved_at,
                )
            )

        conn = self._connect()
        try:
            with conn:
                existing_dates = {
                    row["date"]
                    for row in conn.execute(
                        "SELECT date FROM stock_prices WHERE symbol = ?",
                        (clean_symbol,),
                    ).fetchall()
                }

                incoming_dates = [r[1] for r in rows_to_save]
                overlap_count = sum(1 for d in incoming_dates if d in existing_dates)

                if on_duplicate == "error" and overlap_count > 0:
                    raise DuplicateRecordError(
                        f"Found {overlap_count} existing record(s) for '{clean_symbol}' "
                        "in SQLite storage. Use on_duplicate='skip' or 'replace'."
                    )

                if on_duplicate == "skip":
                    sql = """
                        INSERT OR IGNORE INTO stock_prices (
                            symbol, date, open, high, low, close, adj_close,
                            volume, data_source, saved_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                    conn.executemany(sql, rows_to_save)
                    inserted = len(rows_to_save) - overlap_count
                    return {"inserted": inserted, "skipped": overlap_count, "updated": 0}

                # Explicit replace mode
                sql = """
                    INSERT INTO stock_prices (
                        symbol, date, open, high, low, close, adj_close,
                        volume, data_source, saved_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(symbol, date) DO UPDATE SET
                        open = excluded.open,
                        high = excluded.high,
                        low = excluded.low,
                        close = excluded.close,
                        adj_close = excluded.adj_close,
                        volume = excluded.volume,
                        data_source = excluded.data_source,
                        saved_at = excluded.saved_at
                """
                conn.executemany(sql, rows_to_save)
                inserted = len(rows_to_save) - overlap_count
                return {"inserted": inserted, "skipped": 0, "updated": overlap_count}
        except DuplicateRecordError:
            raise
        except sqlite3.Error as exc:
            raise StorageError(
                f"Failed to save stock records for '{clean_symbol}': {exc}"
            ) from exc
        finally:
            conn.close()

    def load_stock_data(
        self,
        symbol: str,
        start_date: Optional[Union[str, date, datetime]] = None,
        end_date: Optional[Union[str, date, datetime]] = None,
    ) -> pd.DataFrame:
        """Load stored historical daily OHLCV records for a symbol from SQLite."""
        clean_symbol = StockDataFetcher._validate_symbol(symbol)
        parsed_start = (
            StockDataFetcher._parse_date(start_date, "start_date")
            if start_date is not None
            else None
        )
        parsed_end = (
            StockDataFetcher._parse_date(end_date, "end_date")
            if end_date is not None
            else None
        )
        if parsed_start is not None and parsed_end is not None and parsed_start > parsed_end:
            raise ValueError(
                f"Invalid date range: start_date ({parsed_start}) cannot exceed "
                f"end_date ({parsed_end})."
            )

        query = """
            SELECT date, open, high, low, close, adj_close, volume
            FROM stock_prices
            WHERE symbol = ?
        """
        params: List[Any] = [clean_symbol]

        if parsed_start is not None:
            query += " AND date >= ?"
            params.append(parsed_start.isoformat())
        if parsed_end is not None:
            query += " AND date <= ?"
            params.append(parsed_end.isoformat())

        query += " ORDER BY date ASC"

        conn = self._connect()
        try:
            rows = conn.execute(query, params).fetchall()
        except sqlite3.Error as exc:
            raise StorageError(
                f"Failed to load stock data for '{clean_symbol}': {exc}"
            ) from exc
        finally:
            conn.close()

        if not rows:
            raise RecordNotFoundError(
                f"No stored historical stock records found for '{clean_symbol}' "
                f"in database '{self.db_path}'."
            )

        df = pd.DataFrame(
            [dict(row) for row in rows]
        ).rename(
            columns={
                "date": "Date",
                "open": "Open",
                "high": "High",
                "low": "Low",
                "close": "Close",
                "adj_close": "Adj Close",
                "volume": "Volume",
            }
        )
        df["Date"] = pd.to_datetime(df["Date"])
        df = df.set_index("Date").sort_index()
        df.index.name = "Date"

        # Omit Adj Close column if all entries were NULL
        if df["Adj Close"].isna().all():
            df = df.drop(columns=["Adj Close"])

        return df

    def list_saved_stocks(self) -> List[Dict[str, Any]]:
        """Return summary metadata for every stock symbol stored in ``stock_prices``."""
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT
                    symbol,
                    COUNT(*) AS record_count,
                    MIN(date) AS start_date,
                    MAX(date) AS end_date,
                    MAX(data_source) AS data_source,
                    MAX(saved_at) AS last_saved_at
                FROM stock_prices
                GROUP BY symbol
                ORDER BY symbol ASC
                """
            ).fetchall()
            return [dict(row) for row in rows]
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to query stored stocks: {exc}") from exc
        finally:
            conn.close()

    def save_analysis_result(
        self,
        symbol: str,
        analytics_summary: Dict[str, Any],
        trend_result: Optional[TrendClassification] = None,
        data_source: str = "unknown",
    ) -> int:
        """Persist a single-stock Phase 2 analytics & trend summary to SQLite."""
        clean_symbol = StockDataFetcher._validate_symbol(symbol)
        if not isinstance(analytics_summary, dict) or not analytics_summary:
            raise ValueError("analytics_summary must be a non-empty dictionary.")

        required_keys = (
            "start_date",
            "end_date",
            "total_trading_days",
            "latest_close",
            "volatility_window",
        )
        missing = [k for k in required_keys if k not in analytics_summary]
        if missing:
            raise ValueError(
                f"analytics_summary is missing required field(s): {', '.join(missing)}."
            )

        trend_label = trend_result.label if trend_result is not None else "Unavailable"
        trend_reason = (
            trend_result.reason
            if trend_result is not None
            else "Trend classification was not supplied."
        )

        conn = self._connect()
        try:
            with conn:
                cursor = conn.execute(
                    """
                    INSERT INTO analysis_results (
                        symbol, data_source, start_date, end_date, trading_days,
                        latest_close, latest_daily_return, cumulative_return,
                        sma_20, sma_50, rolling_volatility, annualized_volatility,
                        volatility_window, trend_label, trend_reason, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        clean_symbol,
                        str(data_source).strip() or "unknown",
                        str(analytics_summary["start_date"]),
                        str(analytics_summary["end_date"]),
                        int(analytics_summary["total_trading_days"]),
                        float(analytics_summary["latest_close"]),
                        analytics_summary.get("latest_daily_return"),
                        analytics_summary.get("cumulative_return"),
                        analytics_summary.get("sma_20"),
                        analytics_summary.get("sma_50"),
                        analytics_summary.get("rolling_volatility"),
                        analytics_summary.get("annualized_volatility"),
                        int(analytics_summary["volatility_window"]),
                        trend_label,
                        trend_reason,
                        self._utc_now_iso(),
                    ),
                )
                return int(cursor.lastrowid)
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to save analysis result: {exc}") from exc
        finally:
            conn.close()

    def get_analysis_results(
        self,
        symbol: Optional[str] = None,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Retrieve saved single-stock analysis runs ordered newest first."""
        if limit <= 0:
            raise ValueError("limit must be a positive integer.")

        params: List[Any] = []
        query = "SELECT * FROM analysis_results"
        if symbol is not None:
            clean_symbol = StockDataFetcher._validate_symbol(symbol)
            query += " WHERE symbol = ?"
            params.append(clean_symbol)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(int(limit))

        conn = self._connect()
        try:
            rows = conn.execute(query, params).fetchall()
            return [dict(row) for row in rows]
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to retrieve analysis results: {exc}") from exc
        finally:
            conn.close()

    def save_comparison_result(
        self,
        result: ComparisonResult,
        data_sources: Optional[Dict[str, str]] = None,
    ) -> int:
        """Persist a Phase 4 ``ComparisonResult`` summary to SQLite."""
        if not isinstance(result, ComparisonResult):
            raise ValueError("result must be a ComparisonResult instance.")

        table_records = result.summary_table.copy()
        for col in ("Start_Date", "End_Date", "Original_Start_Date", "Original_End_Date"):
            if col in table_records.columns:
                table_records[col] = table_records[col].astype(str)

        conn = self._connect()
        try:
            with conn:
                cursor = conn.execute(
                    """
                    INSERT INTO comparison_results (
                        symbols_json, common_start_date, common_end_date,
                        common_trading_days, volatility_method,
                        summary_table_json, notes_json, data_sources_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        json.dumps(list(result.symbols)),
                        result.common_start_date.isoformat(),
                        result.common_end_date.isoformat(),
                        int(result.common_trading_days),
                        result.volatility_method,
                        table_records.to_json(orient="records"),
                        json.dumps(list(result.notes)),
                        json.dumps(data_sources or {}),
                        self._utc_now_iso(),
                    ),
                )
                return int(cursor.lastrowid)
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to save comparison result: {exc}") from exc
        finally:
            conn.close()

    def get_comparison_results(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Retrieve saved multi-stock comparison summaries ordered newest first."""
        if limit <= 0:
            raise ValueError("limit must be a positive integer.")

        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM comparison_results ORDER BY id DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to retrieve comparison results: {exc}") from exc
        finally:
            conn.close()

        parsed: List[Dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["symbols"] = json.loads(item.pop("symbols_json"))
            item["summary_table"] = json.loads(item.pop("summary_table_json"))
            item["notes"] = json.loads(item.pop("notes_json"))
            item["data_sources"] = json.loads(item.pop("data_sources_json"))
            parsed.append(item)
        return parsed

    def save_portfolio_simulation(
        self,
        result: PortfolioSimulationResult,
        data_sources: Optional[Dict[str, str]] = None,
    ) -> int:
        """Persist a Phase 5 ``PortfolioSimulationResult`` summary to SQLite."""
        if not isinstance(result, PortfolioSimulationResult):
            raise ValueError("result must be a PortfolioSimulationResult instance.")

        conn = self._connect()
        try:
            with conn:
                cursor = conn.execute(
                    """
                    INSERT INTO portfolio_simulations (
                        symbols_json, allocations_json, initial_investment,
                        start_date, end_date, trading_days,
                        final_value, profit_or_loss, total_return,
                        benchmark_final_value, benchmark_profit_or_loss,
                        benchmark_total_return, excess_return_vs_benchmark,
                        breakdown_json, assumptions_json, data_sources_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        json.dumps(list(result.symbols)),
                        json.dumps(result.allocations_pct),
                        float(result.initial_investment),
                        result.start_date.isoformat(),
                        result.end_date.isoformat(),
                        int(result.trading_days),
                        float(result.final_value),
                        float(result.profit_or_loss),
                        float(result.total_return),
                        float(result.benchmark_final_value),
                        float(result.benchmark_profit_or_loss),
                        float(result.benchmark_total_return),
                        float(result.excess_return_vs_benchmark),
                        result.allocation_breakdown.to_json(orient="records"),
                        json.dumps(list(result.assumptions)),
                        json.dumps(data_sources or {}),
                        self._utc_now_iso(),
                    ),
                )
                return int(cursor.lastrowid)
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to save portfolio simulation: {exc}") from exc
        finally:
            conn.close()

    def get_portfolio_simulations(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Retrieve saved hypothetical portfolio simulations ordered newest first."""
        if limit <= 0:
            raise ValueError("limit must be a positive integer.")

        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM portfolio_simulations ORDER BY id DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
        except sqlite3.Error as exc:
            raise StorageError(
                f"Failed to retrieve portfolio simulations: {exc}"
            ) from exc
        finally:
            conn.close()

        parsed: List[Dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["symbols"] = json.loads(item.pop("symbols_json"))
            item["allocations_pct"] = json.loads(item.pop("allocations_json"))
            item["allocation_breakdown"] = json.loads(item.pop("breakdown_json"))
            item["assumptions"] = json.loads(item.pop("assumptions_json"))
            item["data_sources"] = json.loads(item.pop("data_sources_json"))
            parsed.append(item)
        return parsed

    @staticmethod
    def export_dataframe_to_csv(
        df: pd.DataFrame,
        output_path: Union[str, Path],
        include_index: bool = True,
        overwrite: bool = False,
    ) -> Path:
        """Export a DataFrame to CSV safely without silently overwriting files."""
        if not isinstance(df, pd.DataFrame) or df.empty:
            raise ValueError("Cannot export CSV: DataFrame must be non-empty.")
        if isinstance(output_path, str) and not output_path.strip():
            raise ValueError("output_path cannot be empty.")

        target = Path(output_path)
        if target.exists() and not overwrite:
            raise FileExistsError(
                f"CSV file '{target}' already exists. Pass overwrite=True to replace it."
            )

        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(target, index=include_index)
            return target
        except OSError as exc:
            raise StorageError(f"Failed to write CSV file '{target}': {exc}") from exc

    def export_stock_data_to_csv(
        self,
        symbol: str,
        output_path: Union[str, Path],
        start_date: Optional[Union[str, date, datetime]] = None,
        end_date: Optional[Union[str, date, datetime]] = None,
        overwrite: bool = False,
    ) -> Path:
        """Load stored stock records from SQLite and export them to a CSV file."""
        df = self.load_stock_data(symbol=symbol, start_date=start_date, end_date=end_date)
        return self.export_dataframe_to_csv(
            df, output_path=output_path, include_index=True, overwrite=overwrite
        )
