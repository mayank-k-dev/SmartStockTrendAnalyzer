"""Report generation module for Phase 6 (Markdown and plain text).

This module defines ``ReportGenerator``, which produces clean, explainable
reports from existing Phase 2, Phase 4, and Phase 5 results:
1. Single-stock analysis report
2. Multi-stock comparison report
3. Hypothetical portfolio simulation report

Safeguards:
- Never invents missing metrics; missing values are explicitly marked as unavailable.
- Never implies that historical analysis predicts future stock prices.
- Clearly labels portfolio simulations as strictly hypothetical historical exercises.
- Never overwrites an existing output file unless ``overwrite=True``.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import pandas as pd

from src.portfolio_simulator import PortfolioSimulationResult
from src.stock_comparator import ComparisonResult
from src.stock_data_fetcher import StockDataFetcher
from src.trend_classifier import TrendClassification, TrendClassifier


class ReportGenerationError(Exception):
    """Raised when saving or formatting a report fails."""


class ReportGenerator:
    """Generate Markdown or plain-text analytical reports from existing results."""

    SUPPORTED_FORMATS = {"markdown", "text"}

    STANDARD_LIMITATIONS: Tuple[str, ...] = (
        "All metrics summarize historical daily market data only and do NOT predict future prices or returns.",
        "Rule-based trend classifications reflect past moving-average relationships rather than buy/sell recommendations.",
        "Missing or short-window indicators are marked unavailable rather than estimated or fabricated.",
    )

    def __init__(self, default_format: str = "markdown") -> None:
        """Initialize the report generator with a default output format."""
        self.default_format = self._validate_format(default_format)

    @classmethod
    def _validate_format(cls, report_format: Optional[str]) -> str:
        """Validate report format ('markdown' or 'text')."""
        if report_format is None:
            return "markdown"
        if not isinstance(report_format, str):
            raise ValueError("report_format must be 'markdown' or 'text'.")
        cleaned = report_format.strip().lower()
        if cleaned in {"md", "markdown"}:
            return "markdown"
        if cleaned in {"txt", "text", "plain"}:
            return "text"
        raise ValueError(
            f"Unsupported report format '{report_format}'. Choose 'markdown' or 'text'."
        )

    @staticmethod
    def _timestamp_utc() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    @staticmethod
    def _fmt_num(value: Optional[float], decimals: int = 2) -> str:
        if value is None or pd.isna(value):
            return "Unavailable (insufficient data)"
        return f"{float(value):,.{decimals}f}"

    @staticmethod
    def _fmt_pct(value: Optional[float], decimals: int = 2) -> str:
        if value is None or pd.isna(value):
            return "Unavailable (insufficient data)"
        return f"{float(value) * 100:+.{decimals}f}%"

    @staticmethod
    def _fmt_vol_pct(value: Optional[float], decimals: int = 2) -> str:
        if value is None or pd.isna(value):
            return "Unavailable (insufficient data)"
        return f"{float(value) * 100:.{decimals}f}%"

    @staticmethod
    def _save_report(
        content: str,
        output_path: Optional[Union[str, Path]],
        overwrite: bool = False,
    ) -> None:
        """Write report content to disk only when output_path is explicitly provided."""
        if output_path is None:
            return
        if isinstance(output_path, str) and not output_path.strip():
            raise ValueError("output_path cannot be an empty string.")

        target = Path(output_path)
        if target.exists() and not overwrite:
            raise FileExistsError(
                f"Report file '{target}' already exists. Pass overwrite=True to replace it."
            )

        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        except OSError as exc:
            raise ReportGenerationError(
                f"Failed to write report to '{target}': {exc}"
            ) from exc

    @staticmethod
    def _heading(title: str, level: int, fmt: str) -> str:
        if fmt == "markdown":
            return f"{'#' * level} {title}"
        underline = "=" if level == 1 else "-"
        return f"{title}\n{underline * len(title)}"

    @staticmethod
    def _kv_table(rows: List[tuple[str, str]], fmt: str) -> str:
        if fmt == "markdown":
            lines = ["| Metric | Value |", "| :--- | :--- |"]
            for k, v in rows:
                lines.append(f"| {k} | {v} |")
            return "\n".join(lines)

        width = max(len(k) for k, _ in rows)
        return "\n".join(f"  {k:<{width}} : {v}" for k, v in rows)

    def generate_single_stock_report(
        self,
        symbol: str,
        analytics_summary: Dict[str, Any],
        trend_result: Optional[TrendClassification] = None,
        preprocessing_report: Optional[Dict[str, Any]] = None,
        data_source: str = "Unknown",
        report_format: Optional[str] = None,
        output_path: Optional[Union[str, Path]] = None,
        overwrite: bool = False,
    ) -> str:
        """Generate a readable report for a single-stock Phase 2 analysis."""
        clean_symbol = StockDataFetcher._validate_symbol(symbol)
        if not isinstance(analytics_summary, dict) or not analytics_summary:
            raise ValueError("analytics_summary must be a non-empty dictionary.")

        required_fields = ("start_date", "end_date", "total_trading_days", "latest_close")
        missing = [f for f in required_fields if f not in analytics_summary]
        if missing:
            raise ValueError(
                f"analytics_summary missing required field(s): {', '.join(missing)}."
            )

        fmt = self._validate_format(report_format or self.default_format)
        lines: List[str] = [
            self._heading(f"Stock Analysis Report: {clean_symbol}", 1, fmt),
            "",
            f"- Generated At: {self._timestamp_utc()}",
            f"- Data Source: {data_source}",
            f"- Period Covered: {analytics_summary['start_date']} to {analytics_summary['end_date']} "
            f"({analytics_summary['total_trading_days']} trading days)",
            "",
            self._heading("Core Analytics Summary", 2, fmt),
            "",
            self._kv_table(
                [
                    ("Latest Close Price", self._fmt_num(analytics_summary.get("latest_close"))),
                    ("Latest Daily Return", self._fmt_pct(analytics_summary.get("latest_daily_return"))),
                    ("Cumulative Return", self._fmt_pct(analytics_summary.get("cumulative_return"))),
                    ("20-Day SMA (SMA_20)", self._fmt_num(analytics_summary.get("sma_20"))),
                    ("50-Day SMA (SMA_50)", self._fmt_num(analytics_summary.get("sma_50"))),
                    ("20-Day Rolling Volatility", self._fmt_vol_pct(analytics_summary.get("rolling_volatility"))),
                    ("Annualized Volatility (252d)", self._fmt_vol_pct(analytics_summary.get("annualized_volatility"))),
                    ("Volatility Method", str(analytics_summary.get("volatility_method", "Unavailable"))),
                ],
                fmt,
            ),
            "",
            self._heading("Rule-Based Trend Classification", 2, fmt),
            "",
        ]

        if trend_result is not None:
            lines.extend(
                [
                    f"- Trend Label: {trend_result.label}",
                    f"- As-Of Date: {trend_result.as_of_date}",
                    f"- Explanation: {trend_result.reason}",
                    f"- Rule Used: {TrendClassifier.describe_rule(trend_result.sideways_threshold)}",
                ]
            )
        else:
            lines.append("- Trend Classification: Unavailable (trend analysis was not provided).")

        if preprocessing_report:
            lines.extend(
                [
                    "",
                    self._heading("Data Preprocessing Summary", 2, fmt),
                    "",
                    f"- Initial Rows: {preprocessing_report.get('initial_rows', 'N/A')}",
                    f"- Missing Rows Removed: {preprocessing_report.get('missing_rows_removed', 0)}",
                    f"- Duplicate Dates Removed: {preprocessing_report.get('duplicates_removed', 0)}",
                    f"- Valid Rows Retained: {preprocessing_report.get('final_rows', analytics_summary['total_trading_days'])}",
                ]
            )

        avail_notes = analytics_summary.get("availability", {}).get("notes", [])
        lines.extend(["", self._heading("Limitations & Disclaimer", 2, fmt), ""])
        for note in avail_notes:
            lines.append(f"- Indicator Availability: {note}")
        for item in self.STANDARD_LIMITATIONS:
            lines.append(f"- {item}")

        content = "\n".join(lines) + "\n"
        self._save_report(content, output_path=output_path, overwrite=overwrite)
        return content

    def generate_comparison_report(
        self,
        comparison_result: ComparisonResult,
        data_sources: Optional[Dict[str, str]] = None,
        report_format: Optional[str] = None,
        output_path: Optional[Union[str, Path]] = None,
        overwrite: bool = False,
    ) -> str:
        """Generate a readable report for a Phase 4 multi-stock comparison."""
        if not isinstance(comparison_result, ComparisonResult):
            raise ValueError("comparison_result must be a ComparisonResult instance.")

        fmt = self._validate_format(report_format or self.default_format)
        sources = data_sources or {}

        lines: List[str] = [
            self._heading(
                f"Multi-Stock Comparison Report: {', '.join(comparison_result.symbols)}",
                1,
                fmt,
            ),
            "",
            f"- Generated At: {self._timestamp_utc()}",
            f"- Common Comparison Period: {comparison_result.common_start_date} to "
            f"{comparison_result.common_end_date} ({comparison_result.common_trading_days} common trading days)",
            "- Normalization Method: Base = 100 on the first common trading date (raw share prices are not compared as equivalent).",
            f"- Volatility Method: {comparison_result.volatility_method}",
            "",
            self._heading("Data Sources", 2, fmt),
            "",
        ]
        for sym in comparison_result.symbols:
            lines.append(f"- {sym}: {sources.get(sym, 'Not specified')}")

        table_rows: List[Dict[str, str]] = []
        for _, row in comparison_result.summary_table.iterrows():
            table_rows.append(
                {
                    "Symbol": str(row["Symbol"]),
                    "Start Close": self._fmt_num(row["Start_Close"]),
                    "Latest Close": self._fmt_num(row["Latest_Close"]),
                    "Norm. End (Base=100)": self._fmt_num(row["Normalized_End"]),
                    "Total Return": self._fmt_pct(row["Total_Return"]),
                    "Avg Daily Return": self._fmt_pct(row["Avg_Daily_Return"], decimals=4),
                    "20d Vol": self._fmt_vol_pct(row["Rolling_Volatility_20d"]),
                    "Ann. Vol": self._fmt_vol_pct(row["Annualized_Volatility"]),
                    "Trend": str(row["Trend"]),
                }
            )
        summary_display_df = pd.DataFrame(table_rows)

        lines.extend(["", self._heading("Comparison Metrics Table", 2, fmt), ""])
        if fmt == "markdown":
            headers = list(summary_display_df.columns)
            lines.append("| " + " | ".join(headers) + " |")
            lines.append("| " + " | ".join([":---"] * len(headers)) + " |")
            for _, r in summary_display_df.iterrows():
                lines.append("| " + " | ".join(str(r[h]) for h in headers) + " |")
        else:
            lines.append(summary_display_df.to_string(index=False))

        lines.extend(["", self._heading("Trend Explanations", 2, fmt), ""])
        for _, row in comparison_result.summary_table.iterrows():
            lines.append(f"- {row['Symbol']} ({row['Trend']}): {row['Trend_Reason']}")

        lines.extend(["", self._heading("Notes, Limitations & Disclaimer", 2, fmt), ""])
        for note in comparison_result.notes:
            lines.append(f"- Alignment/Availability: {note}")
        for item in self.STANDARD_LIMITATIONS:
            lines.append(f"- {item}")

        content = "\n".join(lines) + "\n"
        self._save_report(content, output_path=output_path, overwrite=overwrite)
        return content

    def generate_portfolio_report(
        self,
        portfolio_result: PortfolioSimulationResult,
        data_sources: Optional[Dict[str, str]] = None,
        report_format: Optional[str] = None,
        output_path: Optional[Union[str, Path]] = None,
        overwrite: bool = False,
    ) -> str:
        """Generate a clearly labeled hypothetical historical portfolio simulation report."""
        if not isinstance(portfolio_result, PortfolioSimulationResult):
            raise ValueError(
                "portfolio_result must be a PortfolioSimulationResult instance."
            )

        fmt = self._validate_format(report_format or self.default_format)
        sources = data_sources or {}

        alloc_str = ", ".join(
            f"{sym}: {pct:.2f}%" for sym, pct in portfolio_result.allocations_pct.items()
        )

        lines: List[str] = [
            self._heading(
                f"Hypothetical Portfolio Simulation Report: {', '.join(portfolio_result.symbols)}",
                1,
                fmt,
            ),
            "",
            "NOTE: HYPOTHETICAL HISTORICAL SIMULATION ONLY — NOT INVESTMENT ADVICE OR A FUTURE PREDICTION.",
            "",
            f"- Generated At: {self._timestamp_utc()}",
            f"- Simulation Period: {portfolio_result.start_date} to {portfolio_result.end_date} "
            f"({portfolio_result.trading_days} common trading days)",
            f"- Starting Investment: {portfolio_result.initial_investment:,.2f}",
            f"- Target Allocations: {alloc_str}",
            "",
            self._heading("Data Sources", 2, fmt),
            "",
        ]
        for sym in portfolio_result.symbols:
            lines.append(f"- {sym}: {sources.get(sym, 'Not specified')}")

        lines.extend(
            [
                "",
                self._heading("Hypothetical Portfolio & Benchmark Performance", 2, fmt),
                "",
                self._kv_table(
                    [
                        ("Initial Investment", f"{portfolio_result.initial_investment:,.2f}"),
                        ("Final Portfolio Value", f"{portfolio_result.final_value:,.2f}"),
                        ("Total Profit / Loss", f"{portfolio_result.profit_or_loss:+,.2f}"),
                        ("Total Portfolio Return", f"{portfolio_result.total_return * 100:+.2f}%"),
                        ("Equal-Weight Benchmark Final Value", f"{portfolio_result.benchmark_final_value:,.2f}"),
                        ("Equal-Weight Benchmark Return", f"{portfolio_result.benchmark_total_return * 100:+.2f}%"),
                        ("Excess Return vs Benchmark", f"{portfolio_result.excess_return_vs_benchmark * 100:+.2f}%"),
                    ],
                    fmt,
                ),
                "",
                self._heading("Allocation & Holding Breakdown", 2, fmt),
                "",
            ]
        )

        bd_rows: List[Dict[str, str]] = []
        for _, row in portfolio_result.allocation_breakdown.iterrows():
            bd_rows.append(
                {
                    "Symbol": str(row["Symbol"]),
                    "Init Alloc %": f"{row['Allocation_Pct']:.2f}%",
                    "Initial Amt": f"{row['Initial_Amount']:,.2f}",
                    "Shares": f"{row['Shares_Purchased']:,.4f}",
                    "Start Close": f"{row['Start_Close']:,.2f}",
                    "End Close": f"{row['End_Close']:,.2f}",
                    "Final Value": f"{row['Final_Value']:,.2f}",
                    "P&L": f"{row['Stock_Profit_Loss']:+,.2f}",
                    "Return": f"{row['Stock_Return_Pct']:+.2f}%",
                    "Final Weight": f"{row['Final_Weight_Pct']:.2f}%",
                }
            )
        bd_df = pd.DataFrame(bd_rows)

        if fmt == "markdown":
            headers = list(bd_df.columns)
            lines.append("| " + " | ".join(headers) + " |")
            lines.append("| " + " | ".join([":---"] * len(headers)) + " |")
            for _, r in bd_df.iterrows():
                lines.append("| " + " | ".join(str(r[h]) for h in headers) + " |")
        else:
            lines.append(bd_df.to_string(index=False))

        lines.extend(["", self._heading("Assumptions, Limitations & Disclaimer", 2, fmt), ""])
        for note in portfolio_result.notes:
            lines.append(f"- Alignment Note: {note}")
        for assumption in portfolio_result.assumptions:
            lines.append(f"- {assumption}")

        content = "\n".join(lines) + "\n"
        self._save_report(content, output_path=output_path, overwrite=overwrite)
        return content
