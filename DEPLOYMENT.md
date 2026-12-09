# Deployment Guide — Smart Stock Trend Analyzer 2.0

This guide describes how to prepare and deploy **Smart Stock Trend Analyzer 2.0** (Next.js frontend + FastAPI Python backend) safely while preserving persistent SQLite data and the original Streamlit fallback.

---

## 1. Hosting Architecture Overview

| Layer | Technology | Recommended Host | Persistence Notes |
| :--- | :--- | :--- | :--- |
| **Frontend (`frontend/`)** | Next.js 16 (App Router), React 19, TypeScript | **Vercel** | Stateless edge/CDN static + SSR rendering |
| **Backend (`backend/` + `src/`)** | Python 3.12, FastAPI, Uvicorn, yfinance, pandas | **Render**, **Railway**, or **Fly.io** | Needs persistent mounted disk for SQLite + sufficient memory for `pandas`/`yfinance` |
| **Database (`stock_prices`, etc.)** | SQLite (`StockStorage`) | **Mounted Persistent Volume** (or managed PostgreSQL if scaling >1 replica) | **Do NOT store SQLite on an ephemeral container filesystem** |
| **Fallback UI (`app.py`)** | Streamlit | Streamlit Community Cloud / Local `.venv` | Independent single-process Python app |

---

## 2. Important: SQLite Persistence on Cloud Hosts

Most PaaS providers (including Render free/standard dynos, Railway containers without volumes, and serverless platforms like Vercel Functions) use **ephemeral filesystems** that wipe local files on every deployment, restart, or sleep cycle.

- **If deploying as a single FastAPI worker**:
  1. Attach a **Persistent Disk / Volume** (e.g. mounted at `/var/data`).
  2. Set `BACKEND_DB_PATH=/var/data/smart_stock_analyzer.db` in the backend service's environment variables.
  3. Run Uvicorn with a single worker (`--workers 1`) so SQLite write locks remain serialized cleanly within one process.
- **If scaling horizontally across multiple backend replicas**:
  - Replace SQLite in `src/storage.py` with a managed PostgreSQL database (`psycopg`/`SQLAlchemy`), because local SQLite files cannot be shared reliably across independent container instances.

---

## 3. Backend Deployment (FastAPI + Python Engine)

Because `backend/` imports the core modules directly from `src/`, **set the build/runtime root to the repository root (`SmartStockTrendAnalyzer/`)**, NOT `backend/` in isolation.

1. **Install dependencies**:
   ```bash
   pip install -r backend/requirements.txt
   ```
2. **Required Environment Variables**:
   - `BACKEND_CORS_ORIGINS`: Comma-separated exact HTTPS origins of your deployed Vercel frontend (no trailing slash), e.g.:
     ```env
     BACKEND_CORS_ORIGINS=https://smart-stock-trend-analyzer.vercel.app
     ```
   - `BACKEND_DB_PATH`: Path inside your mounted persistent disk:
     ```env
     BACKEND_DB_PATH=/var/data/smart_stock_analyzer.db
     ```
   - Optional `BACKEND_DATA_DIR`: Override path for preloaded sample CSV files (defaults to `./data/stock_data`).
3. **Production Start Command**:
   ```bash
   uvicorn backend.main:app --host 0.0.0.0 --port $PORT --workers 1
   ```
4. **Health Check Endpoint**:
   - Configure your host health check to `GET /api/health` (expects HTTP `200` and `"status": "ok"`).

---

## 4. Frontend Deployment (Vercel Next.js)

1. Connect the GitHub repository in Vercel and set **Root Directory** to `frontend`.
2. Verify build settings (auto-detected by Vercel):
   - **Install Command**: `npm install`
   - **Build Command**: `npm run build`
   - **Output Directory**: `.next`
3. Set Vercel **Environment Variables**:
   - `NEXT_PUBLIC_API_URL`: Public HTTPS URL of your deployed FastAPI backend (no trailing slash), e.g.:
     ```env
     NEXT_PUBLIC_API_URL=https://your-fastapi-backend.onrender.com
     ```
4. After Vercel deploys and assigns a domain, confirm that exact origin matches `BACKEND_CORS_ORIGINS` on the FastAPI host so CSV downloads (`Content-Disposition`), uploads, and REST requests succeed without CORS errors.

---

## 5. Pre-Deployment Verification Checklist

Run locally before deploying or pushing:

1. **Python & FastAPI tests**:
   ```powershell
   .\.venv\Scripts\python.exe -m unittest discover -s tests -v
   ```
2. **Frontend static, unit, & production build checks**:
   ```powershell
   cd frontend
   npx tsc --noEmit
   npm run lint
   npm test
   npm run build
   ```
3. **Streamlit fallback verification**:
   ```powershell
   .\.venv\Scripts\streamlit.exe run app.py
   ```
