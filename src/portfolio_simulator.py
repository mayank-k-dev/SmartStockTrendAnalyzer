"""Hypothetical historical portfolio simulator module for Phase 5.

This module defines ``PortfolioSimulator`` and ``PortfolioSimulationResult`` to
simulate how a hypothetical starting capital allocation across two or more stocks
would have performed over a chosen historical period.

Strict safeguards and disclaimers:
- This is strictly a historical hypothetical simulation, NOT a price prediction,
  financial advice, or buy/sell recommendation.
- Reuses Phase 1 ``StockDataFetcher``, Phase 2 ``StockDataPreprocessor`` /
  ``StockAnalytics``, and Phase 4 ``StockComparator`` for date alignment and
  data validation.
- Never fabricates missing prices or silently drops selected stocks.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
import math
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple, Union

import pandas as pd

from src.stock_comparator import (
    ComparisonResult,
    StockComparator,
    StockComparisonError,
)
from src.stock_data_fetcher import DEFAULT_DATA_DIR, StockDataFetcher


class PortfolioSimulationError(StockComparisonError):
    """Raised when portfolio simulation fails due to data retrieval or coverage issues."""


@dataclass(frozen=True)
class PortfolioSimulationResult:
    """Structured output of a historical hypothetical portfolio simulation."""

    symbols: Tuple[str, ...]
    allocations_pct: Dict[str, float]
    initial_investment: float
    start_date: date
    end_date: date
    trading_days: int
    portfolio_history: pd.DataFrame
    holdings_history: pd.DataFrame
    allocation_breakdown: pd.DataFrame
    final_value: float
    profit_or_loss: float
    total_return: float
    benchmark_final_value: float
    benchmark_profit_or_loss: float
    benchmark_total_return: float
    excess_return_vs_benchmark: float
    assumptions: Tuple[str, ...]
    notes: Tuple[str, ...]
    comparison_result: ComparisonResult


class PortfolioSimulator:
    """Simulate buy-and-hold historical performance of a multi-stock portfolio."""

    # Small tolerance around 100.0% to allow decimal splits like 33.33 + 33.33 + 33.34
    ALLOCATION_TOLERANCE_PCT: float = 0.01

    DOCUMENTED_ASSUMPTIONS: Tuple[str, ...] = (
        "Historical hypothetical simulation only; not a forecast or investment recommendation.",
        "Buy-and-hold strategy: initial percentage weights are invested on day 1 with no periodic rebalancing.",
        "Fractional shares are allowed (exact allocated capital / starting Close price).",
        "No transaction costs, brokerage fees, slippage, or taxes are deducted.",
        "Uses Phase 1 daily Close prices (adjusted by yfinance for splits/dividends; cash dividends are not modeled separately).",
        "Assumes all selected stocks are denominated in the same currency without FX conversion.",
        "Stocks are aligned strictly to common overlapping trading dates (inner join); missing prices are never fabricated.",
    )

    def __init__(self, comparator: Optional[StockComparator] = None) -> None:
        """Initialize the simulator, optionally injecting a custom StockComparator."""
        self.comparator = comparator or StockComparator()

    @classmethod
    def validate_allocations(cls, allocations: Dict[str, float]) -> Dict[str, float]:
        """Validate stock tickers, non-negative weights, and 100% allocation total.

        Args:
            allocations: Mapping of ``symbol -> allocation percentage`` (e.g., ``60.0``).

        Returns:
            Normalized mapping ``UPPER_SYMBOL -> weight_fraction`` (summing to ``1.0``).

        Raises:
            ValueError: If fewer than 2 distinct stocks are given, any weight is
                negative/non-numeric/non-finite, or weights do not sum to 100%.
        """
        if not isinstance(allocations, dict) or len(allocations) < 2:
            raise ValueError(
                "allocations must be a dictionary with at least two distinct stocks."
            )

        clean_pcts: Dict[str, float] = {}
        for raw_symbol, raw_pct in allocations.items():
            clean_symbol = StockDataFetcher._validate_symbol(raw_symbol)
            if clean_symbol in clean_pcts:
                raise ValueError(
                    f"Duplicate stock symbol '{clean_symbol}' in allocations."
                )

            if isinstance(raw_pct, bool) or not isinstance(raw_pct, (int, float)):
                raise ValueError(
                    f"Allocation for '{clean_symbol}' must be a numeric percentage."
                )
            pct = float(raw_pct)
            if not math.isfinite(pct):
                raise ValueError(
                    f"Allocation for '{clean_symbol}' must be a finite number."
                )
            if pct < 0.0:
                raise ValueError(
                    f"Allocation for '{clean_symbol}' cannot be negative ({pct}%)."
                )
            if pct > 100.0 + cls.ALLOCATION_TOLERANCE_PCT:
                raise ValueError(
                    f"Allocation for '{clean_symbol}' cannot exceed 100% ({pct}%)."
                )

            clean_pcts[clean_symbol] = pct

        total_pct = sum(clean_pcts.values())
        if abs(total_pct - 100.0) > cls.ALLOCATION_TOLERANCE_PCT:
            raise ValueError(
                f"Portfolio allocations must total 100% (+-{cls.ALLOCATION_TOLERANCE_PCT}%), "
                f"but currently total {total_pct:.4f}%."
            )

        # Normalize fractions by total_pct so capital adds up to exact initial_investment
        return {sym: pct / total_pct for sym, pct in clean_pcts.items()}

    @staticmethod
    def validate_initial_investment(initial_investment: float) -> float:
        """Ensure initial investment is a finite positive number."""
        if isinstance(initial_investment, bool) or not isinstance(
            initial_investment, (int, float)
        ):
            raise ValueError("initial_investment must be a positive number.")

        amount = float(initial_investment)
        if not math.isfinite(amount) or amount <= 0.0:
            raise ValueError(
                f"initial_investment must be greater than 0, got {initial_investment}."
            )
        return amount

    def simulate_symbols(
        self,
        allocations: Dict[str, float],
        initial_investment: float,
        period: Optional[Union[str, int]] = "1y",
        start_date: Optional[Union[str, date, datetime]] = None,
        end_date: Optional[Union[str, date, datetime]] = None,
        data_dir: Union[str, Path] = DEFAULT_DATA_DIR,
    ) -> PortfolioSimulationResult:
        """Fetch live Yahoo Finance data for selected stocks and run simulation."""
        normalized_weights = self.validate_allocations(allocations)
        capital = self.validate_initial_investment(initial_investment)
        symbols = list(normalized_weights.keys())

        try:
            comparison = self.comparator.compare_symbols(
                symbols=symbols,
                period=period,
                start_date=start_date,
                end_date=end_date,
                data_dir=data_dir,
            )
        except StockComparisonError as exc:
            raise PortfolioSimulationError(str(exc)) from exc

        return self._run_simulation_from_comparison(
            comparison=comparison,
            allocations_pct={
                StockDataFetcher._validate_symbol(k): float(v)
                for k, v in allocations.items()
            },
            weights=normalized_weights,
            initial_investment=capital,
        )

    def simulate_dataframes(
        self,
        allocations: Dict[str, float],
        initial_investment: float,
        stock_frames: Dict[str, pd.DataFrame],
        start_date: Optional[Union[str, date, datetime]] = None,
        end_date: Optional[Union[str, date, datetime]] = None,
    ) -> PortfolioSimulationResult:
        """Simulate a portfolio using pre-loaded or sample stock DataFrames."""
        normalized_weights = self.validate_allocations(allocations)
        capital = self.validate_initial_investment(initial_investment)

        if not isinstance(stock_frames, dict):
            raise ValueError("stock_frames must be a dictionary mapping symbol -> DataFrame.")

        # Normalize keys in stock_frames without modifying input DataFrames
        normalized_frames: Dict[str, pd.DataFrame] = {}
        for raw_sym, df in stock_frames.items():
            clean_sym = StockDataFetcher._validate_symbol(raw_sym)
            if clean_sym in normalized_frames:
                raise ValueError(
                    f"Duplicate stock symbol '{clean_sym}' in stock_frames."
                )
            normalized_frames[clean_sym] = df

        missing_symbols = [
            sym for sym in normalized_weights if sym not in normalized_frames
        ]
        if missing_symbols:
            raise PortfolioSimulationError(
                "Missing historical DataFrame for allocated stock(s): "
                + ", ".join(missing_symbols)
            )

        selected_frames = {sym: normalized_frames[sym] for sym in normalized_weights}
        comparison = self.comparator.compare_dataframes(
            selected_frames,
            start_date=start_date,
            end_date=end_date,
        )

        return self._run_simulation_from_comparison(
            comparison=comparison,
            allocations_pct={
                StockDataFetcher._validate_symbol(k): float(v)
                for k, v in allocations.items()
            },
            weights=normalized_weights,
            initial_investment=capital,
        )

    def _run_simulation_from_comparison(
        self,
        comparison: ComparisonResult,
        allocations_pct: Dict[str, float],
        weights: Dict[str, float],
        initial_investment: float,
    ) -> PortfolioSimulationResult:
        """Compute buy-and-hold portfolio and equal-weight benchmark trajectories."""
        if comparison.common_trading_days < 2:
            raise PortfolioSimulationError(
                f"Insufficient overlapping trading days ({comparison.common_trading_days}) "
                f"for {', '.join(comparison.symbols)}. At least 2 common trading days "
                "are required to simulate portfolio performance."
            )

        aligned_close = comparison.closing_prices
        normalized_perf = comparison.normalized_performance
        symbols = comparison.symbols

        # 1. Compute per-stock holding values over time:
        #    shares_i = (initial_investment * weight_i) / Close_{i, start}
        #    value_{i, t} = shares_i * Close_{i, t}
        holdings_cols: Dict[str, pd.Series] = {}
        breakdown_rows: List[Dict[str, float | str]] = []

        start_prices = aligned_close.iloc[0]
        end_prices = aligned_close.iloc[-1]

        for symbol in symbols:
            weight = weights[symbol]
            init_amount = initial_investment * weight
            start_price = float(start_prices[symbol])
            end_price = float(end_prices[symbol])
            shares = init_amount / start_price

            holding_series = shares * aligned_close[symbol]
            holdings_cols[symbol] = holding_series

        holdings_history = pd.DataFrame(holdings_cols, index=aligned_close.index)
        portfolio_value = holdings_history.sum(axis=1)

        # 2. Compute equally weighted benchmark using Phase 4 normalized performance:
        #    Each stock gets initial_investment / N, so benchmark_t = capital * mean(norm_t) / 100
        benchmark_value = (
            normalized_perf[list(symbols)].mean(axis=1) / 100.0
        ) * initial_investment

        portfolio_return_series = (portfolio_value / initial_investment) - 1.0
        benchmark_return_series = (benchmark_value / initial_investment) - 1.0
        portfolio_daily_return = portfolio_value.pct_change()

        portfolio_history = pd.DataFrame(
            {
                "Portfolio_Value": portfolio_value,
                "Benchmark_Value": benchmark_value,
                "Portfolio_Return": portfolio_return_series,
                "Benchmark_Return": benchmark_return_series,
                "Portfolio_Daily_Return": portfolio_daily_return,
            },
            index=aligned_close.index,
        )

        final_value = float(portfolio_value.iloc[-1])
        profit_or_loss = final_value - initial_investment
        total_return = (final_value / initial_investment) - 1.0

        benchmark_final_value = float(benchmark_value.iloc[-1])
        benchmark_profit_or_loss = benchmark_final_value - initial_investment
        benchmark_total_return = (benchmark_final_value / initial_investment) - 1.0
        excess_return = total_return - benchmark_total_return

        # 3. Build detailed per-stock breakdown table
        for symbol in symbols:
            weight = weights[symbol]
            init_amount = initial_investment * weight
            start_price = float(start_prices[symbol])
            end_price = float(end_prices[symbol])
            shares = init_amount / start_price
            final_holding = float(holdings_history[symbol].iloc[-1])
            stock_pnl = final_holding - init_amount
            stock_ret = (final_holding / init_amount) - 1.0 if init_amount > 0 else (
                (end_price / start_price) - 1.0
            )
            final_weight_pct = (final_holding / final_value) * 100.0

            breakdown_rows.append(
                {
                    "Symbol": symbol,
                    "Allocation_Pct": allocations_pct[symbol],
                    "Initial_Amount": init_amount,
                    "Shares_Purchased": shares,
                    "Start_Close": start_price,
                    "End_Close": end_price,
                    "Final_Value": final_holding,
                    "Stock_Profit_Loss": stock_pnl,
                    "Stock_Return_Pct": stock_ret * 100.0,
                    "Final_Weight_Pct": final_weight_pct,
                }
            )

        allocation_breakdown = pd.DataFrame(breakdown_rows)

        return PortfolioSimulationResult(
            symbols=symbols,
            allocations_pct={sym: allocations_pct[sym] for sym in symbols},
            initial_investment=initial_investment,
            start_date=comparison.common_start_date,
            end_date=comparison.common_end_date,
            trading_days=comparison.common_trading_days,
            portfolio_history=portfolio_history,
            holdings_history=holdings_history,
            allocation_breakdown=allocation_breakdown,
            final_value=final_value,
            profit_or_loss=profit_or_loss,
            total_return=total_return,
            benchmark_final_value=benchmark_final_value,
            benchmark_profit_or_loss=benchmark_profit_or_loss,
            benchmark_total_return=benchmark_total_return,
            excess_return_vs_benchmark=excess_return,
            assumptions=self.DOCUMENTED_ASSUMPTIONS,
            notes=comparison.notes,
            comparison_result=comparison,
        )
