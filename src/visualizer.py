"""Stock data visualization module for Phase 3 using Matplotlib.

This module defines ``StockVisualizer``, which generates reusable Matplotlib
``Figure`` objects from preprocessed or analyzed stock DataFrames produced by
Phase 1 and Phase 2:
1. Historical closing-price chart
2. Moving-average chart (Close with available SMA-20 and SMA-50)
3. Daily percentage returns chart (reusing ``Daily_Return``)
4. Rolling volatility chart (reusing ``Rolling_Volatility`` / ``Annualized_Volatility``)
5. Optional trading-volume chart (created only when valid volume data exists)

Design notes for maintainability and future Streamlit integration:
- Uses Matplotlib's object-oriented ``Figure`` + ``FigureCanvasAgg`` API rather
  than global ``pyplot`` state, preventing memory leaks and GUI-thread issues.
- Never modifies the caller's input DataFrame.
- Never saves files to arbitrary locations; charts are saved only when the
  caller explicitly passes ``output_path`` or ``output_dir``.
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple, Union

from matplotlib.backends.backend_agg import FigureCanvasAgg
import matplotlib.dates as mdates
from matplotlib.figure import Figure
import matplotlib.ticker as mticker
import pandas as pd


class StockVisualizer:
    """Create clean, explainable Matplotlib charts from stock DataFrames."""

    def __init__(
        self,
        figsize: Tuple[float, float] = (10.0, 5.0),
        dpi: int = 150,
    ) -> None:
        """Initialize the visualizer with default chart dimensions and DPI.

        Args:
            figsize: Width and height in inches as ``(width, height)``.
            dpi: Resolution used when saving figures to image files.

        Raises:
            ValueError: If ``figsize`` dimensions or ``dpi`` are not positive.
        """
        if len(figsize) != 2 or figsize[0] <= 0 or figsize[1] <= 0:
            raise ValueError("figsize must be a (width, height) tuple of positive numbers.")
        if dpi <= 0:
            raise ValueError("dpi must be a positive integer.")

        self.figsize = (float(figsize[0]), float(figsize[1]))
        self.dpi = int(dpi)

    def _create_figure(self) -> Tuple[Figure, Any]:
        """Create an isolated Matplotlib Figure with an Agg canvas attached."""
        fig = Figure(figsize=self.figsize, dpi=self.dpi)
        FigureCanvasAgg(fig)
        ax = fig.add_subplot(111)
        ax.grid(True, linestyle="--", alpha=0.35)
        return fig, ax

    @staticmethod
    def _prepare_dataframe(df: pd.DataFrame) -> pd.DataFrame:
        """Validate input DataFrame and return a sorted defensive copy."""
        if not isinstance(df, pd.DataFrame):
            raise ValueError(
                f"Expected a pandas DataFrame, got {type(df).__name__}."
            )
        if df.empty:
            raise ValueError("Cannot generate chart: input DataFrame is empty.")

        working = df.copy()

        # Support DataFrames where Date is a column rather than the index
        if "Date" in working.columns and not isinstance(working.index, pd.DatetimeIndex):
            working = working.set_index("Date")

        if not isinstance(working.index, pd.DatetimeIndex) and pd.api.types.is_numeric_dtype(
            working.index
        ):
            raise ValueError(
                "DataFrame must have a DatetimeIndex or a 'Date' column; "
                "received a numeric index."
            )

        parsed_dates = pd.to_datetime(working.index, errors="coerce")
        if parsed_dates.isna().any():
            raise ValueError("DataFrame contains invalid or missing date values.")

        if parsed_dates.tz is not None:
            parsed_dates = parsed_dates.tz_localize(None)

        working.index = parsed_dates
        working = working.sort_index(ascending=True)
        return working

    @staticmethod
    def _format_title(base_title: str, symbol: Optional[str]) -> str:
        """Prefix chart title with stock symbol when provided."""
        if symbol and str(symbol).strip():
            return f"{str(symbol).strip().upper()} — {base_title}"
        return base_title

    @staticmethod
    def _format_date_axis(ax: Any, num_points: int) -> None:
        """Format X-axis dates cleanly across short or multi-year ranges."""
        ax.set_xlabel("Date")
        if num_points <= 1:
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))
            return

        locator = mdates.AutoDateLocator(minticks=4, maxticks=10)
        formatter = mdates.ConciseDateFormatter(locator)
        ax.xaxis.set_major_locator(locator)
        ax.xaxis.set_major_formatter(formatter)

    @staticmethod
    def _render_unavailable_notice(ax: Any, message: str) -> None:
        """Display a centered notice when an optional indicator cannot be plotted."""
        ax.text(
            0.5,
            0.5,
            message,
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=10,
            color="#555555",
            bbox={"boxstyle": "round,pad=0.5", "facecolor": "#f5f5f5", "edgecolor": "#cccccc"},
        )
        ax.set_xticks([])
        ax.set_yticks([])

    def _save_if_requested(
        self,
        fig: Figure,
        output_path: Optional[Union[str, Path]],
    ) -> None:
        """Save figure ONLY when caller explicitly supplies output_path."""
        if output_path is None:
            return
        if isinstance(output_path, str) and not output_path.strip():
            raise ValueError("output_path cannot be an empty string.")

        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(target, dpi=self.dpi, bbox_inches="tight")

    @staticmethod
    def _numeric_series(df: pd.DataFrame, column: str) -> Optional[pd.Series]:
        """Extract a numeric series for a column if present and non-empty."""
        if column not in df.columns:
            return None
        series = pd.to_numeric(df[column], errors="coerce").dropna()
        if series.empty:
            return None
        return series

    @staticmethod
    def has_valid_volume(df: pd.DataFrame, volume_col: str = "Volume") -> bool:
        """Return True only when valid positive trading-volume rows are present."""
        if not isinstance(df, pd.DataFrame) or df.empty or volume_col not in df.columns:
            return False
        volumes = pd.to_numeric(df[volume_col], errors="coerce").dropna()
        if volumes.empty:
            return False
        # Require at least one positive volume entry so all-zero index series are skipped
        return bool((volumes > 0).any())

    def plot_closing_price(
        self,
        df: pd.DataFrame,
        symbol: Optional[str] = None,
        output_path: Optional[Union[str, Path]] = None,
    ) -> Figure:
        """Plot historical daily closing price over time.

        Args:
            df: Preprocessed or analyzed stock DataFrame containing ``Close``.
            symbol: Optional stock ticker used in the chart title.
            output_path: Optional file path to save the figure (e.g. ``.png``).

        Returns:
            A Matplotlib ``Figure`` instance.
        """
        working = self._prepare_dataframe(df)
        close = self._numeric_series(working, "Close")
        if close is None:
            raise ValueError("Valid numeric 'Close' data is required for closing-price chart.")

        fig, ax = self._create_figure()
        marker = "o" if len(close) <= 2 else None
        ax.plot(
            close.index,
            close.values,
            label="Close Price",
            color="#1f77b4",
            linewidth=1.8,
            marker=marker,
        )

        ax.set_title(self._format_title("Historical Closing Price", symbol))
        ax.set_ylabel("Price")
        self._format_date_axis(ax, len(close))
        ax.legend(loc="best")
        fig.tight_layout()

        self._save_if_requested(fig, output_path)
        return fig

    def plot_moving_averages(
        self,
        df: pd.DataFrame,
        symbol: Optional[str] = None,
        short_col: str = "SMA_20",
        long_col: str = "SMA_50",
        output_path: Optional[Union[str, Path]] = None,
    ) -> Figure:
        """Plot closing price alongside available 20-day and 50-day moving averages.

        Missing or insufficient moving-average columns are skipped gracefully and
        noted on the chart rather than raising an error or fabricating averages.
        """
        working = self._prepare_dataframe(df)
        close = self._numeric_series(working, "Close")
        if close is None:
            raise ValueError("Valid numeric 'Close' data is required for moving-average chart.")

        fig, ax = self._create_figure()
        marker = "o" if len(close) <= 2 else None
        ax.plot(
            close.index,
            close.values,
            label="Close Price",
            color="#1f77b4",
            linewidth=1.6,
            marker=marker,
        )

        missing_notes: List[str] = []

        short_sma = self._numeric_series(working, short_col)
        if short_sma is not None:
            ax.plot(
                short_sma.index,
                short_sma.values,
                label=short_col,
                color="#ff7f0e",
                linewidth=1.6,
            )
        else:
            missing_notes.append(f"{short_col} unavailable")

        long_sma = self._numeric_series(working, long_col)
        if long_sma is not None:
            ax.plot(
                long_sma.index,
                long_sma.values,
                label=long_col,
                color="#2ca02c",
                linewidth=1.8,
            )
        else:
            missing_notes.append(f"{long_col} unavailable")

        if missing_notes:
            note_text = "Note: " + "; ".join(missing_notes) + " (insufficient rows or column not computed)"
            ax.text(
                0.02,
                0.96,
                note_text,
                transform=ax.transAxes,
                va="top",
                ha="left",
                fontsize=8.5,
                color="#444444",
                bbox={"boxstyle": "round,pad=0.35", "facecolor": "#fff8e1", "edgecolor": "#e0c97f"},
            )

        ax.set_title(self._format_title("Closing Price & Moving Averages", symbol))
        ax.set_ylabel("Price")
        self._format_date_axis(ax, len(close))
        ax.legend(loc="lower right" if missing_notes else "best")
        fig.tight_layout()

        self._save_if_requested(fig, output_path)
        return fig

    def plot_daily_returns(
        self,
        df: pd.DataFrame,
        symbol: Optional[str] = None,
        return_col: str = "Daily_Return",
        output_path: Optional[Union[str, Path]] = None,
    ) -> Figure:
        """Plot daily percentage returns over time using Phase 2 ``Daily_Return``."""
        working = self._prepare_dataframe(df)
        returns = self._numeric_series(working, return_col)

        fig, ax = self._create_figure()
        ax.set_title(self._format_title("Daily Percentage Returns (%)", symbol))

        if returns is None:
            self._render_unavailable_notice(
                ax,
                f"'{return_col}' data is unavailable.\n"
                "Run StockAnalytics.compute_indicators() with at least 2 trading days.",
            )
            fig.tight_layout()
            self._save_if_requested(fig, output_path)
            return fig

        returns_pct = returns * 100.0
        ax.axhline(0.0, color="#666666", linestyle="--", linewidth=0.9)

        # Use color-coded bars for shorter windows and a crisp line for long multi-year series
        if len(returns_pct) <= 90:
            colors = ["#2ca02c" if val >= 0 else "#d62728" for val in returns_pct.values]
            ax.bar(
                returns_pct.index,
                returns_pct.values,
                color=colors,
                alpha=0.8,
                width=0.8,
                label="Daily Return (%)",
            )
        else:
            ax.plot(
                returns_pct.index,
                returns_pct.values,
                color="#1f77b4",
                linewidth=0.9,
                alpha=0.9,
                label="Daily Return (%)",
            )

        ax.set_ylabel("Daily Return (%)")
        self._format_date_axis(ax, len(returns_pct))
        ax.legend(loc="best")
        fig.tight_layout()

        self._save_if_requested(fig, output_path)
        return fig

    def plot_rolling_volatility(
        self,
        df: pd.DataFrame,
        symbol: Optional[str] = None,
        volatility_col: Optional[str] = None,
        annualized: bool = False,
        output_path: Optional[Union[str, Path]] = None,
    ) -> Figure:
        """Plot Phase 2 rolling volatility (daily or annualized) over time."""
        working = self._prepare_dataframe(df)
        target_col = volatility_col or (
            "Annualized_Volatility" if annualized else "Rolling_Volatility"
        )
        vol = self._numeric_series(working, target_col)

        chart_title = (
            "Rolling Annualized Volatility (%)"
            if annualized
            else "20-Day Rolling Volatility (%)"
        )
        ylabel = "Annualized Volatility (%)" if annualized else "Daily Volatility (%)"

        fig, ax = self._create_figure()
        ax.set_title(self._format_title(chart_title, symbol))

        if vol is None:
            self._render_unavailable_notice(
                ax,
                f"'{target_col}' data is unavailable.\n"
                "Run StockAnalytics.compute_indicators() with sufficient trading days.",
            )
            fig.tight_layout()
            self._save_if_requested(fig, output_path)
            return fig

        vol_pct = vol * 100.0
        marker = "o" if len(vol_pct) <= 2 else None
        ax.plot(
            vol_pct.index,
            vol_pct.values,
            color="#9467bd",
            linewidth=1.6,
            marker=marker,
            label=target_col.replace("_", " ") + " (%)",
        )

        ax.set_ylabel(ylabel)
        self._format_date_axis(ax, len(vol_pct))
        ax.legend(loc="best")
        fig.tight_layout()

        self._save_if_requested(fig, output_path)
        return fig

    def plot_volume(
        self,
        df: pd.DataFrame,
        symbol: Optional[str] = None,
        volume_col: str = "Volume",
        output_path: Optional[Union[str, Path]] = None,
    ) -> Optional[Figure]:
        """Plot trading volume over time if valid volume data is available.

        Returns:
            Matplotlib ``Figure`` if valid positive volume data exists; otherwise
            ``None`` (without creating any output file).
        """
        working = self._prepare_dataframe(df)
        if not self.has_valid_volume(working, volume_col=volume_col):
            return None

        volumes = pd.to_numeric(working[volume_col], errors="coerce").dropna()
        volumes = volumes[volumes >= 0]

        fig, ax = self._create_figure()
        if len(volumes) <= 120:
            ax.bar(
                volumes.index,
                volumes.values,
                color="#4c78a8",
                alpha=0.75,
                width=0.8,
                label="Volume",
            )
        else:
            ax.plot(
                volumes.index,
                volumes.values,
                color="#4c78a8",
                linewidth=1.0,
                alpha=0.85,
                label="Volume",
            )

        ax.yaxis.set_major_formatter(
            mticker.FuncFormatter(
                lambda x, _pos: f"{x / 1e6:.1f}M"
                if abs(x) >= 1e6
                else (f"{x / 1e3:.0f}K" if abs(x) >= 1e3 else f"{x:,.0f}")
            )
        )
        ax.set_title(self._format_title("Trading Volume", symbol))
        ax.set_ylabel("Shares Traded")
        self._format_date_axis(ax, len(volumes))
        ax.legend(loc="best")
        fig.tight_layout()

        self._save_if_requested(fig, output_path)
        return fig

    @staticmethod
    def get_safe_prefix(prefix: Optional[str]) -> str:
        """Build a clean, filesystem-safe filename prefix from a ticker/label."""
        raw = str(prefix) if prefix is not None else "stock"
        return re.sub(r"[^A-Za-z0-9_-]+", "_", raw).strip("_") or "stock"

    def generate_all_charts(
        self,
        df: pd.DataFrame,
        symbol: Optional[str] = None,
        output_dir: Optional[Union[str, Path]] = None,
        file_prefix: Optional[str] = None,
    ) -> Dict[str, Figure]:
        """Generate all Phase 3 charts for a processed/analyzed stock DataFrame.

        The optional ``volume`` chart is included only when valid trading-volume
        data is available. Charts are saved to disk ONLY if ``output_dir`` is
        explicitly provided.
        """
        working = self._prepare_dataframe(df)
        safe_prefix = self.get_safe_prefix(file_prefix or symbol or "stock")

        def _path_for(chart_name: str) -> Optional[Path]:
            if output_dir is None:
                return None
            return Path(output_dir) / f"{safe_prefix}_{chart_name}.png"

        charts: Dict[str, Figure] = {
            "closing_price": self.plot_closing_price(
                working, symbol=symbol, output_path=_path_for("closing_price")
            ),
            "moving_averages": self.plot_moving_averages(
                working, symbol=symbol, output_path=_path_for("moving_averages")
            ),
            "daily_returns": self.plot_daily_returns(
                working, symbol=symbol, output_path=_path_for("daily_returns")
            ),
            "rolling_volatility": self.plot_rolling_volatility(
                working, symbol=symbol, output_path=_path_for("rolling_volatility")
            ),
        }

        volume_fig = self.plot_volume(
            working, symbol=symbol, output_path=_path_for("volume")
        )
        if volume_fig is not None:
            charts["volume"] = volume_fig

        return charts

    def plot_normalized_comparison(
        self,
        normalized_df: pd.DataFrame,
        title: Optional[str] = None,
        output_path: Optional[Union[str, Path]] = None,
    ) -> Figure:
        """Plot percentage-normalized stock performance (Base = 100) for comparison.

        Args:
            normalized_df: DataFrame indexed by ``Date`` where each column is a
                stock ticker normalized to ``100.0`` on the first comparison date.
            title: Optional custom chart title.
            output_path: Optional file path to save the figure (e.g., ``.png``).

        Returns:
            A Matplotlib ``Figure`` instance.

        Raises:
            ValueError: If ``normalized_df`` is empty/invalid or has fewer than
                two valid numeric stock series.
        """
        working = self._prepare_dataframe(normalized_df)
        valid_series: Dict[str, pd.Series] = {}
        for col in working.columns:
            series = self._numeric_series(working, str(col))
            if series is not None:
                valid_series[str(col)] = series

        if len(valid_series) < 2:
            raise ValueError(
                "At least two valid stock series are required for a comparison chart."
            )

        fig, ax = self._create_figure()
        ax.axhline(
            100.0,
            color="#666666",
            linestyle="--",
            linewidth=0.9,
            label="Base = 100",
        )

        marker = "o" if len(working) <= 2 else None
        for symbol, series in valid_series.items():
            ax.plot(
                series.index,
                series.values,
                linewidth=1.8,
                marker=marker,
                label=symbol,
            )

        default_title = (
            " vs ".join(valid_series.keys())
            + " — Normalized Performance Comparison (Base = 100)"
        )
        ax.set_title(title or default_title)
        ax.set_ylabel("Normalized Value (Base = 100)")
        self._format_date_axis(ax, len(working))
        ax.legend(loc="best")
        fig.tight_layout()

        self._save_if_requested(fig, output_path)
        return fig

    def plot_portfolio_performance(
        self,
        portfolio_history: pd.DataFrame,
        title: Optional[str] = None,
        include_benchmark: bool = True,
        output_path: Optional[Union[str, Path]] = None,
    ) -> Figure:
        """Plot simulated hypothetical portfolio value (and optional benchmark) over time.

        Args:
            portfolio_history: DataFrame indexed by ``Date`` containing
                ``Portfolio_Value`` and optionally ``Benchmark_Value``.
            title: Optional custom chart title.
            include_benchmark: Whether to plot ``Benchmark_Value`` if present.
            output_path: Optional file path to save the figure (e.g., ``.png``).

        Returns:
            A Matplotlib ``Figure`` instance.

        Raises:
            ValueError: If ``portfolio_history`` is empty/invalid or lacks valid
                numeric ``Portfolio_Value`` data.
        """
        working = self._prepare_dataframe(portfolio_history)
        portfolio_vals = self._numeric_series(working, "Portfolio_Value")
        if portfolio_vals is None:
            raise ValueError(
                "Valid numeric 'Portfolio_Value' data is required for portfolio chart."
            )

        fig, ax = self._create_figure()
        initial_capital = float(portfolio_vals.iloc[0])
        ax.axhline(
            initial_capital,
            color="#666666",
            linestyle=":",
            linewidth=1.0,
            label=f"Initial Investment ({initial_capital:,.0f})",
        )

        marker = "o" if len(portfolio_vals) <= 2 else None
        ax.plot(
            portfolio_vals.index,
            portfolio_vals.values,
            color="#1f77b4",
            linewidth=2.0,
            marker=marker,
            label="Simulated Portfolio",
        )

        if include_benchmark:
            benchmark_vals = self._numeric_series(working, "Benchmark_Value")
            if benchmark_vals is not None:
                ax.plot(
                    benchmark_vals.index,
                    benchmark_vals.values,
                    color="#ff7f0e",
                    linestyle="--",
                    linewidth=1.6,
                    marker=marker,
                    label="Equal-Weight Benchmark",
                )

        ax.yaxis.set_major_formatter(
            mticker.FuncFormatter(lambda x, _pos: f"{x:,.0f}")
        )
        ax.set_title(title or "Hypothetical Portfolio Value Over Time")
        ax.set_ylabel("Portfolio Value")
        self._format_date_axis(ax, len(portfolio_vals))
        ax.legend(loc="best")
        fig.tight_layout()

        self._save_if_requested(fig, output_path)
        return fig
