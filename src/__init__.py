"""Source package for Smart Stock Trend Analyzer (Phases 1-6)."""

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
    EmptyStockDataError,
    NetworkFetchError,
    StockDataFetcher,
    StockDataFetcherError,
)
from src.storage import (
    DuplicateRecordError,
    RecordNotFoundError,
    StockStorage,
    StorageError,
)
from src.trend_classifier import TrendClassification, TrendClassifier
from src.visualizer import StockVisualizer

__all__ = [
    "StockDataFetcher",
    "StockDataFetcherError",
    "EmptyStockDataError",
    "NetworkFetchError",
    "StockDataPreprocessor",
    "StockAnalytics",
    "TrendClassifier",
    "TrendClassification",
    "StockVisualizer",
    "StockComparator",
    "ComparisonResult",
    "StockComparisonError",
    "PortfolioSimulator",
    "PortfolioSimulationResult",
    "PortfolioSimulationError",
    "StockStorage",
    "StorageError",
    "DuplicateRecordError",
    "RecordNotFoundError",
    "ReportGenerator",
    "ReportGenerationError",
]
