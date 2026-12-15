# Setup & Runbook Guide

## Prerequisites
- Python 3.10+ (verified on Python 3.14.2)
- Node.js 20+ and npm (verified on Node v24.15.0)
- PostgreSQL 15+ or Docker Compose (verified on PostgreSQL 17.12)

## Option A: One-Click Cloud Deployment on Render (`render.yaml`)
1. Push your repository to GitHub (already includes [`render.yaml`](../render.yaml) and multi-stage [`Dockerfile`](../Dockerfile)).
2. In the Render Dashboard, choose **New + → Blueprint**, select `harshitatanvie/delivery-time-prediction`, and click **Apply**.
3. Render automatically provisions a free PostgreSQL database (`delivery-prediction-db`), builds the React + FastAPI Docker image (generating splits + training `best_model.joblib` at build time), auto-seeds initial dashboard rows on startup, and exposes both the React UI (`/`) and Swagger API (`/docs`) on one HTTPS URL.

## Option B: One-Command Docker Compose (Backend + PostgreSQL)
```bash
cp .env.example .env
docker compose up --build -d
docker compose exec backend python data/generate_data.py
docker compose exec backend python backend/ml/train.py
docker compose exec backend python scripts/init_db.py
```

## Option B: Local Runbook (Fresh Clone)
1. **Configure environment**:
   ```bash
   cp .env.example .env
   python -m pip install -r requirements.txt
   ```
2. **Generate 500k history + splits & train ML models**:
   ```bash
   python data/generate_data.py
   python backend/ml/train.py
   ```
3. **Initialize PostgreSQL & run 500k `EXPLAIN ANALYZE` benchmarks**:
   ```bash
   python scripts/init_db.py
   python database/benchmark_indexes.py
   ```
4. **Run automated tests**:
   ```bash
   python -m pytest -v
   ```
5. **Start Backend & React Dashboard**:
   ```bash
   python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
   cd frontend && npm install && npm run dev
   ```
   Or on Windows run `.\scripts\run_local.ps1`.
