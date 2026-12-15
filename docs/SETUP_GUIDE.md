# Setup Guide

## Prerequisites
- Python 3.11+ (verified on Python 3.14.2)
- Node.js 20+ and npm (verified on Node v24.15.0)
- PostgreSQL 15+ (verified on PostgreSQL 17.12)

## 1. Configure Environment
Copy `.env.example` to `.env` and set your PostgreSQL connection string:
```bash
cp .env.example .env
```
Default local connection string:
```env
DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/delivery_prediction
```

## 2. Install Python Dependencies
```bash
python -m pip install -r requirements.txt
```

## 3. Generate Reproducible Synthetic Dataset
```bash
python data/generate_data.py
```
Outputs `data/raw/deliveries_synthetic.csv` and chronological splits in `data/processed/{train,val,test}.csv`.

## 4. Train & Evaluate ML Models
```bash
python backend/ml/train.py
```
Trains Linear Regression, Random Forest, Gradient Boosting (and XGBoost if available), selects the lowest validation MAE model, evaluates on the held-out test set, and writes `models/best_model.joblib` and `models/model_metadata.json`.

## 5. Initialize PostgreSQL & Run EXPLAIN ANALYZE Benchmarks
Ensure PostgreSQL is running and database `delivery_prediction` exists, then run:
```bash
python scripts/init_db.py
python database/benchmark_indexes.py
```

## 6. Start Backend API
```bash
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

## 7. Install & Run React Dashboard
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.
*(Note: `frontend/package.json` includes an `overrides` entry mapping `rollup` to `@rollup/wasm-node` so Vite builds cleanly even on Windows hosts with Application Control policies blocking unsigned `.node` native addons.)*

## 8. Run Automated Tests
```bash
python -m pytest -v
```
