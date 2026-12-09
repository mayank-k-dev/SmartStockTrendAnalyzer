"""Command-line demonstration for Phases 1-6:
Historical Stock Data Fetching, Preprocessing, Core Analytics, Trend Classification,
Matplotlib Visualization, Multi-Stock Comparison, Hypothetical Portfolio Simulation,
SQLite Persistence, CSV Export, and Report Generation.

Supports offline and live execution modes:
    python app.py                                       # Interactive menu
    python app.py --csv <file>                          # Analyze a saved CSV offline
    python app.py --sample                              # Single-stock sample demo
    python app.py --sample --save-db --report out.md    # Save to SQLite & write report
    python app.py --from-db RELIANCE.NS                 # Analyze stored DB data offline
    python app.py --list-db                             # Inspect saved SQLite tables
    python app.py --compare RELIANCE.NS TCS.NS --sample # Multi-stock comparison
    python app.py --portfolio RELIANCE.NS TCS.NS --allocations 60 40 --investment 100000 --sample
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

from src.data_preprocessor import StockDataPreprocessor
from src.portfolio_simulator import (
    PortfolioSimulationError,
    PortfolioSimulationResult,
    PortfolioSimulator,
)
from src.report_generator import ReportGenerationError, ReportGenerator
from src.stock_analytics import StockAnalytics
from src.stock_comparator import (
    ComparisonResult,
    StockComparator,
    StockComparisonError,
)
from src.stock_data_fetcher import (
    DEFAULT_DATA_DIR,
    EmptyStockDataError,
    NetworkFetchError,
    StockDataFetcher,
)
from src.storage import (
    DEFAULT_DB_PATH,
    DuplicateRecordError,
    RecordNotFoundError,
    StockStorage,
    StorageError,
)
from src.trend_classifier import TrendClassifier
from src.visualizer import StockVisualizer

# Preset Indian large-cap NSE stocks supported out of the box
PRESET_STOCKS = {
    "1": ("Reliance Industries", "RELIANCE.NS"),
    "2": ("Tata Consultancy Services (TCS)", "TCS.NS"),
    "3": ("Infosys", "INFY.NS"),
}

# Mapping menu numbers to canonical StockDataFetcher periods
PERIOD_MENU = {
    "1": "1y",
    "2": "5y",
    "3": "10y",
    "4": "20y",
}


def build_sample_stock_data() -> pd.DataFrame:
    """Create a deterministic 60-trading-day sample DataFrame for offline demos."""
    dates = pd.bdate_range(start="2026-01-01", periods=60, name="Date")
    closes = [1250.0 + i * 2.5 + ((i % 4) - 1.5) * 3.0 for i in range(60)]
    return pd.DataFrame(
        {
            "Open": [c - 4.0 for c in closes],
            "High": [c + 8.0 for c in closes],
            "Low": [c - 9.0 for c in closes],
            "Close": closes,
            "Volume": [10_000_000 + (i % 7) * 500_000 for i in range(60)],
        },
        index=dates,
    )


def build_sample_comparison_data(
    symbols: Sequence[str],
    num_days: int = 65,
) -> Dict[str, pd.DataFrame]:
    """Create deterministic sample OHLCV datasets for 2+ stocks for offline comparison."""
    clean_symbols = StockComparator.validate_symbols(symbols)
    dates = pd.bdate_range(start="2026-01-01", periods=num_days, name="Date")
    frames: Dict[str, pd.DataFrame] = {}

    for idx, symbol in enumerate(clean_symbols):
        base_price = 1000.0 + idx * 800.0
        if idx % 3 == 0:
            # Steady upward trend
            closes = [base_price + i * 4.0 + ((i % 4) - 1.5) * 3.0 for i in range(num_days)]
        elif idx % 3 == 1:
            # Mildly oscillating / sideways range
            closes = [base_price + ((i % 6) - 2.5) * 6.0 + i * 0.25 for i in range(num_days)]
        else:
            # Gradual downtrend
            closes = [base_price + 200.0 - i * 3.0 + ((i % 3) - 1.0) * 2.5 for i in range(num_days)]

        frames[symbol] = pd.DataFrame(
            {
                "Open": [c - 3.5 for c in closes],
                "High": [c + 7.5 for c in closes],
                "Low": [c - 8.0 for c in closes],
                "Close": closes,
                "Volume": [8_000_000 + (i % 5) * 400_000 for i in range(num_days)],
            },
            index=dates,
        )

    return frames


def select_data_source() -> str:
    """Ask whether to run single-stock, comparison, portfolio, or storage mode."""
    print("\n--- Select Mode / Data Source ---")
    print("  1. Single stock: Fetch live data from Yahoo Finance (requires internet)")
    print("  2. Single stock: Load saved CSV from data/stock_data/ (offline)")
    print("  3. Single stock: Run with built-in deterministic sample data (offline)")
    print("  4. Compare multiple stocks (Phase 4: live, saved CSV, or sample)")
    print("  5. Simulate hypothetical portfolio (Phase 5: live, saved CSV, or sample)")
    print("  6. Database storage, CSV export & report generation (Phase 6)")

    while True:
        choice = input("\nEnter your choice (1-6): ").strip()
        if choice in {"1", "2", "3", "4", "5", "6"}:
            return choice
        print("Invalid selection. Please enter 1, 2, 3, 4, 5, or 6.")


def select_stock() -> Tuple[str, str]:
    """Prompt the user to pick a preset stock or enter a custom Yahoo Finance ticker."""
    print("\n--- Select a Stock ---")
    for key, (company_name, ticker) in PRESET_STOCKS.items():
        print(f"  {key}. {company_name} ({ticker})")
    print("  4. Enter a custom ticker symbol")

    while True:
        choice = input("\nEnter your choice (1-4): ").strip()
        if choice in PRESET_STOCKS:
            return PRESET_STOCKS[choice]

        if choice == "4":
            custom_ticker = input(
                "Enter Yahoo Finance ticker (e.g., HDFCBANK.NS or AAPL): "
            ).strip().upper()
            if custom_ticker:
                return (custom_ticker, custom_ticker)
            print("Ticker symbol cannot be empty. Please try again.")
            continue

        print("Invalid selection. Please enter 1, 2, 3, or 4.")


def select_time_range() -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Prompt the user to choose 1y, 5y, 10y, 20y, or a custom date range."""
    print("\n--- Select Historical Period ---")
    print("  1. 1 Year  (1y)")
    print("  2. 5 Years (5y)")
    print("  3. 10 Years (10y)")
    print("  4. 20 Years (20y)")
    print("  5. Custom Start & End Dates (YYYY-MM-DD)")

    while True:
        choice = input("\nEnter your choice (1-5): ").strip().lower()
        if choice in PERIOD_MENU:
            return (PERIOD_MENU[choice], None, None)

        # Also allow typing '1y', '5y', '10y', '20y' directly
        if choice in StockDataFetcher.SUPPORTED_PERIODS:
            return (choice, None, None)

        if choice == "5":
            start_str = input("Enter start date (YYYY-MM-DD): ").strip()
            end_str = input(
                "Enter end date (YYYY-MM-DD, or press Enter for today): "
            ).strip()
            return (None, start_str, end_str or None)

        print("Invalid selection. Please choose 1, 2, 3, 4, or 5.")


def select_saved_csv(data_dir: Path = DEFAULT_DATA_DIR) -> Path:
    """List saved CSV files in data/stock_data/ and let the user select one."""
    csv_files = sorted(data_dir.glob("*.csv")) if data_dir.exists() else []
    if not csv_files:
        raise FileNotFoundError(
            f"No saved CSV files found in '{data_dir}'. Fetch live data first "
            "or run with sample data (--sample)."
        )

    print("\n--- Saved CSV Datasets ---")
    for idx, path in enumerate(csv_files, start=1):
        print(f"  {idx}. {path.name}")

    while True:
        choice = input(f"\nSelect a CSV file (1-{len(csv_files)}): ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(csv_files):
            return csv_files[int(choice) - 1]
        print(f"Invalid selection. Enter a number from 1 to {len(csv_files)}.")


def _infer_symbol_from_csv_path(csv_path: Path) -> str:
    """Infer ticker display name from a saved CSV filename (e.g., RELIANCE_NS_10y -> RELIANCE.NS)."""
    stem_parts = csv_path.stem.split("_")
    if len(stem_parts) >= 2 and stem_parts[1].upper() in {"NS", "BO"}:
        return f"{stem_parts[0]}.{stem_parts[1]}".upper()
    return stem_parts[0].upper()


def display_stock_summary(company_name: str, fetcher: StockDataFetcher) -> None:
    """Print dataset summary, actual available date range, and head/tail rows."""
    df = fetcher.data
    summary = fetcher.get_data_summary()

    print("\n" + "=" * 65)
    print(f"Stock: {company_name} ({summary['symbol']})")
    print(f"Requested Period    : {summary['requested_period']}")
    print(
        f"Requested Date Range: {summary['requested_start_date']} to "
        f"{summary['requested_end_date']}"
    )
    print(
        f"Actual Date Range   : {summary['actual_start_date']} to "
        f"{summary['actual_end_date']}"
    )
    print(f"Total Daily Records : {summary['record_count']}")
    print("=" * 65)

    if summary["is_partial_history"]:
        print(
            "\nNote: Full requested history was not available from the provider. "
            f"Data starts from {summary['actual_start_date']}."
        )

    print("\n--- First 5 Records ---")
    print(df.head(5).to_string())

    print("\n--- Last 5 Records ---")
    print(df.tail(5).to_string())


def save_dataset_safely(fetcher: StockDataFetcher) -> None:
    """Save fetched stock data to CSV, confirming before overwriting existing files."""
    target_path = fetcher.get_csv_path()

    if target_path.exists():
        # Inspect existing file using a separate fetcher instance so current data stays intact
        try:
            inspector = StockDataFetcher(
                symbol=fetcher.symbol,
                period=fetcher.period,
                start_date=fetcher.start_date if fetcher.is_custom_range else None,
                end_date=fetcher.end_date if fetcher.is_custom_range else None,
                data_dir=fetcher.data_dir,
            )
            existing_df = inspector.load_from_csv(target_path)
            print(
                f"\nA saved dataset already exists at '{target_path}' "
                f"({len(existing_df)} records, "
                f"{inspector.actual_start_date} to {inspector.actual_end_date})."
            )
        except Exception:
            print(f"\nA file already exists at '{target_path}'.")

        answer = input("Do you want to overwrite it with the new data? (y/n): ").strip().lower()
        if answer not in {"y", "yes"}:
            print("Skipped saving. Existing CSV file was kept unchanged.")
            return

        saved_path = fetcher.save_to_csv(overwrite=True)
        print(f"\nDataset updated and saved to: {saved_path}")
        return

    saved_path = fetcher.save_to_csv()
    print(f"\nDataset saved successfully to: {saved_path}")


def _format_pct(value: Optional[float]) -> str:
    """Format a decimal fraction (e.g., 0.015) as percentage text or N/A."""
    if value is None:
        return "N/A (insufficient data)"
    return f"{value * 100:+.2f}%"


def _format_price(value: Optional[float]) -> str:
    """Format a numeric indicator value cleanly or show N/A."""
    if value is None:
        return "N/A (insufficient data)"
    return f"{value:,.2f}"


def run_phase2_analysis(
    label: str,
    raw_df: pd.DataFrame,
    data_source_info: str,
) -> pd.DataFrame:
    """Run Phase 2 preprocessing, analytics, and trend classification and print report."""
    preprocessor = StockDataPreprocessor()
    analytics = StockAnalytics(raw_df, preprocessor=preprocessor)
    enriched_df = analytics.compute_indicators()
    prep_report = analytics.preprocessing_report or {}
    summary = analytics.get_summary()

    classifier = TrendClassifier()
    trend = classifier.classify(enriched_df)

    print("\n" + "=" * 65)
    print(f"Phase 2 Analytics & Trend Summary: {label}")
    print(f"Data Source           : {data_source_info}")
    print("=" * 65)

    print("\n--- Preprocessing Report ---")
    print(f"Initial Rows          : {prep_report.get('initial_rows', len(raw_df))}")
    print(f"Missing Rows Removed  : {prep_report.get('missing_rows_removed', 0)}")
    print(f"Duplicate Rows Removed: {prep_report.get('duplicates_removed', 0)}")
    print(
        f"Clean Trading Days    : {summary['total_trading_days']} "
        f"({summary['start_date']} to {summary['end_date']})"
    )

    print("\n--- Core Stock Analytics ---")
    print(f"Latest Close Price    : {_format_price(summary['latest_close'])}")
    print(f"Latest Daily Return   : {_format_pct(summary['latest_daily_return'])}")
    print(f"Cumulative Return     : {_format_pct(summary['cumulative_return'])}")
    print(f"20-Day SMA (SMA_20)   : {_format_price(summary['sma_20'])}")
    print(f"50-Day SMA (SMA_50)   : {_format_price(summary['sma_50'])}")

    daily_vol = summary["rolling_volatility"]
    ann_vol = summary["annualized_volatility"]
    print(
        f"20-Day Daily Vol.     : "
        f"{f'{daily_vol * 100:.2f}%' if daily_vol is not None else 'N/A (insufficient data)'}"
    )
    print(
        f"Annualized Vol. (252d): "
        f"{f'{ann_vol * 100:.2f}%' if ann_vol is not None else 'N/A (insufficient data)'}"
    )
    print(f"Volatility Method     : {summary['volatility_method']}")

    notes = summary["availability"]["notes"]
    if notes:
        print("\nIndicator Availability Notes:")
        for note in notes:
            print(f"  - {note}")

    print("\n--- Rule-Based Trend Classification ---")
    print(f"Trend Classification  : {trend.label}")
    print(f"As-Of Date            : {trend.as_of_date}")
    print(f"Explanation           : {trend.reason}")
    print(f"Rule Reference        : {TrendClassifier.describe_rule()}")
    return enriched_df


def run_phase3_visualization(
    symbol: str,
    analyzed_df: pd.DataFrame,
    data_source_info: str,
    charts_dir: Optional[Path] = None,
) -> None:
    """Generate Phase 3 Matplotlib charts and optionally save them to charts_dir."""
    visualizer = StockVisualizer()
    charts = visualizer.generate_all_charts(
        analyzed_df,
        symbol=symbol,
        output_dir=charts_dir,
    )

    print("\n" + "=" * 65)
    print(f"Phase 3 Charts Generated: {symbol}")
    print(f"Data Source           : {data_source_info}")
    print("=" * 65)
    safe_prefix = StockVisualizer.get_safe_prefix(symbol)
    for chart_name, fig in charts.items():
        title = fig.axes[0].get_title() if fig.axes else chart_name
        if charts_dir is not None:
            saved_file = Path(charts_dir) / f"{safe_prefix}_{chart_name}.png"
            print(f"  - {chart_name:<20} | {title} -> saved to {saved_file}")
        else:
            print(f"  - {chart_name:<20} | {title} (in-memory Figure)")

    if charts_dir is None:
        print(
            "\nNote: Charts were generated in memory only (pass --charts-dir <folder> "
            "to export PNG files)."
        )


def display_comparison_summary(
    result: ComparisonResult,
    source_map: Dict[str, str],
    charts_dir: Optional[Path] = None,
) -> None:
    """Print the Phase 4 comparison table, data sources, and normalized chart."""
    print("\n" + "=" * 75)
    print(f"Phase 4 Multi-Stock Comparison: {', '.join(result.symbols)}")
    print(
        f"Common Date Range     : {result.common_start_date} to "
        f"{result.common_end_date} ({result.common_trading_days} common trading days)"
    )
    print(f"Volatility Method     : {result.volatility_method}")
    print("=" * 75)

    print("\n--- Data Sources Used ---")
    for symbol in result.symbols:
        print(f"  - {symbol:<14}: {source_map.get(symbol, 'Unknown')}")

    display_rows: List[Dict[str, str]] = []
    for _, row in result.summary_table.iterrows():
        tot_ret = row["Total_Return"]
        avg_ret = row["Avg_Daily_Return"]
        vol_20d = row["Rolling_Volatility_20d"]
        ann_vol = row["Annualized_Volatility"]
        display_rows.append(
            {
                "Symbol": str(row["Symbol"]),
                "Start Close": f"{row['Start_Close']:,.2f}",
                "Latest Close": f"{row['Latest_Close']:,.2f}",
                "Norm. End (Base=100)": f"{row['Normalized_End']:,.2f}",
                "Total Return": f"{tot_ret * 100:+.2f}%" if pd.notna(tot_ret) else "N/A",
                "Avg Daily Return": f"{avg_ret * 100:+.4f}%" if pd.notna(avg_ret) else "N/A",
                "20d Daily Vol": f"{vol_20d * 100:.2f}%" if pd.notna(vol_20d) else "N/A",
                "Ann. Vol (252d)": f"{ann_vol * 100:.2f}%" if pd.notna(ann_vol) else "N/A",
                "Trend": str(row["Trend"]),
            }
        )

    formatted_table = pd.DataFrame(display_rows)
    print("\n--- Comparison Metrics Summary ---")
    print(formatted_table.to_string(index=False))

    print("\n--- Trend Explanations ---")
    for _, row in result.summary_table.iterrows():
        print(f"  - {row['Symbol']} ({row['Trend']}): {row['Trend_Reason']}")

    if result.notes:
        print("\n--- Alignment & Availability Notes ---")
        for note in result.notes:
            print(f"  - {note}")

    visualizer = StockVisualizer()
    output_path: Optional[Path] = None
    if charts_dir is not None:
        safe_prefix = StockVisualizer.get_safe_prefix("_vs_".join(result.symbols))
        output_path = Path(charts_dir) / f"{safe_prefix}_normalized_comparison.png"

    fig = visualizer.plot_normalized_comparison(
        result.normalized_performance,
        output_path=output_path,
    )
    chart_title = fig.axes[0].get_title() if fig.axes else "Normalized Performance Comparison"
    print("\n--- Phase 4 Comparison Chart ---")
    if output_path is not None:
        print(f"  - {chart_title} -> saved to {output_path}")
    else:
        print(f"  - {chart_title} (in-memory Figure; pass --charts-dir <folder> to save PNG)")


def compare_stocks_live(
    symbols: Sequence[str],
    period: Optional[str] = "1y",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    charts_dir: Optional[Path] = None,
) -> ComparisonResult:
    """Fetch live data for 2+ symbols via Phase 1 fetcher and run Phase 4 comparison."""
    comparator = StockComparator()
    effective_period = None if start_date is not None else period
    result = comparator.compare_symbols(
        symbols=symbols,
        period=effective_period,
        start_date=start_date,
        end_date=end_date,
    )
    source_map = {sym: "Live Yahoo Finance (yfinance)" for sym in result.symbols}
    display_comparison_summary(result, source_map=source_map, charts_dir=charts_dir)
    return result


def compare_stocks_saved_csv(
    csv_paths: Sequence[Path],
    symbols: Optional[Sequence[str]] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    charts_dir: Optional[Path] = None,
) -> ComparisonResult:
    """Load 2+ saved CSV datasets via StockDataFetcher and run Phase 4 comparison."""
    if len(csv_paths) < 2:
        raise ValueError("At least two saved CSV files are required for comparison.")
    if symbols is not None and len(symbols) != len(csv_paths):
        raise ValueError(
            "When specifying both --compare symbols and --csv-files, the counts must match."
        )

    stock_frames: Dict[str, pd.DataFrame] = {}
    source_map: Dict[str, str] = {}

    for idx, csv_path in enumerate(csv_paths):
        path_obj = Path(csv_path)
        raw_symbol = symbols[idx] if symbols is not None else _infer_symbol_from_csv_path(path_obj)
        clean_symbol = StockDataFetcher._validate_symbol(raw_symbol)
        if clean_symbol in stock_frames:
            raise ValueError(
                f"Duplicate stock symbol '{clean_symbol}' across CSV files. "
                "Provide distinct stocks or pass --compare with distinct labels."
            )

        fetcher = StockDataFetcher(symbol=clean_symbol, period="1y")
        stock_frames[clean_symbol] = fetcher.load_from_csv(path_obj)
        source_map[clean_symbol] = f"Saved CSV file ({path_obj.name})"

    comparator = StockComparator()
    result = comparator.compare_dataframes(
        stock_frames,
        start_date=start_date,
        end_date=end_date,
    )
    display_comparison_summary(result, source_map=source_map, charts_dir=charts_dir)
    return result


def compare_stocks_sample(
    symbols: Sequence[str],
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    charts_dir: Optional[Path] = None,
) -> ComparisonResult:
    """Generate deterministic sample datasets for 2+ symbols and compare them offline."""
    sample_frames = build_sample_comparison_data(symbols)
    comparator = StockComparator()
    result = comparator.compare_dataframes(
        sample_frames,
        start_date=start_date,
        end_date=end_date,
    )
    source_map = {
        sym: "Built-in deterministic sample data (65 trading days)"
        for sym in result.symbols
    }
    display_comparison_summary(result, source_map=source_map, charts_dir=charts_dir)
    return result


def display_portfolio_summary(
    result: PortfolioSimulationResult,
    source_map: Dict[str, str],
    charts_dir: Optional[Path] = None,
) -> None:
    """Print Phase 5 hypothetical portfolio performance, benchmark, and chart info."""
    print("\n" + "=" * 75)
    print(f"Phase 5 Hypothetical Portfolio Simulation: {', '.join(result.symbols)}")
    print(
        f"Simulation Period     : {result.start_date} to {result.end_date} "
        f"({result.trading_days} common trading days)"
    )
    print(f"Initial Investment    : {result.initial_investment:,.2f}")
    print("=" * 75)

    print("\n--- Data Sources Used ---")
    for symbol in result.symbols:
        print(f"  - {symbol:<14}: {source_map.get(symbol, 'Unknown')}")

    print("\n--- Portfolio Performance Summary ---")
    print(f"Final Portfolio Value : {result.final_value:,.2f}")
    print(f"Total Profit / Loss   : {result.profit_or_loss:+,.2f}")
    print(f"Total Portfolio Return: {result.total_return * 100:+.2f}%")

    print("\n--- Equal-Weight Benchmark Comparison ---")
    equal_pct = 100.0 / len(result.symbols)
    print(f"Benchmark Weights     : {equal_pct:.2f}% per stock ({len(result.symbols)} stocks)")
    print(f"Benchmark Final Value : {result.benchmark_final_value:,.2f}")
    print(f"Benchmark Profit/Loss : {result.benchmark_profit_or_loss:+,.2f}")
    print(f"Benchmark Return      : {result.benchmark_total_return * 100:+.2f}%")
    print(f"Excess Return vs Bench: {result.excess_return_vs_benchmark * 100:+.2f}%")

    display_rows: List[Dict[str, str]] = []
    for _, row in result.allocation_breakdown.iterrows():
        display_rows.append(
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

    print("\n--- Stock Allocation & Holding Breakdown ---")
    print(pd.DataFrame(display_rows).to_string(index=False))

    if result.notes:
        print("\n--- Date Alignment Notes ---")
        for note in result.notes:
            print(f"  - {note}")

    print("\n--- Assumptions & Disclaimer ---")
    for assumption in result.assumptions:
        print(f"  - {assumption}")

    visualizer = StockVisualizer()
    output_path: Optional[Path] = None
    if charts_dir is not None:
        safe_prefix = StockVisualizer.get_safe_prefix("_".join(result.symbols))
        output_path = Path(charts_dir) / f"{safe_prefix}_portfolio_performance.png"

    fig = visualizer.plot_portfolio_performance(
        result.portfolio_history,
        output_path=output_path,
    )
    chart_title = fig.axes[0].get_title() if fig.axes else "Hypothetical Portfolio Value"
    print("\n--- Phase 5 Portfolio Chart ---")
    if output_path is not None:
        print(f"  - {chart_title} -> saved to {output_path}")
    else:
        print(f"  - {chart_title} (in-memory Figure; pass --charts-dir <folder> to save PNG)")


def simulate_portfolio_live(
    allocations: Dict[str, float],
    initial_investment: float,
    period: Optional[str] = "1y",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    charts_dir: Optional[Path] = None,
) -> PortfolioSimulationResult:
    """Fetch live data via Phase 1 fetcher and run Phase 5 portfolio simulation."""
    simulator = PortfolioSimulator()
    effective_period = None if start_date is not None else period
    result = simulator.simulate_symbols(
        allocations=allocations,
        initial_investment=initial_investment,
        period=effective_period,
        start_date=start_date,
        end_date=end_date,
    )
    source_map = {sym: "Live Yahoo Finance (yfinance)" for sym in result.symbols}
    display_portfolio_summary(result, source_map=source_map, charts_dir=charts_dir)
    return result


def simulate_portfolio_saved_csv(
    csv_paths: Sequence[Path],
    allocations: Dict[str, float],
    initial_investment: float,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    charts_dir: Optional[Path] = None,
) -> PortfolioSimulationResult:
    """Load saved CSVs via StockDataFetcher and run Phase 5 portfolio simulation."""
    if len(csv_paths) != len(allocations):
        raise ValueError(
            "Number of --csv-files must match number of --portfolio symbols."
        )

    stock_frames: Dict[str, pd.DataFrame] = {}
    source_map: Dict[str, str] = {}
    symbols_list = [StockDataFetcher._validate_symbol(s) for s in allocations.keys()]

    for symbol, csv_path in zip(symbols_list, csv_paths):
        path_obj = Path(csv_path)
        fetcher = StockDataFetcher(symbol=symbol, period="1y")
        stock_frames[symbol] = fetcher.load_from_csv(path_obj)
        source_map[symbol] = f"Saved CSV file ({path_obj.name})"

    simulator = PortfolioSimulator()
    result = simulator.simulate_dataframes(
        allocations=allocations,
        initial_investment=initial_investment,
        stock_frames=stock_frames,
        start_date=start_date,
        end_date=end_date,
    )
    display_portfolio_summary(result, source_map=source_map, charts_dir=charts_dir)
    return result


def simulate_portfolio_sample(
    allocations: Dict[str, float],
    initial_investment: float,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    charts_dir: Optional[Path] = None,
) -> PortfolioSimulationResult:
    """Simulate a hypothetical portfolio offline using deterministic sample data."""
    symbols = [StockDataFetcher._validate_symbol(s) for s in allocations.keys()]
    sample_frames = build_sample_comparison_data(symbols)
    simulator = PortfolioSimulator()
    result = simulator.simulate_dataframes(
        allocations=allocations,
        initial_investment=initial_investment,
        stock_frames=sample_frames,
        start_date=start_date,
        end_date=end_date,
    )
    source_map = {
        sym: "Built-in deterministic sample data (65 trading days)"
        for sym in result.symbols
    }
    display_portfolio_summary(result, source_map=source_map, charts_dir=charts_dir)
    return result


def analyze_csv_file(
    csv_path: Path,
    charts_dir: Optional[Path] = None,
) -> Tuple[str, pd.DataFrame, pd.DataFrame, str]:
    """Load a saved CSV dataset via StockDataFetcher and run Phase 2 & 3 pipeline."""
    inferred_symbol = _infer_symbol_from_csv_path(csv_path)
    fetcher = StockDataFetcher(symbol=inferred_symbol, period="1y")
    df = fetcher.load_from_csv(csv_path)

    print(
        f"\nLoaded {len(df)} records from '{csv_path}' "
        f"({fetcher.actual_start_date} to {fetcher.actual_end_date})."
    )
    source_label = f"Saved CSV file ({csv_path.name})"
    enriched_df = run_phase2_analysis(
        label=f"{inferred_symbol} (Saved CSV)",
        raw_df=df,
        data_source_info=source_label,
    )
    run_phase3_visualization(
        symbol=inferred_symbol,
        analyzed_df=enriched_df,
        data_source_info=source_label,
        charts_dir=charts_dir,
    )
    return inferred_symbol, df, enriched_df, source_label


def _handle_single_stock_phase6(
    symbol: str,
    raw_df: pd.DataFrame,
    data_source: str,
    db_path: Path = DEFAULT_DB_PATH,
    save_db: bool = False,
    export_csv: Optional[Path] = None,
    report_path: Optional[Path] = None,
    report_format: str = "markdown",
    overwrite: bool = False,
) -> None:
    """Persist single-stock data/analysis to SQLite, export CSV, and/or write report."""
    if not save_db and export_csv is None and report_path is None:
        return

    preprocessor = StockDataPreprocessor()
    analytics = StockAnalytics(raw_df, preprocessor=preprocessor)
    enriched_df = analytics.compute_indicators()
    summary = analytics.get_summary()
    trend = TrendClassifier().classify(enriched_df)

    if save_db:
        storage = StockStorage(db_path)
        price_counts = storage.save_stock_data(
            symbol=symbol,
            df=raw_df,
            data_source=data_source,
            on_duplicate="skip",
        )
        analysis_id = storage.save_analysis_result(
            symbol=symbol,
            analytics_summary=summary,
            trend_result=trend,
            data_source=data_source,
        )
        print(
            f"\n[SQLite] Saved '{symbol}' to '{db_path}': "
            f"{price_counts['inserted']} inserted, {price_counts['skipped']} duplicate(s) skipped; "
            f"analysis record ID = {analysis_id}."
        )

    if export_csv is not None:
        csv_file = StockStorage.export_dataframe_to_csv(
            enriched_df,
            output_path=export_csv,
            include_index=True,
            overwrite=overwrite,
        )
        print(f"[CSV Export] Exported analyzed stock data to: {csv_file}")

    if report_path is not None:
        generator = ReportGenerator(default_format=report_format)
        generator.generate_single_stock_report(
            symbol=symbol,
            analytics_summary=summary,
            trend_result=trend,
            preprocessing_report=analytics.preprocessing_report,
            data_source=data_source,
            report_format=report_format,
            output_path=report_path,
            overwrite=overwrite,
        )
        print(f"[Report] Generated {report_format} report at: {report_path}")


def _handle_comparison_phase6(
    result: ComparisonResult,
    source_map: Dict[str, str],
    db_path: Path = DEFAULT_DB_PATH,
    save_db: bool = False,
    export_csv: Optional[Path] = None,
    report_path: Optional[Path] = None,
    report_format: str = "markdown",
    overwrite: bool = False,
) -> None:
    """Persist comparison data/results to SQLite, export CSV table, and/or write report."""
    if not save_db and export_csv is None and report_path is None:
        return

    if save_db:
        storage = StockStorage(db_path)
        for symbol in result.symbols:
            analyzed_df = result.per_stock_analytics[symbol]["analyzed_data"]
            ohlcv = analyzed_df[["Open", "High", "Low", "Close", "Volume"]]
            storage.save_stock_data(
                symbol=symbol,
                df=ohlcv,
                data_source=source_map.get(symbol, "unknown"),
                on_duplicate="skip",
            )
        comp_id = storage.save_comparison_result(result, data_sources=source_map)
        print(
            f"\n[SQLite] Saved comparison ({', '.join(result.symbols)}) to '{db_path}' "
            f"(comparison ID = {comp_id})."
        )

    if export_csv is not None:
        csv_file = StockStorage.export_dataframe_to_csv(
            result.summary_table,
            output_path=export_csv,
            include_index=False,
            overwrite=overwrite,
        )
        print(f"[CSV Export] Exported comparison summary table to: {csv_file}")

    if report_path is not None:
        generator = ReportGenerator(default_format=report_format)
        generator.generate_comparison_report(
            comparison_result=result,
            data_sources=source_map,
            report_format=report_format,
            output_path=report_path,
            overwrite=overwrite,
        )
        print(f"[Report] Generated comparison {report_format} report at: {report_path}")


def _handle_portfolio_phase6(
    result: PortfolioSimulationResult,
    source_map: Dict[str, str],
    db_path: Path = DEFAULT_DB_PATH,
    save_db: bool = False,
    export_csv: Optional[Path] = None,
    report_path: Optional[Path] = None,
    report_format: str = "markdown",
    overwrite: bool = False,
) -> None:
    """Persist portfolio simulation to SQLite, export breakdown CSV, and/or write report."""
    if not save_db and export_csv is None and report_path is None:
        return

    if save_db:
        storage = StockStorage(db_path)
        for symbol in result.symbols:
            analyzed_df = result.comparison_result.per_stock_analytics[symbol]["analyzed_data"]
            ohlcv = analyzed_df[["Open", "High", "Low", "Close", "Volume"]]
            storage.save_stock_data(
                symbol=symbol,
                df=ohlcv,
                data_source=source_map.get(symbol, "unknown"),
                on_duplicate="skip",
            )
        sim_id = storage.save_portfolio_simulation(result, data_sources=source_map)
        print(
            f"\n[SQLite] Saved portfolio simulation ({', '.join(result.symbols)}) to "
            f"'{db_path}' (simulation ID = {sim_id})."
        )

    if export_csv is not None:
        csv_file = StockStorage.export_dataframe_to_csv(
            result.allocation_breakdown,
            output_path=export_csv,
            include_index=False,
            overwrite=overwrite,
        )
        print(f"[CSV Export] Exported portfolio allocation breakdown to: {csv_file}")

    if report_path is not None:
        generator = ReportGenerator(default_format=report_format)
        generator.generate_portfolio_report(
            portfolio_result=result,
            data_sources=source_map,
            report_format=report_format,
            output_path=report_path,
            overwrite=overwrite,
        )
        print(f"[Report] Generated portfolio {report_format} report at: {report_path}")


def load_and_analyze_from_db(
    symbol: str,
    db_path: Path = DEFAULT_DB_PATH,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    charts_dir: Optional[Path] = None,
    export_csv: Optional[Path] = None,
    report_path: Optional[Path] = None,
    report_format: str = "markdown",
    overwrite: bool = False,
) -> pd.DataFrame:
    """Retrieve stored OHLCV data from SQLite offline and run Phase 2, 3 & 6 steps."""
    storage = StockStorage(db_path)
    df = storage.load_stock_data(symbol=symbol, start_date=start_date, end_date=end_date)
    clean_symbol = StockDataFetcher._validate_symbol(symbol)
    source_label = f"SQLite database ({db_path.name})"

    print(
        f"\nRetrieved {len(df)} records for '{clean_symbol}' from SQLite '{db_path}' "
        f"({df.index.min().date()} to {df.index.max().date()}) without network fetch."
    )
    enriched_df = run_phase2_analysis(
        label=f"{clean_symbol} (SQLite Storage)",
        raw_df=df,
        data_source_info=source_label,
    )
    run_phase3_visualization(
        symbol=clean_symbol,
        analyzed_df=enriched_df,
        data_source_info=source_label,
        charts_dir=charts_dir,
    )
    _handle_single_stock_phase6(
        symbol=clean_symbol,
        raw_df=df,
        data_source=source_label,
        db_path=db_path,
        save_db=False,
        export_csv=export_csv,
        report_path=report_path,
        report_format=report_format,
        overwrite=overwrite,
    )
    return enriched_df


def list_database_contents(db_path: Path = DEFAULT_DB_PATH) -> None:
    """Display summary of stock datasets, analyses, comparisons, and portfolios in SQLite."""
    storage = StockStorage(db_path)
    print("\n" + "=" * 75)
    print(f"SQLite Database Summary: {db_path}")
    print(f"Tables: {', '.join(storage.list_tables())}")
    print("=" * 75)

    saved_stocks = storage.list_saved_stocks()
    print("\n--- Stored Stock Price Datasets ---")
    if saved_stocks:
        print(pd.DataFrame(saved_stocks).to_string(index=False))
    else:
        print("  (none)")

    analyses = storage.get_analysis_results(limit=5)
    print("\n--- Recent Single-Stock Analysis Runs (max 5) ---")
    if analyses:
        cols = ["id", "symbol", "start_date", "end_date", "trading_days", "latest_close", "trend_label", "created_at"]
        print(pd.DataFrame(analyses)[cols].to_string(index=False))
    else:
        print("  (none)")

    comparisons = storage.get_comparison_results(limit=5)
    print("\n--- Recent Multi-Stock Comparisons (max 5) ---")
    if comparisons:
        rows = [
            {
                "id": c["id"],
                "symbols": ", ".join(c["symbols"]),
                "start": c["common_start_date"],
                "end": c["common_end_date"],
                "days": c["common_trading_days"],
                "created_at": c["created_at"],
            }
            for c in comparisons
        ]
        print(pd.DataFrame(rows).to_string(index=False))
    else:
        print("  (none)")

    portfolios = storage.get_portfolio_simulations(limit=5)
    print("\n--- Recent Hypothetical Portfolio Simulations (max 5) ---")
    if portfolios:
        rows = [
            {
                "id": p["id"],
                "symbols": ", ".join(p["symbols"]),
                "investment": f"{p['initial_investment']:,.2f}",
                "final_value": f"{p['final_value']:,.2f}",
                "return": f"{p['total_return'] * 100:+.2f}%",
                "created_at": p["created_at"],
            }
            for p in portfolios
        ]
        print(pd.DataFrame(rows).to_string(index=False))
    else:
        print("  (none)")


def parse_args() -> argparse.Namespace:
    """Parse optional CLI flags for single-stock, comparison, portfolio, and storage demos."""
    parser = argparse.ArgumentParser(
        description="Smart Stock Trend Analyzer - Phases 1-6 CLI Demo"
    )
    source_group = parser.add_mutually_exclusive_group()
    source_group.add_argument(
        "--csv",
        type=Path,
        help="Path to a saved CSV dataset for single-stock offline analysis.",
    )
    source_group.add_argument(
        "--csv-files",
        nargs="+",
        type=Path,
        help="Paths to 2+ saved CSV datasets for multi-stock offline comparison/portfolio.",
    )
    source_group.add_argument(
        "--sample",
        action="store_true",
        help="Run an offline demonstration using deterministic sample data.",
    )
    source_group.add_argument(
        "--from-db",
        type=str,
        default=None,
        help="Retrieve previously saved stock symbol from SQLite without fetching online.",
    )
    source_group.add_argument(
        "--list-db",
        action="store_true",
        help="List saved datasets, analyses, comparisons, and portfolios in SQLite.",
    )
    parser.add_argument(
        "--compare",
        nargs="+",
        help="Two or more stock ticker symbols to compare (e.g., --compare RELIANCE.NS TCS.NS).",
    )
    parser.add_argument(
        "--portfolio",
        nargs="+",
        help="Two or more stock symbols for Phase 5 portfolio simulation.",
    )
    parser.add_argument(
        "--allocations",
        nargs="+",
        type=float,
        help="Allocation percentages matching --portfolio symbols (must sum to 100).",
    )
    parser.add_argument(
        "--investment",
        type=float,
        default=100000.0,
        help="Hypothetical starting investment amount for --portfolio (default: 100000).",
    )
    parser.add_argument(
        "--period",
        default="1y",
        help="Historical period for live fetching: 1y, 5y, 10y, or 20y (default: 1y).",
    )
    parser.add_argument(
        "--start-date",
        default=None,
        help="Optional start date (YYYY-MM-DD) for custom range or filtering.",
    )
    parser.add_argument(
        "--end-date",
        default=None,
        help="Optional end date (YYYY-MM-DD) for custom range or filtering.",
    )
    parser.add_argument(
        "--charts-dir",
        type=Path,
        default=None,
        help="Optional directory to save generated PNG charts.",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"Optional SQLite database file path (default: {DEFAULT_DB_PATH}).",
    )
    parser.add_argument(
        "--save-db",
        action="store_true",
        help="Save fetched/processed stock data and results into SQLite.",
    )
    parser.add_argument(
        "--export-csv",
        type=Path,
        default=None,
        help="Optional CSV output path to export retrieved/analyzed data or summary tables.",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=None,
        help="Optional output path to save a Markdown or plain-text report.",
    )
    parser.add_argument(
        "--report-format",
        choices=["markdown", "text"],
        default="markdown",
        help="Format for --report output (default: markdown).",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow overwriting existing --export-csv or --report files.",
    )
    return parser.parse_args()


def _prompt_optional_charts_dir() -> Optional[Path]:
    """Ask interactive users whether to save PNG charts to a specific folder."""
    answer = input(
        "\nSave generated charts as PNGs? Enter folder path (or press Enter to skip): "
    ).strip()
    return Path(answer) if answer else None


def _prompt_comparison_symbols() -> List[str]:
    """Prompt user for 2 or more comma-separated stock tickers."""
    while True:
        raw = input(
            "\nEnter 2 or more stock tickers separated by commas "
            "(e.g., RELIANCE.NS, TCS.NS): "
        ).strip()
        parts = [p.strip().upper() for p in raw.split(",") if p.strip()]
        try:
            return StockComparator.validate_symbols(parts)
        except ValueError as exc:
            print(f"Invalid symbols: {exc}")


def _run_interactive_comparison(charts_dir: Optional[Path]) -> None:
    """Interactive workflow for Phase 4 multi-stock comparison."""
    print("\n--- Multi-Stock Comparison Data Source ---")
    print("  1. Fetch live data from Yahoo Finance (requires internet)")
    print("  2. Compare saved CSV files from data/stock_data/ (offline)")
    print("  3. Compare deterministic sample datasets (offline)")

    while True:
        sub_choice = input("\nEnter your choice (1-3): ").strip()
        if sub_choice in {"1", "2", "3"}:
            break
        print("Invalid selection. Enter 1, 2, or 3.")

    if sub_choice == "1":
        symbols = _prompt_comparison_symbols()
        period, start_date, end_date = select_time_range()
        target_dir = charts_dir or _prompt_optional_charts_dir()
        compare_stocks_live(
            symbols=symbols,
            period=period,
            start_date=start_date,
            end_date=end_date,
            charts_dir=target_dir,
        )
        return

    if sub_choice == "2":
        csv_files = sorted(DEFAULT_DATA_DIR.glob("*.csv")) if DEFAULT_DATA_DIR.exists() else []
        if len(csv_files) < 2:
            raise FileNotFoundError(
                f"At least 2 saved CSV files are needed in '{DEFAULT_DATA_DIR}' for offline "
                "CSV comparison. Use --csv-files <path1> <path2> or option 3 (sample data)."
            )
        print("\n--- Available Saved CSV Files ---")
        for idx, path in enumerate(csv_files, start=1):
            print(f"  {idx}. {path.name}")
        raw_indices = input(
            "\nEnter 2+ file numbers separated by commas (e.g., 1, 2): "
        ).strip()
        chosen_paths: List[Path] = []
        for token in raw_indices.split(","):
            token = token.strip()
            if not token.isdigit() or not (1 <= int(token) <= len(csv_files)):
                raise ValueError(f"Invalid CSV file selection '{token}'.")
            chosen_paths.append(csv_files[int(token) - 1])
        target_dir = charts_dir or _prompt_optional_charts_dir()
        compare_stocks_saved_csv(chosen_paths, charts_dir=target_dir)
        return

    symbols = _prompt_comparison_symbols()
    target_dir = charts_dir or _prompt_optional_charts_dir()
    compare_stocks_sample(symbols=symbols, charts_dir=target_dir)


def _prompt_portfolio_inputs(symbols: Sequence[str]) -> Tuple[Dict[str, float], float]:
    """Prompt user for allocation percentages (summing to 100%) and starting capital."""
    while True:
        raw_allocs = input(
            f"\nEnter allocation % for {', '.join(symbols)} separated by commas "
            "(must total 100, e.g., 60, 40): "
        ).strip()
        parts = [p.strip() for p in raw_allocs.split(",") if p.strip()]
        if len(parts) != len(symbols):
            print(f"Please enter exactly {len(symbols)} numbers.")
            continue
        try:
            alloc_dict = {sym: float(val) for sym, val in zip(symbols, parts)}
            PortfolioSimulator.validate_allocations(alloc_dict)
            break
        except ValueError as exc:
            print(f"Invalid allocations: {exc}")

    while True:
        raw_cap = input("\nEnter starting investment amount (e.g., 100000): ").strip()
        try:
            capital = PortfolioSimulator.validate_initial_investment(float(raw_cap))
            return alloc_dict, capital
        except ValueError as exc:
            print(f"Invalid investment amount: {exc}")


def _run_interactive_portfolio(charts_dir: Optional[Path]) -> None:
    """Interactive workflow for Phase 5 hypothetical portfolio simulation."""
    print("\n--- Portfolio Simulation Data Source ---")
    print("  1. Fetch live data from Yahoo Finance (requires internet)")
    print("  2. Load saved CSV files from data/stock_data/ (offline)")
    print("  3. Run with deterministic sample datasets (offline)")

    while True:
        sub_choice = input("\nEnter your choice (1-3): ").strip()
        if sub_choice in {"1", "2", "3"}:
            break
        print("Invalid selection. Enter 1, 2, or 3.")

    if sub_choice == "2":
        csv_files = sorted(DEFAULT_DATA_DIR.glob("*.csv")) if DEFAULT_DATA_DIR.exists() else []
        if len(csv_files) < 2:
            raise FileNotFoundError(
                f"At least 2 saved CSV files are needed in '{DEFAULT_DATA_DIR}' for offline "
                "CSV portfolio simulation. Use --csv-files or option 3 (sample data)."
            )
        print("\n--- Available Saved CSV Files ---")
        for idx, path in enumerate(csv_files, start=1):
            print(f"  {idx}. {path.name}")
        raw_indices = input(
            "\nEnter 2+ file numbers separated by commas (e.g., 1, 2): "
        ).strip()
        chosen_paths: List[Path] = []
        chosen_symbols: List[str] = []
        for token in raw_indices.split(","):
            token = token.strip()
            if not token.isdigit() or not (1 <= int(token) <= len(csv_files)):
                raise ValueError(f"Invalid CSV file selection '{token}'.")
            chosen_path = csv_files[int(token) - 1]
            chosen_paths.append(chosen_path)
            chosen_symbols.append(_infer_symbol_from_csv_path(chosen_path))

        allocations, capital = _prompt_portfolio_inputs(chosen_symbols)
        target_dir = charts_dir or _prompt_optional_charts_dir()
        simulate_portfolio_saved_csv(
            chosen_paths,
            allocations=allocations,
            initial_investment=capital,
            charts_dir=target_dir,
        )
        return

    symbols = _prompt_comparison_symbols()
    allocations, capital = _prompt_portfolio_inputs(symbols)
    if sub_choice == "1":
        period, start_date, end_date = select_time_range()
        target_dir = charts_dir or _prompt_optional_charts_dir()
        simulate_portfolio_live(
            allocations=allocations,
            initial_investment=capital,
            period=period,
            start_date=start_date,
            end_date=end_date,
            charts_dir=target_dir,
        )
        return

    target_dir = charts_dir or _prompt_optional_charts_dir()
    simulate_portfolio_sample(
        allocations=allocations,
        initial_investment=capital,
        charts_dir=target_dir,
    )


def _run_interactive_storage_and_report(args: argparse.Namespace) -> None:
    """Interactive workflow for Phase 6 SQLite storage, CSV export, and report generation."""
    print("\n--- Database Storage, CSV Export & Report Generation ---")
    print("  1. List saved datasets, analyses, comparisons & portfolios in SQLite")
    print("  2. Load saved stock from SQLite, analyze offline, & optionally export/report")
    print("  3. Save sample data (or a CSV file) into SQLite & generate a report")

    while True:
        choice = input("\nEnter your choice (1-3): ").strip()
        if choice in {"1", "2", "3"}:
            break
        print("Invalid selection. Enter 1, 2, or 3.")

    if choice == "1":
        list_database_contents(args.db_path)
        return

    if choice == "2":
        symbol = input("\nEnter stored stock ticker to load (e.g., RELIANCE.NS): ").strip().upper()
        export_str = input("Optional CSV export path (or press Enter to skip): ").strip()
        report_str = input("Optional report file path (or press Enter to skip): ").strip()
        load_and_analyze_from_db(
            symbol=symbol,
            db_path=args.db_path,
            charts_dir=args.charts_dir,
            export_csv=Path(export_str) if export_str else None,
            report_path=Path(report_str) if report_str else None,
            report_format=args.report_format,
            overwrite=args.overwrite,
        )
        return

    use_csv = input("\nLoad from a saved CSV file? (y/n, 'n' uses built-in sample): ").strip().lower()
    if use_csv in {"y", "yes"}:
        csv_path = select_saved_csv()
        symbol, raw_df, _enriched, source_label = analyze_csv_file(
            csv_path, charts_dir=args.charts_dir
        )
    else:
        symbol = "SAMPLE.NS"
        raw_df = build_sample_stock_data()
        source_label = "Built-in deterministic sample data (60 trading days)"
        enriched = run_phase2_analysis(
            label="SAMPLE.NS (Offline Demo)",
            raw_df=raw_df,
            data_source_info=source_label,
        )
        run_phase3_visualization(
            symbol=symbol,
            analyzed_df=enriched,
            data_source_info=source_label,
            charts_dir=args.charts_dir,
        )

    export_str = input("Optional CSV export path (or press Enter to skip): ").strip()
    report_str = input("Optional report file path (or press Enter to skip): ").strip()
    _handle_single_stock_phase6(
        symbol=symbol,
        raw_df=raw_df,
        data_source=source_label,
        db_path=args.db_path,
        save_db=True,
        export_csv=Path(export_str) if export_str else None,
        report_path=Path(report_str) if report_str else None,
        report_format=args.report_format,
        overwrite=args.overwrite,
    )


def main() -> None:
    """Run the Phase 1-6 CLI demonstration."""
    args = parse_args()

    print("=" * 75)
    print("Smart Stock Trend Analyzer - Phases 1-6 CLI Demo")
    print("=" * 75)

    try:
        if args.list_db:
            list_database_contents(args.db_path)
            return

        if args.from_db is not None:
            load_and_analyze_from_db(
                symbol=args.from_db,
                db_path=args.db_path,
                start_date=args.start_date,
                end_date=args.end_date,
                charts_dir=args.charts_dir,
                export_csv=args.export_csv,
                report_path=args.report,
                report_format=args.report_format,
                overwrite=args.overwrite,
            )
            return

        if args.portfolio is not None:
            if args.allocations is None or len(args.allocations) != len(args.portfolio):
                raise ValueError(
                    "When using --portfolio, provide one --allocations percentage for "
                    "each stock symbol (e.g., --portfolio RELIANCE.NS TCS.NS --allocations 60 40)."
                )
            alloc_map = dict(zip(args.portfolio, args.allocations))
            if args.sample:
                port_res = simulate_portfolio_sample(
                    allocations=alloc_map,
                    initial_investment=args.investment,
                    start_date=args.start_date,
                    end_date=args.end_date,
                    charts_dir=args.charts_dir,
                )
                src_map = {
                    s: "Built-in deterministic sample data (65 trading days)"
                    for s in port_res.symbols
                }
            elif args.csv_files is not None:
                port_res = simulate_portfolio_saved_csv(
                    csv_paths=args.csv_files,
                    allocations=alloc_map,
                    initial_investment=args.investment,
                    start_date=args.start_date,
                    end_date=args.end_date,
                    charts_dir=args.charts_dir,
                )
                src_map = {
                    sym: f"Saved CSV file ({Path(p).name})"
                    for sym, p in zip(port_res.symbols, args.csv_files)
                }
            else:
                port_res = simulate_portfolio_live(
                    allocations=alloc_map,
                    initial_investment=args.investment,
                    period=args.period,
                    start_date=args.start_date,
                    end_date=args.end_date,
                    charts_dir=args.charts_dir,
                )
                src_map = {s: "Live Yahoo Finance (yfinance)" for s in port_res.symbols}

            _handle_portfolio_phase6(
                result=port_res,
                source_map=src_map,
                db_path=args.db_path,
                save_db=args.save_db,
                export_csv=args.export_csv,
                report_path=args.report,
                report_format=args.report_format,
                overwrite=args.overwrite,
            )
            return

        if args.csv_files is not None:
            comp_res = compare_stocks_saved_csv(
                csv_paths=args.csv_files,
                symbols=args.compare,
                start_date=args.start_date,
                end_date=args.end_date,
                charts_dir=args.charts_dir,
            )
            src_map = {
                sym: f"Saved CSV file ({Path(p).name})"
                for sym, p in zip(comp_res.symbols, args.csv_files)
            }
            _handle_comparison_phase6(
                result=comp_res,
                source_map=src_map,
                db_path=args.db_path,
                save_db=args.save_db,
                export_csv=args.export_csv,
                report_path=args.report,
                report_format=args.report_format,
                overwrite=args.overwrite,
            )
            return

        if args.compare is not None:
            if args.sample:
                comp_res = compare_stocks_sample(
                    symbols=args.compare,
                    start_date=args.start_date,
                    end_date=args.end_date,
                    charts_dir=args.charts_dir,
                )
                src_map = {
                    s: "Built-in deterministic sample data (65 trading days)"
                    for s in comp_res.symbols
                }
            else:
                comp_res = compare_stocks_live(
                    symbols=args.compare,
                    period=args.period,
                    start_date=args.start_date,
                    end_date=args.end_date,
                    charts_dir=args.charts_dir,
                )
                src_map = {s: "Live Yahoo Finance (yfinance)" for s in comp_res.symbols}

            _handle_comparison_phase6(
                result=comp_res,
                source_map=src_map,
                db_path=args.db_path,
                save_db=args.save_db,
                export_csv=args.export_csv,
                report_path=args.report,
                report_format=args.report_format,
                overwrite=args.overwrite,
            )
            return

        if args.sample:
            sample_df = build_sample_stock_data()
            source_label = "Built-in deterministic sample data (60 trading days)"
            enriched_df = run_phase2_analysis(
                label="SAMPLE.NS (Offline Demo)",
                raw_df=sample_df,
                data_source_info=source_label,
            )
            run_phase3_visualization(
                symbol="SAMPLE.NS",
                analyzed_df=enriched_df,
                data_source_info=source_label,
                charts_dir=args.charts_dir,
            )
            _handle_single_stock_phase6(
                symbol="SAMPLE.NS",
                raw_df=sample_df,
                data_source=source_label,
                db_path=args.db_path,
                save_db=args.save_db,
                export_csv=args.export_csv,
                report_path=args.report,
                report_format=args.report_format,
                overwrite=args.overwrite,
            )
            return

        if args.csv is not None:
            sym, raw_df, _enriched, src_label = analyze_csv_file(
                args.csv, charts_dir=args.charts_dir
            )
            _handle_single_stock_phase6(
                symbol=sym,
                raw_df=raw_df,
                data_source=src_label,
                db_path=args.db_path,
                save_db=args.save_db,
                export_csv=args.export_csv,
                report_path=args.report,
                report_format=args.report_format,
                overwrite=args.overwrite,
            )
            return

        source_choice = select_data_source()

        if source_choice == "1":
            company_name, symbol = select_stock()
            period, start_date, end_date = select_time_range()

            fetcher = StockDataFetcher(
                symbol=symbol,
                period=period,
                start_date=start_date,
                end_date=end_date,
            )

            print(
                f"\nFetching daily historical data for {company_name} ({fetcher.symbol}) "
                f"from {fetcher.start_date} to {fetcher.end_date}..."
            )
            df = fetcher.fetch_data()

            display_stock_summary(company_name, fetcher)
            save_dataset_safely(fetcher)

            source_label = "Live Yahoo Finance (yfinance)"
            enriched_df = run_phase2_analysis(
                label=f"{company_name} ({fetcher.symbol})",
                raw_df=df,
                data_source_info=source_label,
            )
            charts_dir = args.charts_dir or _prompt_optional_charts_dir()
            run_phase3_visualization(
                symbol=fetcher.symbol,
                analyzed_df=enriched_df,
                data_source_info=source_label,
                charts_dir=charts_dir,
            )
            _handle_single_stock_phase6(
                symbol=fetcher.symbol,
                raw_df=df,
                data_source=source_label,
                db_path=args.db_path,
                save_db=args.save_db,
                export_csv=args.export_csv,
                report_path=args.report,
                report_format=args.report_format,
                overwrite=args.overwrite,
            )
            return

        if source_choice == "2":
            csv_path = select_saved_csv()
            charts_dir = args.charts_dir or _prompt_optional_charts_dir()
            sym, raw_df, _enriched, src_label = analyze_csv_file(
                csv_path, charts_dir=charts_dir
            )
            _handle_single_stock_phase6(
                symbol=sym,
                raw_df=raw_df,
                data_source=src_label,
                db_path=args.db_path,
                save_db=args.save_db,
                export_csv=args.export_csv,
                report_path=args.report,
                report_format=args.report_format,
                overwrite=args.overwrite,
            )
            return

        if source_choice == "3":
            sample_df = build_sample_stock_data()
            source_label = "Built-in deterministic sample data (60 trading days)"
            enriched_df = run_phase2_analysis(
                label="SAMPLE.NS (Offline Demo)",
                raw_df=sample_df,
                data_source_info=source_label,
            )
            charts_dir = args.charts_dir or _prompt_optional_charts_dir()
            run_phase3_visualization(
                symbol="SAMPLE.NS",
                analyzed_df=enriched_df,
                data_source_info=source_label,
                charts_dir=charts_dir,
            )
            _handle_single_stock_phase6(
                symbol="SAMPLE.NS",
                raw_df=sample_df,
                data_source=source_label,
                db_path=args.db_path,
                save_db=args.save_db,
                export_csv=args.export_csv,
                report_path=args.report,
                report_format=args.report_format,
                overwrite=args.overwrite,
            )
            return

        if source_choice == "4":
            _run_interactive_comparison(args.charts_dir)
            return

        if source_choice == "5":
            _run_interactive_portfolio(args.charts_dir)
            return

        _run_interactive_storage_and_report(args)

    except (ValueError, FileNotFoundError, FileExistsError) as exc:
        print(f"\nInput/File Error: {exc}")
    except EmptyStockDataError as exc:
        print(f"\nNo Data Available: {exc}")
    except (
        NetworkFetchError,
        StockComparisonError,
        PortfolioSimulationError,
        StorageError,
        ReportGenerationError,
    ) as exc:
        print(f"\nOperation/Database/Network Error: {exc}")
    except KeyboardInterrupt:
        print("\nOperation cancelled by user.")


if __name__ == "__main__":
    main()
