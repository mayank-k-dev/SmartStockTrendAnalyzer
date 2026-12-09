# Smart Stock Trend Analyzer

**An Explainable Stock Market Analytics and Portfolio Simulation System**
🚀 **Live Demo:** https://smart-stock-trend-analyzer.streamlit.app/

> **Educational Disclaimer:** This application is built strictly for educational and historical data analysis purposes. It does **not** provide financial or investment advice, does **not** connect to real trading or brokerage systems, and does **not** use machine learning or claim to predict future stock prices.

---

## Implemented Features (Phases 1–7)

1. **Historical Stock Data Fetching (`src/stock_data_fetcher.py`)**
   - Fetches daily (`1d`) OHLCV market data from Yahoo Finance via `yfinance`.
   - Supports dynamic `1y`, `5y`, `10y`, and `20y` lookback periods (calculated dynamically from the current date) as well as custom `YYYY-MM-DD` start/end dates.
   - Detects the actual date range returned by Yahoo Finance and provides overwrite-protected local CSV caching in `data/stock_data/`.
2. **Data Preprocessing, Core Analytics & Explainable Trend Classification (`src/data_preprocessor.py`, `src/stock_analytics.py`, `src/trend_classifier.py`)**
   - Validates OHLCV columns, sorts dates ascending, removes duplicate dates and incomplete rows without fabricating missing prices or volumes, and enforces numeric types.
   - Calculates daily percentage returns, cumulative return, `SMA_20`, `SMA_50`, 20-day rolling volatility (`ddof=1` sample std dev of daily returns), and annualized volatility (`sqrt(252)`).
   - Classifies trends transparently as `Uptrend`, `Downtrend`, `Sideways`, or `Insufficient Data` using a documented `±1.0%` SMA-20 vs SMA-50 rule:
     - **Uptrend**: `Close > SMA_20` and `(SMA_20 - SMA_50) / SMA_50 >= +1.0%`
     - **Downtrend**: `Close < SMA_20` and `(SMA_20 - SMA_50) / SMA_50 <= -1.0%`
     - **Sideways**: `|(SMA_20 - SMA_50) / SMA_50| < 1.0%` or mixed price/SMA signals
     - **Insufficient Data**: fewer than 50 valid trading days
3. **Matplotlib Visualizations (`src/visualizer.py`)**
   - Generates closing-price, moving-average, daily-return, rolling-volatility, optional trading-volume, multi-stock normalized comparison, and portfolio-value charts using object-oriented `Figure` objects.
4. **Multi-Stock Comparison (`src/stock_comparator.py`)**
   - Aligns 2 or more stocks strictly over their common overlapping trading dates (`inner join`) without fabricating missing prices.
   - Normalizes closing prices to **Base = 100** at the common start date and summarizes total return, average daily return, volatility, and trend classification.
5. **Hypothetical Historical Portfolio Simulator (`src/portfolio_simulator.py`)**
   - Validates non-negative allocations summing to `100%` (`±0.01%` tolerance) and positive starting capital.
   - Models a fixed initial buy-and-hold allocation with fractional shares and compares against an equally weighted benchmark of the same stocks.
6. **SQLite Storage, CSV Export & Report Generation (`src/storage.py`, `src/report_generator.py`)**
   - Persists `stock_prices`, `analysis_results`, `comparison_results`, and `portfolio_simulations` in SQLite (`data/smart_stock_analyzer.db` by default) using parameterized SQL queries and explicit duplicate handling (`skip`, `replace`, or `error`).
   - Exports datasets and tables to CSV and generates Markdown (`.md`) or plain-text (`.txt`) reports.
7. **Streamlit Web Interface (`app.py`, `src/ui_service.py`)**
   - Organizes all features into 4 tabs: **Single Stock Analysis**, **Stock Comparison**, **Portfolio Simulator**, and **Saved Data and Reports**, supporting Live Yahoo Finance, Saved CSV files, SQLite storage, and Deterministic Sample Data.

---
## System Architecture

The following diagram illustrates the complete workflow of the Smart Stock Trend Analyzer, from historical stock data acquisition to analytics, visualization, portfolio simulation, and report generation.

```mermaid
flowchart TD
    A([User]) --> B[Streamlit Application]

    B --> C{Data Source}

    C --> D[Yahoo Finance]
    C --> E[Saved CSV Files]
    C --> F[SQLite Database]
    C --> G[Sample Data]

    D --> H[Stock Data Fetcher]
    E --> I[Data Preprocessor]
    F --> I
    G --> I
    H --> I

    I --> J[Stock Analytics]

    J --> K[Returns and Cumulative Returns]
    J --> L[SMA 20 and SMA 50]
    J --> M[Rolling Volatility]

    K --> N[Trend Classifier]
    L --> N
    M --> N

    N --> O[Stock Visualization]

    O --> P[Stock Comparison]
    O --> Q[Portfolio Simulator]
    O --> R[Analytics Dashboard]

    P --> S[(SQLite Storage)]
    Q --> S
    R --> S

    S --> T[Report Generation]
    T --> U[CSV Export]
    T --> V[TXT and Markdown Reports]
```
## Project Structure

```text
SmartStockTrendAnalyzer/
├── app.py                          # Streamlit web app entrypoint (plus CLI fallback)
├── cli.py                          # Standalone Phases 1-6 CLI demo entrypoint
├── requirements.txt                # Python dependencies
├── README.md                       # Project documentation
├── .gitignore                      # Ignores .venv, cache files, and *.db files
├── src/
│   ├── __init__.py                 # Package exports
│   ├── stock_data_fetcher.py       # Phase 1: Yahoo Finance retrieval & CSV caching
│   ├── data_preprocessor.py        # Phase 2: Data cleaning & validation
│   ├── stock_analytics.py          # Phase 2: Returns, SMA-20/50, & rolling volatility
│   ├── trend_classifier.py         # Phase 2: Explainable rule-based trend classifier
│   ├── visualizer.py               # Phases 3-5: Reusable Matplotlib charts
│   ├── stock_comparator.py         # Phase 4: Base-100 multi-stock comparison
│   ├── portfolio_simulator.py      # Phase 5: Hypothetical buy-and-hold simulator
│   ├── storage.py                  # Phase 6: SQLite persistence & CSV export
│   ├── report_generator.py         # Phase 6: Markdown & plain-text reports
│   └── ui_service.py               # Phase 7: Reusable Streamlit service helpers
├── data/
│   └── stock_data/                 # Saved historical CSV datasets (e.g., RELIANCE_NS_10y.csv)
└── tests/
    ├── test_data_fetcher.py        # Phase 1 tests
    ├── test_data_preprocessor.py   # Phase 2 preprocessing tests
    ├── test_stock_analytics.py     # Phase 2 analytics & trend tests
    ├── test_visualizer.py          # Phase 3 chart tests
    ├── test_stock_comparator.py    # Phase 4 comparison tests
    ├── test_portfolio_simulator.py # Phase 5 portfolio simulation tests
    ├── test_storage.py             # Phase 6 SQLite & CSV export tests
    ├── test_report_generator.py    # Phase 6 report tests
    └── test_streamlit_ui.py        # Phase 7 UI service & Streamlit AppTest tests
```

---

## Prerequisites & Environment Setup

- **Python**: 3.10 or newer (verified on Python `3.12.10` on Windows).
- **Internet access**: Required only for live Yahoo Finance downloads; Saved CSV, SQLite, and Deterministic Sample modes run completely offline.

1. Create and activate a virtual environment (Windows PowerShell):

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

---

## Launching the Application

### Live Demo

Access the deployed application here:

[Smart Stock Trend Analyzer](https://smart-stock-trend-analyzer.streamlit.app/)

### 1. Streamlit Web UI (Recommended)

```powershell
.\.venv\Scripts\streamlit.exe run app.py
```
*(Or with `.venv` activated: `streamlit run app.py`)*

### 2. Command-Line Demos (CLI)

All Phases 1–6 CLI workflows remain available via `cli.py` (or `python app.py <flags>`):

- Interactive CLI menu:
  ```powershell
  .\.venv\Scripts\python.exe cli.py
  ```
- Single-stock saved CSV analysis & save to SQLite + Markdown report:
  ```powershell
  .\.venv\Scripts\python.exe cli.py --csv data\stock_data\RELIANCE_NS_10y.csv --save-db --report out\reliance_report.md
  ```
- Offline deterministic sample comparison & portfolio simulation:
  ```powershell
  .\.venv\Scripts\python.exe cli.py --compare RELIANCE.NS TCS.NS --sample
  .\.venv\Scripts\python.exe cli.py --portfolio RELIANCE.NS TCS.NS --allocations 60 40 --investment 100000 --sample
  ```
- Retrieve stored data from SQLite offline & export CSV:
  ```powershell
  .\.venv\Scripts\python.exe cli.py --from-db RELIANCE.NS --export-csv out\reliance_db.csv
  .\.venv\Scripts\python.exe cli.py --list-db
  ```

---

## Running Automated Tests

Run the full offline test suite (all Phases 1–7, no live internet required):

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## Data Sources, Limitations & Portfolio Assumptions

- **Data Sources**:
  - **Live Yahoo Finance**: Historical daily (`1d`) adjusted prices fetched via `yfinance`; requires internet access and valid Yahoo Finance tickers (e.g., `RELIANCE.NS`, `TCS.NS`, `INFY.NS`).
  - **Saved CSV / SQLite**: Offline local datasets stored under `data/stock_data/` and `data/smart_stock_analyzer.db`.
  - **Deterministic Sample Data**: Built-in synthetic datasets clearly labeled as sample data for offline demonstrations and testing.
- **Limitations**:
  - Short histories (`< 20` or `< 50` trading days) leave `SMA_20`, `SMA_50`, rolling volatility, or trend classification marked as `Unavailable` / `Insufficient Data`.
  - Multi-stock comparison and portfolio simulation use common overlapping trading dates (`inner join`); stocks with zero overlapping dates cannot be aligned.
  - Reports are generated in Markdown (`.md`) or plain text (`.txt`).
- **Hypothetical Portfolio Simulation Assumptions**:
  - Strictly historical buy-and-hold simulation (no periodic rebalancing, no real trading, no future-price forecasting).
  - Fractional shares are allowed (`initial_amount / start_close`) with zero uninvested cash remainder.
  - Brokerage fees, taxes, slippage, and currency FX conversions are not modeled.
  - Uses Yahoo Finance `Close` prices (`auto_adjust=True`); separate cash dividend payouts are not modeled.
