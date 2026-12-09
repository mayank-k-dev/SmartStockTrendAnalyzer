# Smart Stock Trend Analyzer

**An Explainable Stock Market Analytics and Portfolio Simulation System**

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
├── backend/                        # 2.0 Stage 1 & Stage 7: FastAPI REST backend wrapping src/
│   ├── .env.example                # Backend production environment template
│   ├── main.py                     # FastAPI app, domain error handlers & CORS configuration
│   ├── config.py                   # Backend settings, CORS, DB & data dir overrides
│   ├── schemas.py                  # Pydantic request/response models
│   ├── requirements.txt            # Backend dependencies
│   ├── routers/
│   │   ├── health.py               # GET /api/health
│   │   ├── stocks.py               # GET /api/stocks
│   │   ├── analysis.py             # POST /api/analysis
│   │   ├── comparison.py           # POST /api/comparison
│   │   ├── portfolio.py            # POST /api/portfolio
│   │   ├── storage.py              # /api/storage/* (SQLite save/load/export)
│   │   ├── csv_routes.py           # /api/csv/* (upload preview/analyze & CSV export)
│   │   └── reports.py              # /api/reports/* (Markdown & plain-text reports)
│   └── services/
│       ├── engine.py               # Bridge to Phase 1-6 Python analytics modules
│       └── workflows.py            # Shared workflow helpers for storage, CSV & reports
├── frontend/                       # 2.0 Stages 1-8: Next.js + TS + Tailwind + GSAP/Framer/Three.js + Charts
│   ├── .env.example                # Frontend environment variable template
│   ├── app/
│   │   ├── layout.tsx              # Root layout & Reduced Motion provider
│   │   ├── page.tsx                # Cinematic landing page (Hero + 5 storytelling sections + CTA)
│   │   ├── globals.css             # Tailwind CSS & metallic obsidian/gold design system
│   │   └── dashboard/page.tsx      # Complete 7-section interactive Financial Dashboard
│   ├── components/
│   │   ├── charts/                 # TradingView Lightweight Charts components
│   │   └── dashboard/              # Overview, Single Stock, Comparison, Portfolio, Saved Data, Reports, Settings
│   ├── sections/                   # Cinematic landing sections
│   ├── animations/                 # GSAP ScrollTrigger & Framer Motion variants
│   ├── hooks/                      # useReducedMotionPref, useScrollState, useBackendHealth
│   ├── lib/                        # api.ts, formatters.ts & navigation.ts
│   ├── types/                      # Shared dashboard TypeScript interfaces
│   ├── tests/                      # Frontend unit & API client tests (node --test)
│   └── styles/                     # tokens.css design tokens
├── data/
│   └── stock_data/                 # Saved historical CSV datasets (e.g., RELIANCE_NS_10y.csv)
├── DEPLOYMENT.md                   # Production deployment guide (Vercel + Persistent SQLite FastAPI)
└── tests/
    ├── test_data_fetcher.py        # Phase 1 tests
    ├── test_data_preprocessor.py   # Phase 2 preprocessing tests
    ├── test_stock_analytics.py     # Phase 2 analytics & trend tests
    ├── test_visualizer.py          # Phase 3 chart tests
    ├── test_stock_comparator.py    # Phase 4 comparison tests
    ├── test_portfolio_simulator.py # Phase 5 portfolio simulation tests
    ├── test_storage.py             # Phase 6 SQLite & CSV export tests
    ├── test_report_generator.py    # Phase 6 report tests
    ├── test_streamlit_ui.py        # Phase 7 UI service & Streamlit AppTest tests
    ├── test_backend_api.py         # 2.0 Stage 1 FastAPI endpoint & CORS tests
    └── test_backend_workflows.py   # 2.0 Stages 4-7 full-stack workflow endpoint tests
```

---

## Smart Stock Trend Analyzer 2.0 Architecture (Stages 1–8)

In addition to the complete Phases 1–7 Streamlit and CLI application, version 2.0 provides a full decoupled financial analytics platform:
- **Backend (`backend/`)**: Python FastAPI (`fastapi`, `uvicorn`, `pydantic`, `python-multipart`) exposing existing `src/` modules over REST (`/api/health`, `/api/stocks`, `/api/analysis`, `/api/comparison`, `/api/portfolio`, `/api/storage/*`, `/api/csv/*`, `/api/reports/*`) with configurable CORS (`BACKEND_CORS_ORIGINS`) and persistent SQLite path (`BACKEND_DB_PATH`). Zero calculations are duplicated outside `src/`.
- **Frontend (`frontend/`)**: Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4, GSAP + ScrollTrigger (scroll storytelling & parallax), Framer Motion (UI transitions & responsive drawer), Three.js (lightweight WebGL hero backdrop with fallback), Lucide icons, and lazy-loaded TradingView `lightweight-charts` across 7 interactive dashboard sections: **Overview**, **Stock Analysis**, **Stock Comparison**, **Portfolio Simulator**, **Saved Data & CSV Upload**, **Reports**, and **Settings**.

### 2.0 Setup & Running Both Servers

1. **Backend installation** (inside existing `.venv`):
   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   ```

2. **Frontend installation**:
   ```powershell
   cd frontend
   npm install
   ```

3. **Environment configuration**:
   - Copy `frontend\.env.example` to `frontend\.env.local`:
     ```env
     NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
     ```
   - Optional backend environment variables (see `backend\.env.example`):
     `BACKEND_CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000`
     `BACKEND_DB_PATH=./data/smart_stock_analyzer.db`

4. **Start both servers** (in two separate terminals from project root):
   - **Terminal 1 — FastAPI Backend**:
     ```powershell
     .\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000
     ```
   - **Terminal 2 — Next.js Frontend**:
     ```powershell
     cd frontend
     npm run dev
     ```
   - Open `http://localhost:3000` for the cinematic landing page and `http://localhost:3000/dashboard` for the interactive 7-tab financial analytics dashboard.

5. **Deployment Preparation**:
   - See [DEPLOYMENT.md](DEPLOYMENT.md) for Vercel (Next.js) + FastAPI persistent-volume hosting setup, CORS configuration, and SQLite persistence guidelines.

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

Run all Python tests (Phases 1–7 + FastAPI Backend 2.0 tests, offline):

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Run frontend static checks, unit tests, & production build:

```powershell
cd frontend
npx tsc --noEmit
npm run lint
npm test
npm run build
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
