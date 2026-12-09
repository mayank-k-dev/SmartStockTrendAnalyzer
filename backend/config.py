"""Configuration settings for the Smart Stock Trend Analyzer FastAPI backend."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = PROJECT_ROOT / "data" / "stock_data"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "smart_stock_analyzer.db"

# Supported preset stocks (metadata only — prices are never fabricated)
PRESET_STOCKS: Tuple[Dict[str, str], ...] = (
    {
        "symbol": "RELIANCE.NS",
        "name": "Reliance Industries Limited",
        "exchange": "NSE",
        "sector": "Energy & Conglomerates",
        "currency": "INR",
    },
    {
        "symbol": "TCS.NS",
        "name": "Tata Consultancy Services Limited",
        "exchange": "NSE",
        "sector": "Information Technology",
        "currency": "INR",
    },
    {
        "symbol": "INFY.NS",
        "name": "Infosys Limited",
        "exchange": "NSE",
        "sector": "Information Technology",
        "currency": "INR",
    },
    {
        "symbol": "HDFCBANK.NS",
        "name": "HDFC Bank Limited",
        "exchange": "NSE",
        "sector": "Banking & Financial Services",
        "currency": "INR",
    },
    {
        "symbol": "AAPL",
        "name": "Apple Inc.",
        "exchange": "NASDAQ",
        "sector": "Consumer Technology",
        "currency": "USD",
    },
)


def _parse_cors_origins() -> List[str]:
    """Read allowed CORS origins from BACKEND_CORS_ORIGINS env var or use safe defaults."""
    raw = os.getenv("BACKEND_CORS_ORIGINS", "")
    if raw.strip():
        return [origin.strip() for origin in raw.split(",") if origin.strip()]
    return [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ]


def _parse_db_path() -> Path:
    """Resolve persistent SQLite database path from BACKEND_DB_PATH or default."""
    raw = os.getenv("BACKEND_DB_PATH", "").strip()
    return Path(raw) if raw else DEFAULT_DB_PATH


def _parse_data_dir() -> Path:
    """Resolve local CSV directory from BACKEND_DATA_DIR or default."""
    raw = os.getenv("BACKEND_DATA_DIR", "").strip()
    return Path(raw) if raw else DEFAULT_DATA_DIR


@dataclass(frozen=True)
class BackendSettings:
    """Immutable backend configuration."""

    app_name: str = "Smart Stock Trend Analyzer API"
    app_version: str = "2.0.0"
    api_prefix: str = "/api"
    cors_origins: List[str] = field(default_factory=_parse_cors_origins)
    data_dir: Path = field(default_factory=_parse_data_dir)
    db_path: Path = field(default_factory=_parse_db_path)
    max_csv_upload_bytes: int = 5 * 1024 * 1024  # 5 MB CSV safety cap


settings = BackendSettings()
