"""Streamlit web application for Smart Stock Trend Analyzer (Phase 7).

Run with:
    streamlit run app.py

This interface orchestrates all modules built across Phases 1-6:
- Tab 1: Single Stock Analysis (Phases 1-3)
- Tab 2: Stock Comparison (Phase 4)
- Tab 3: Portfolio Simulator (Phase 5)
- Tab 4: Saved Data and Reports (Phase 6)

Note: The original Phase 1-6 CLI demo commands remain preserved in ``cli.py``
(and via ``python app.py --sample`` when executed directly without Streamlit).
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

# Preserve backward-compatible imports for Phases 1-6 CLI tests and direct CLI calls
from cli import (  # noqa: F401
    _handle_single_stock_phase6,
    analyze_csv_file,
    build_sample_comparison_data,
    build_sample_stock_data,
    compare_stocks_live,
    compare_stocks_sample,
    compare_stocks_saved_csv,
    list_database_contents,
    load_and_analyze_from_db,
    main as cli_main,
    run_phase2_analysis,
    run_phase3_visualization,
    simulate_portfolio_live,
    simulate_portfolio_sample,
    simulate_portfolio_saved_csv,
)
from src.portfolio_simulator import PortfolioSimulationError, PortfolioSimulator
from src.report_generator import ReportGenerationError
from src.stock_comparator import StockComparisonError
from src.stock_data_fetcher import (
    DEFAULT_DATA_DIR,
    StockDataFetcher,
    StockDataFetcherError,
)
from src.storage import (
    DEFAULT_DB_PATH,
    DuplicateRecordError,
    RecordNotFoundError,
    StockStorage,
    StorageError,
)
from src.ui_service import (
    DATA_SOURCE_OPTIONS,
    PRESET_STOCK_OPTIONS,
    SUPPORTED_PERIODS,
    dataframe_to_csv_bytes,
    generate_report_text,
    infer_symbol_from_csv,
    list_saved_csv_files,
    load_single_stock_data,
    parse_symbol_list,
    run_comparison_pipeline,
    run_portfolio_pipeline,
    run_single_stock_pipeline,
)


@st.cache_data(ttl=900, show_spinner=False)
def _cached_live_fetch(
    symbol: str,
    period: Optional[str],
    start_iso: Optional[str],
    end_iso: Optional[str],
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Cache raw Yahoo Finance downloads for 15 minutes to avoid redundant API calls."""
    fetcher = StockDataFetcher(
        symbol=symbol,
        period=period,
        start_date=start_iso,
        end_date=end_iso,
    )
    df = fetcher.fetch_data()
    return df, fetcher.get_data_summary()


def _live_fetch_with_copy(
    symbol: str,
    period: Optional[str],
    start_date: Optional[Any],
    end_date: Optional[Any],
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Return a defensive copy of cached live Yahoo Finance data to prevent mutation."""
    start_iso = start_date.isoformat() if isinstance(start_date, date) else start_date
    end_iso = end_date.isoformat() if isinstance(end_date, date) else end_date
    df, meta = _cached_live_fetch(symbol, period, start_iso, end_iso)
    return df.copy(), dict(meta)


def _fmt_metric_pct(val: Optional[float], decimals: int = 2) -> str:
    if val is None or pd.isna(val):
        return "Unavailable"
    return f"{float(val) * 100:+.{decimals}f}%"


def _fmt_vol_pct(val: Optional[float], decimals: int = 2) -> str:
    if val is None or pd.isna(val):
        return "Unavailable"
    return f"{float(val) * 100:.{decimals}f}%"


def _fmt_price(val: Optional[float]) -> str:
    if val is None or pd.isna(val):
        return "Unavailable"
    return f"{float(val):,.2f}"


def _render_period_controls(key_prefix: str) -> Tuple[Optional[str], Optional[date], Optional[date]]:
    """Render standard period selector (1y/5y/10y/20y) or custom start/end dates."""
    range_mode = st.radio(
        "Date Range Mode",
        options=("Preset Period", "Custom Dates"),
        horizontal=True,
        key=f"{key_prefix}_range_mode",
    )
    if range_mode == "Preset Period":
        period = st.selectbox(
            "Historical Period",
            options=SUPPORTED_PERIODS,
            index=0,
            key=f"{key_prefix}_period",
        )
        return period, None, None

    today = date.today()
    col1, col2 = st.columns(2)
    with col1:
        start_dt = st.date_input(
            "Start Date",
            value=today - timedelta(days=365),
            max_value=today,
            key=f"{key_prefix}_start",
        )
    with col2:
        end_dt = st.date_input(
            "End Date",
            value=today,
            max_value=today,
            key=f"{key_prefix}_end",
        )
    return None, start_dt, end_dt


def _render_single_stock_tab(db_path: Path) -> None:
    """Render Tab 1: Single Stock Analysis (Phases 1-3)."""
    st.subheader("Single Stock Analysis")
    st.caption(
        "Fetch or load historical daily prices, inspect technical indicators and "
        "rule-based trend classification, and explore Matplotlib charts."
    )

    col_left, col_mid, col_right = st.columns([1.4, 1.2, 1.4])
    with col_left:
        preset_label = st.selectbox(
            "Select Stock",
            options=list(PRESET_STOCK_OPTIONS.keys()),
            key="single_preset",
        )
        preset_val = PRESET_STOCK_OPTIONS[preset_label]
        if preset_val == "CUSTOM":
            symbol_input = st.text_input(
                "Custom Yahoo Finance Ticker",
                value="HDFCBANK.NS",
                help="Use Yahoo Finance suffix like .NS for NSE stocks (e.g., TCS.NS).",
                key="single_custom_symbol",
            )
        else:
            symbol_input = preset_val

    with col_mid:
        source_mode = st.selectbox(
            "Data Source",
            options=DATA_SOURCE_OPTIONS,
            index=0,
            key="single_source",
        )
        selected_csv: Optional[Path] = None
        if source_mode == "Saved CSV File":
            csv_files = list_saved_csv_files()
            if csv_files:
                selected_csv = st.selectbox(
                    "Choose CSV File",
                    options=csv_files,
                    format_func=lambda p: p.name,
                    key="single_csv_choice",
                )
            else:
                st.warning(f"No CSV files found in '{DEFAULT_DATA_DIR}'.")

    with col_right:
        if source_mode in {"Live Yahoo Finance", "SQLite Database"}:
            period, start_dt, end_dt = _render_period_controls("single")
        else:
            period, start_dt, end_dt = "1y", None, None
            st.info("Period selector applies to Live Yahoo Finance or SQLite queries.")

    if st.button("Run Single Stock Analysis", type="primary", key="btn_run_single"):
        try:
            with st.spinner("Loading and analyzing stock data..."):
                raw_df, data_source_label, fetch_meta = load_single_stock_data(
                    symbol=symbol_input,
                    source_mode=source_mode,
                    period=period,
                    start_date=start_dt,
                    end_date=end_dt,
                    csv_path=selected_csv,
                    db_path=db_path,
                    live_fetch_fn=_live_fetch_with_copy,
                )
                payload = run_single_stock_pipeline(
                    symbol=symbol_input,
                    raw_df=raw_df,
                    data_source=data_source_label,
                    fetch_metadata=fetch_meta,
                )
                st.session_state["single_payload"] = payload
        except (
            ValueError,
            FileNotFoundError,
            StockDataFetcherError,
            StorageError,
        ) as exc:
            st.error(f"Could not analyze '{symbol_input}': {exc}")

    payload = st.session_state.get("single_payload")
    if not payload:
        st.info("Choose a stock and data source above, then click **Run Single Stock Analysis**.")
        return

    summary = payload["summary"]
    trend = payload["trend"]
    prep = payload["preprocessing_report"]

    st.success(
        f"Displaying **{payload['symbol']}** | Data Source: **{payload['data_source']}** | "
        f"Actual Range: **{summary['start_date']}** to **{summary['end_date']}** "
        f"({summary['total_trading_days']} trading days)"
    )

    if payload.get("fetch_metadata", {}).get("is_partial_history"):
        st.warning(
            f"Note: Provider history starts on {summary['start_date']}, which is shorter "
            "than the requested lookback period."
        )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Latest Close", _fmt_price(summary["latest_close"]), _fmt_metric_pct(summary["latest_daily_return"]))
    m2.metric("Cumulative Return", _fmt_metric_pct(summary["cumulative_return"]))
    m3.metric("20d / 50d SMA", f"{_fmt_price(summary['sma_20'])} / {_fmt_price(summary['sma_50'])}")
    m4.metric(
        "Volatility (20d / Ann.)",
        f"{_fmt_vol_pct(summary['rolling_volatility'])} / {_fmt_vol_pct(summary['annualized_volatility'])}",
    )

    st.markdown(f"### Trend Classification: `{trend.label}` (as of {trend.as_of_date})")
    st.write(trend.reason)
    with st.expander("Explainable Trend Rule, Preprocessing & Availability Details"):
        st.write(
            f"**Preprocessing:** Initial rows: {prep.get('initial_rows', summary['total_trading_days'])} | "
            f"Missing rows dropped: {prep.get('missing_rows_removed', 0)} | "
            f"Duplicate dates removed: {prep.get('duplicates_removed', 0)}"
        )
        st.write(f"**Volatility Method:** {summary['volatility_method']}")
        notes = summary["availability"]["notes"]
        if notes:
            for note in notes:
                st.write(f"- {note}")

    st.markdown("### Visualizations")
    charts = payload["charts"]
    c1, c2 = st.columns(2)
    with c1:
        st.pyplot(charts["closing_price"], clear_figure=False)
        st.pyplot(charts["daily_returns"], clear_figure=False)
    with c2:
        st.pyplot(charts["moving_averages"], clear_figure=False)
        st.pyplot(charts["rolling_volatility"], clear_figure=False)

    if "volume" in charts:
        st.pyplot(charts["volume"], clear_figure=False)

    with st.expander("Preview Analyzed Data (First & Last 5 Rows)"):
        st.write("**First 5 Trading Days**")
        st.dataframe(payload["analyzed_df"].head(5), width="stretch")
        st.write("**Last 5 Trading Days**")
        st.dataframe(payload["analyzed_df"].tail(5), width="stretch")


def _render_csv_mapping_inputs(symbols: List[str], key_prefix: str) -> Optional[Dict[str, Path]]:
    """Render per-symbol CSV selectors when Saved CSV File mode is chosen for multi-stock tabs."""
    csv_files = list_saved_csv_files()
    if not csv_files:
        st.warning(f"No saved CSV files found in '{DEFAULT_DATA_DIR}'.")
        return None

    csv_map: Dict[str, Path] = {}
    cols = st.columns(min(len(symbols), 3))
    for idx, sym in enumerate(symbols):
        default_idx = 0
        for file_idx, file_path in enumerate(csv_files):
            if infer_symbol_from_csv(file_path) == sym:
                default_idx = file_idx
                break
        with cols[idx % len(cols)]:
            chosen = st.selectbox(
                f"CSV for {sym}",
                options=csv_files,
                index=default_idx,
                format_func=lambda p: p.name,
                key=f"{key_prefix}_csv_{sym}",
            )
            csv_map[sym] = chosen
    return csv_map


def _render_comparison_tab(db_path: Path) -> None:
    """Render Tab 2: Multi-Stock Comparison (Phase 4)."""
    st.subheader("Multi-Stock Comparison")
    st.caption(
        "Compare two or more stocks fairly over their common trading date range "
        "using percentage-normalized performance (Base = 100)."
    )

    col_left, col_mid, col_right = st.columns([1.4, 1.2, 1.4])
    with col_left:
        raw_symbols = st.text_input(
            "Stock Symbols (comma-separated, at least 2)",
            value="RELIANCE.NS, TCS.NS",
            key="comp_symbols",
        )
    with col_mid:
        source_mode = st.selectbox(
            "Data Source",
            options=DATA_SOURCE_OPTIONS,
            index=0,
            key="comp_source",
        )
    with col_right:
        if source_mode in {"Live Yahoo Finance", "SQLite Database"}:
            period, start_dt, end_dt = _render_period_controls("comp")
        else:
            period, start_dt, end_dt = "1y", None, None
            st.info("Comparison aligns automatically to common dates.")

    csv_map: Optional[Dict[str, Path]] = None
    parsed_symbols: Optional[List[str]] = None
    try:
        parsed_symbols = parse_symbol_list(raw_symbols)
        if source_mode == "Saved CSV File":
            csv_map = _render_csv_mapping_inputs(parsed_symbols, "comp")
    except ValueError as exc:
        st.warning(str(exc))

    if st.button("Compare Stocks", type="primary", key="btn_run_comp"):
        try:
            symbols = parse_symbol_list(raw_symbols)
            if source_mode == "Saved CSV File" and not csv_map:
                raise ValueError("Please provide saved CSV files for all selected stocks.")
            with st.spinner("Aligning dates and comparing stocks..."):
                comp_payload = run_comparison_pipeline(
                    symbols=symbols,
                    source_mode=source_mode,
                    period=period,
                    start_date=start_dt,
                    end_date=end_dt,
                    csv_paths_map=csv_map,
                    db_path=db_path,
                    live_fetch_fn=_live_fetch_with_copy,
                )
                st.session_state["comparison_payload"] = comp_payload
        except (ValueError, StockComparisonError, StockDataFetcherError, StorageError) as exc:
            st.error(f"Comparison error: {exc}")

    comp_payload = st.session_state.get("comparison_payload")
    if not comp_payload:
        st.info("Enter 2+ stock symbols above and click **Compare Stocks**.")
        return

    result = comp_payload["result"]
    source_map = comp_payload["source_map"]

    st.success(
        f"Compared **{', '.join(result.symbols)}** | Common Range: "
        f"**{result.common_start_date}** to **{result.common_end_date}** "
        f"({result.common_trading_days} common trading days)"
    )

    st.write("**Data Sources:** " + " | ".join(f"{s}: {source_map.get(s, 'Unknown')}" for s in result.symbols))

    display_rows = []
    for _, row in result.summary_table.iterrows():
        display_rows.append(
            {
                "Symbol": row["Symbol"],
                "Start Close": _fmt_price(row["Start_Close"]),
                "Latest Close": _fmt_price(row["Latest_Close"]),
                "Norm. End (Base=100)": _fmt_price(row["Normalized_End"]),
                "Total Return": _fmt_metric_pct(row["Total_Return"]),
                "Avg Daily Return": _fmt_metric_pct(row["Avg_Daily_Return"], decimals=4),
                "20d Daily Vol": _fmt_vol_pct(row["Rolling_Volatility_20d"]),
                "Ann. Vol (252d)": _fmt_vol_pct(row["Annualized_Volatility"]),
                "Trend": row["Trend"],
            }
        )
    st.dataframe(pd.DataFrame(display_rows), width="stretch", hide_index=True)

    st.pyplot(comp_payload["chart"], clear_figure=False)

    with st.expander("Trend Explanations, Alignment Notes & Volatility Method"):
        st.write(f"**Volatility Method:** {result.volatility_method}")
        for _, row in result.summary_table.iterrows():
            st.write(f"- **{row['Symbol']} ({row['Trend']})**: {row['Trend_Reason']}")
        for note in result.notes:
            st.write(f"- *Alignment Note:* {note}")


def _render_portfolio_tab(db_path: Path) -> None:
    """Render Tab 3: Hypothetical Portfolio Simulator (Phase 5)."""
    st.subheader("Hypothetical Portfolio Simulator")
    st.warning(
        "**Educational Disclaimer:** This simulator models a strictly hypothetical "
        "historical buy-and-hold allocation. It is NOT financial advice, a trading "
        "recommendation, or a forecast of future returns."
    )

    col_left, col_mid, col_right = st.columns([1.4, 1.2, 1.4])
    with col_left:
        raw_symbols = st.text_input(
            "Portfolio Symbols (comma-separated, at least 2)",
            value="RELIANCE.NS, TCS.NS",
            key="port_symbols",
        )
        initial_investment = st.number_input(
            "Hypothetical Starting Investment",
            min_value=1.0,
            value=100000.0,
            step=5000.0,
            format="%.2f",
            key="port_investment",
        )
    with col_mid:
        source_mode = st.selectbox(
            "Data Source",
            options=DATA_SOURCE_OPTIONS,
            index=0,
            key="port_source",
        )
    with col_right:
        if source_mode in {"Live Yahoo Finance", "SQLite Database"}:
            period, start_dt, end_dt = _render_period_controls("port")
        else:
            period, start_dt, end_dt = "1y", None, None
            st.info("Simulation aligns automatically to common trading dates.")

    allocations: Dict[str, float] = {}
    csv_map: Optional[Dict[str, Path]] = None
    symbols_valid = False

    try:
        parsed_symbols = parse_symbol_list(raw_symbols)
        symbols_valid = True
        st.markdown("**Portfolio Allocations (%) — Must Total 100%**")
        alloc_cols = st.columns(min(len(parsed_symbols), 4))
        running_default = 0.0
        for idx, sym in enumerate(parsed_symbols):
            if idx < len(parsed_symbols) - 1:
                default_pct = round(100.0 / len(parsed_symbols), 2)
                running_default += default_pct
            else:
                default_pct = round(100.0 - running_default, 2)
            with alloc_cols[idx % len(alloc_cols)]:
                allocations[sym] = st.number_input(
                    f"{sym} (%)",
                    min_value=0.0,
                    max_value=100.0,
                    value=default_pct,
                    step=5.0,
                    format="%.2f",
                    key=f"port_alloc_{sym}",
                )

        total_alloc = sum(allocations.values())
        if abs(total_alloc - 100.0) <= PortfolioSimulator.ALLOCATION_TOLERANCE_PCT:
            st.caption(f"Total Allocation: **{total_alloc:.2f}%** (valid)")
        else:
            st.error(f"Total Allocation is **{total_alloc:.2f}%** — adjust weights to equal **100.00%**.")

        if source_mode == "Saved CSV File":
            csv_map = _render_csv_mapping_inputs(parsed_symbols, "port")
    except ValueError as exc:
        st.warning(str(exc))

    if st.button("Run Portfolio Simulation", type="primary", key="btn_run_port"):
        try:
            if not symbols_valid:
                parse_symbol_list(raw_symbols)
            PortfolioSimulator.validate_allocations(allocations)
            PortfolioSimulator.validate_initial_investment(initial_investment)
            if source_mode == "Saved CSV File" and not csv_map:
                raise ValueError("Please provide saved CSV files for all portfolio stocks.")

            with st.spinner("Running historical buy-and-hold simulation..."):
                port_payload = run_portfolio_pipeline(
                    allocations=allocations,
                    initial_investment=float(initial_investment),
                    source_mode=source_mode,
                    period=period,
                    start_date=start_dt,
                    end_date=end_dt,
                    csv_paths_map=csv_map,
                    db_path=db_path,
                    live_fetch_fn=_live_fetch_with_copy,
                )
                st.session_state["portfolio_payload"] = port_payload
        except (
            ValueError,
            PortfolioSimulationError,
            StockComparisonError,
            StockDataFetcherError,
            StorageError,
        ) as exc:
            st.error(f"Portfolio simulation error: {exc}")

    port_payload = st.session_state.get("portfolio_payload")
    if not port_payload:
        st.info("Configure stocks, allocations (100%), and capital above, then click **Run Portfolio Simulation**.")
        return

    result = port_payload["result"]
    source_map = port_payload["source_map"]

    st.success(
        f"Hypothetical Portfolio Simulation ({', '.join(result.symbols)}) | "
        f"Period: **{result.start_date}** to **{result.end_date}** ({result.trading_days} trading days)"
    )
    st.write("**Data Sources:** " + " | ".join(f"{s}: {source_map.get(s, 'Unknown')}" for s in result.symbols))

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Initial Investment", f"{result.initial_investment:,.2f}")
    k2.metric("Final Portfolio Value", f"{result.final_value:,.2f}", f"{result.profit_or_loss:+,.2f}")
    k3.metric("Portfolio Return", f"{result.total_return * 100:+.2f}%")
    k4.metric(
        "Equal-Weight Benchmark",
        f"{result.benchmark_final_value:,.2f}",
        f"{result.benchmark_total_return * 100:+.2f}% (Diff: {result.excess_return_vs_benchmark * 100:+.2f}%)",
    )

    st.markdown("### Allocation & Holding Breakdown")
    bd_rows = []
    for _, row in result.allocation_breakdown.iterrows():
        bd_rows.append(
            {
                "Symbol": row["Symbol"],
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
    st.dataframe(pd.DataFrame(bd_rows), width="stretch", hide_index=True)

    st.pyplot(port_payload["chart"], clear_figure=False)

    with st.expander("Simulation Assumptions & Date Alignment Notes"):
        for note in result.notes:
            st.write(f"- *Alignment Note:* {note}")
        for assumption in result.assumptions:
            st.write(f"- {assumption}")


def _render_storage_and_reports_tab(db_path: Path) -> None:
    """Render Tab 4: Saved Data, CSV Exports, and Report Downloads (Phase 6)."""
    st.subheader("Saved Data and Reports")
    st.caption(
        "Persist datasets and results in SQLite, load previously stored stocks offline, "
        "export CSVs, and download Markdown or plain-text reports."
    )

    try:
        storage = StockStorage(db_path)
    except (ValueError, StorageError) as exc:
        st.error(f"Could not open SQLite database '{db_path}': {exc}")
        return

    st.markdown("### 1. Save Current Session Results to SQLite")
    dup_policy = st.selectbox(
        "Duplicate Price Record Policy (stock_prices)",
        options=("skip", "replace", "error"),
        index=0,
        help="Default 'skip' preserves existing (symbol, date) rows without overwriting.",
        key="db_dup_policy",
    )

    single_payload = st.session_state.get("single_payload")
    comp_payload = st.session_state.get("comparison_payload")
    port_payload = st.session_state.get("portfolio_payload")

    s_col1, s_col2, s_col3 = st.columns(3)
    with s_col1:
        if st.button(
            "Save Single-Stock Analysis",
            disabled=single_payload is None,
            key="btn_save_single_db",
        ):
            try:
                counts = storage.save_stock_data(
                    single_payload["symbol"],
                    single_payload["raw_df"],
                    data_source=single_payload["data_source"],
                    on_duplicate=dup_policy,
                )
                aid = storage.save_analysis_result(
                    single_payload["symbol"],
                    single_payload["summary"],
                    trend_result=single_payload["trend"],
                    data_source=single_payload["data_source"],
                )
                st.success(
                    f"Saved '{single_payload['symbol']}': {counts['inserted']} inserted, "
                    f"{counts['skipped']} skipped, {counts['updated']} updated (Analysis ID {aid})."
                )
            except (DuplicateRecordError, StorageError, ValueError) as exc:
                st.error(str(exc))

    with s_col2:
        if st.button(
            "Save Stock Comparison",
            disabled=comp_payload is None,
            key="btn_save_comp_db",
        ):
            try:
                comp_res = comp_payload["result"]
                for sym in comp_res.symbols:
                    ohlcv = comp_res.per_stock_analytics[sym]["analyzed_data"][
                        ["Open", "High", "Low", "Close", "Volume"]
                    ]
                    storage.save_stock_data(
                        sym,
                        ohlcv,
                        data_source=comp_payload["source_map"].get(sym, "unknown"),
                        on_duplicate=dup_policy,
                    )
                cid = storage.save_comparison_result(comp_res, data_sources=comp_payload["source_map"])
                st.success(f"Saved comparison ({', '.join(comp_res.symbols)}) as ID {cid}.")
            except (DuplicateRecordError, StorageError, ValueError) as exc:
                st.error(str(exc))

    with s_col3:
        if st.button(
            "Save Portfolio Simulation",
            disabled=port_payload is None,
            key="btn_save_port_db",
        ):
            try:
                port_res = port_payload["result"]
                for sym in port_res.symbols:
                    ohlcv = port_res.comparison_result.per_stock_analytics[sym]["analyzed_data"][
                        ["Open", "High", "Low", "Close", "Volume"]
                    ]
                    storage.save_stock_data(
                        sym,
                        ohlcv,
                        data_source=port_payload["source_map"].get(sym, "unknown"),
                        on_duplicate=dup_policy,
                    )
                pid = storage.save_portfolio_simulation(port_res, data_sources=port_payload["source_map"])
                st.success(f"Saved portfolio simulation ({', '.join(port_res.symbols)}) as ID {pid}.")
            except (DuplicateRecordError, StorageError, ValueError) as exc:
                st.error(str(exc))

    st.divider()
    st.markdown("### 2. Browse & Retrieve Saved Data from SQLite")
    saved_stocks = storage.list_saved_stocks()
    if saved_stocks:
        st.dataframe(pd.DataFrame(saved_stocks), width="stretch", hide_index=True)
        stored_symbols = [row["symbol"] for row in saved_stocks]
        l_col1, l_col2 = st.columns([2, 1])
        with l_col1:
            chosen_db_symbol = st.selectbox(
                "Select Stored Stock Symbol",
                options=stored_symbols,
                key="db_load_symbol",
            )
        with l_col2:
            if st.button("Load & Analyze from SQLite", key="btn_load_from_db"):
                try:
                    raw_db_df, src_label, meta = load_single_stock_data(
                        symbol=chosen_db_symbol,
                        source_mode="SQLite Database",
                        db_path=db_path,
                    )
                    st.session_state["single_payload"] = run_single_stock_pipeline(
                        symbol=chosen_db_symbol,
                        raw_df=raw_db_df,
                        data_source=src_label,
                        fetch_metadata=meta,
                    )
                    single_payload = st.session_state["single_payload"]
                    st.success(
                        f"Loaded {len(raw_db_df)} rows for {chosen_db_symbol} from SQLite "
                        "and refreshed Single Stock Analysis!"
                    )
                except (RecordNotFoundError, StorageError, ValueError) as exc:
                    st.error(str(exc))
    else:
        st.info("No stock price datasets are currently saved in SQLite.")

    with st.expander("View Saved Analysis, Comparison, and Portfolio History"):
        analyses = storage.get_analysis_results(limit=10)
        if analyses:
            st.write("**Recent Single-Stock Analyses**")
            st.dataframe(
                pd.DataFrame(analyses)[
                    ["id", "symbol", "start_date", "end_date", "latest_close", "trend_label", "created_at"]
                ],
                width="stretch",
                hide_index=True,
            )
        comparisons = storage.get_comparison_results(limit=10)
        if comparisons:
            st.write("**Recent Multi-Stock Comparisons**")
            st.dataframe(
                pd.DataFrame(
                    [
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
                ),
                width="stretch",
                hide_index=True,
            )
        portfolios = storage.get_portfolio_simulations(limit=10)
        if portfolios:
            st.write("**Recent Hypothetical Portfolio Simulations**")
            st.dataframe(
                pd.DataFrame(
                    [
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
                ),
                width="stretch",
                hide_index=True,
            )

    st.divider()
    st.markdown("### 3. CSV Exports & Report Downloads")
    exp_col, rep_col = st.columns(2)

    with exp_col:
        st.write("**CSV Exports**")
        if single_payload is not None:
            st.download_button(
                label=f"Download {single_payload['symbol']} Analyzed CSV",
                data=dataframe_to_csv_bytes(single_payload["analyzed_df"], include_index=True),
                file_name=f"{single_payload['symbol'].replace('.', '_')}_analyzed.csv",
                mime="text/csv",
                key="dl_single_csv",
            )
        if comp_payload is not None:
            st.download_button(
                label="Download Stock Comparison Summary CSV",
                data=dataframe_to_csv_bytes(comp_payload["result"].summary_table, include_index=False),
                file_name="stock_comparison_summary.csv",
                mime="text/csv",
                key="dl_comp_csv",
            )
        if port_payload is not None:
            st.download_button(
                label="Download Portfolio Breakdown CSV",
                data=dataframe_to_csv_bytes(
                    port_payload["result"].allocation_breakdown, include_index=False
                ),
                file_name="portfolio_allocation_breakdown.csv",
                mime="text/csv",
                key="dl_port_csv",
            )
        if single_payload is None and comp_payload is None and port_payload is None:
            st.info("Run an analysis, comparison, or portfolio simulation to enable CSV downloads.")

    with rep_col:
        st.write("**Generate & Download Reports**")
        available_kinds: List[Tuple[str, str, Dict[str, Any]]] = []
        if single_payload is not None:
            available_kinds.append(("Single Stock Analysis", "single", single_payload))
        if comp_payload is not None:
            available_kinds.append(("Multi-Stock Comparison", "comparison", comp_payload))
        if port_payload is not None:
            available_kinds.append(("Hypothetical Portfolio Simulation", "portfolio", port_payload))

        if not available_kinds:
            st.info("Run any workflow in Tabs 1–3 (or load from SQLite above) to generate a report.")
        else:
            kind_labels = [item[0] for item in available_kinds]
            chosen_label = st.selectbox("Report Type", options=kind_labels, key="report_kind_choice")
            report_fmt = st.radio(
                "Report Format",
                options=("markdown", "text"),
                horizontal=True,
                key="report_fmt_choice",
            )
            chosen_kind, chosen_payload = next(
                (kind, pl) for lbl, kind, pl in available_kinds if lbl == chosen_label
            )
            try:
                report_content = generate_report_text(
                    report_kind=chosen_kind,
                    payload=chosen_payload,
                    report_format=report_fmt,
                )
                ext = "md" if report_fmt == "markdown" else "txt"
                mime = "text/markdown" if report_fmt == "markdown" else "text/plain"
                st.download_button(
                    label=f"Download {chosen_label} Report (.{ext})",
                    data=report_content.encode("utf-8"),
                    file_name=f"smart_stock_{chosen_kind}_report.{ext}",
                    mime=mime,
                    key="dl_report_btn",
                )
                with st.expander("Preview Generated Report"):
                    if report_fmt == "markdown":
                        st.markdown(report_content)
                    else:
                        st.text(report_content)
            except (ValueError, ReportGenerationError) as exc:
                st.error(f"Could not generate report: {exc}")


def render_streamlit_app() -> None:
    """Render the complete 4-tab Streamlit application."""
    st.set_page_config(
        page_title="Smart Stock Trend Analyzer",
        layout="wide",
    )

    st.title("Smart Stock Trend Analyzer")
    st.caption(
        "An Explainable Stock Market Analytics and Portfolio Simulation System — "
        "for educational and historical analysis only (not financial advice or future prediction)."
    )

    with st.sidebar:
        st.header("Configuration")
        db_input = st.text_input(
            "SQLite Database Path",
            value=str(DEFAULT_DB_PATH),
            help="Database file used by Tab 4 and SQLite data-source queries.",
            key="sidebar_db_path",
        )
        db_path = Path(db_input.strip() or str(DEFAULT_DB_PATH))

        csv_files = list_saved_csv_files()
        st.write(f"**Saved CSV Files (`data/stock_data`):** {len(csv_files)}")
        st.divider()
        st.markdown(
            "**Quick Offline Tip:**\n"
            "Select **Deterministic Sample Data** or **Saved CSV File** in any tab "
            "to explore features without internet access."
        )

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "Single Stock Analysis",
            "Stock Comparison",
            "Portfolio Simulator",
            "Saved Data and Reports",
        ]
    )

    with tab1:
        _render_single_stock_tab(db_path)
    with tab2:
        _render_comparison_tab(db_path)
    with tab3:
        _render_portfolio_tab(db_path)
    with tab4:
        _render_storage_and_reports_tab(db_path)


if st.runtime.exists():
    render_streamlit_app()
elif __name__ == "__main__":
    cli_main()
