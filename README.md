# AI-Based Food Delivery Time Prediction System (Track B)

> **Live Deployed URL (Render)**: _Add your Render URL here after Blueprint deploy (e.g., `https://delivery-time-prediction.onrender.com`)_

An end-to-end, production-structured classical Machine Learning application that predicts food delivery duration in minutes using **Scikit-learn**, **FastAPI**, **PostgreSQL 17**, and **React + Tailwind CSS + Recharts**.

> **Synthetic Data Disclosure**: All 500,000 history orders and 5,000 festival-shift orders are synthetically generated (`data/generate_data.py`, `seed=42`). See [DATA.md](DATA.md). Do not claim real-world operational accuracy from synthetic metrics.

## Approach & Key Results

### 1. Machine Learning Results (Sealed Test `n = 9,000` & Festival Shift `n = 5,000`)
Models are trained on `42,000` rows, tuned strictly on `9,000` validation rows, and evaluated once on the sealed `9,000`-row test set (`predictions.csv`):

| Model | Val MAE (min) | Sealed Test MAE (min) | Sealed Test RMSE | Sealed Test R² |
|---|---:|---:|---:|---:|
| Naive Baseline (Median) | 12.2635 | 12.4865 | 16.9366 | -0.0411 |
| Linear Regression | 3.0845 | 3.1301 | 4.4979 | 0.9266 |
| Random Forest Regressor | 2.5656 | 2.6658 | 3.7833 | 0.9480 |
| **Gradient Boosting Regressor** | **2.0869** | **2.1366** | **2.8812** | **0.9699** |

- **82.9% MAE improvement** over the Naive Baseline (`12.49 → 2.14 min`).
- **Festival-Season Shift (`test_festival_shift.csv`)**: MAE increases to **`3.9156 min`** (`+1.78 min`, mean bias `-3.04 min`) due to elevated kitchen backlog and unmodeled festival handoff friction.

### 2. Data Layer Rationale & Query Plan Evidence (505,000 Rows)
- **Why PostgreSQL + wide `deliveries` table**: Relational ACID storage with `CHECK` constraints fits analytical SQL window features (`database/sql_features.sql` using `ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING` and `1 hour` `RANGE` windows) and high-throughput chronological feeds without multi-table joins.
- **Measured `EXPLAIN (ANALYZE, BUFFERS)` Speedups (505,000 rows)**:
  - Latest 50 deliveries (`idx_deliveries_order_time`): `162.867 ms → 0.037 ms` (**4,401.81x**)
  - Zone timeline (`city_zone = 'Downtown'`): `152.975 ms → 0.056 ms` (**2,731.70x**)
  - Rider 20-order history (`idx_deliveries_courier_time`): `160.185 ms → 0.039 ms` (**4,107.31x**)
  - High/Severe traffic partial index (`idx_deliveries_high_traffic_partial`): `148.234 ms → 0.031 ms` (**4,781.74x**)
  - Monthly Range Partition Pruning (`deliveries_p_2026_07_festival`): `3.939 ms` (7 unrelated partitions pruned)

## Quick Start (Fresh Clone)
- **Cloud Deploy (Render Free Tier)**: Click **New + → Blueprint** in Render and connect this repository — [`render.yaml`](render.yaml) + [`Dockerfile`](Dockerfile) automatically deploy PostgreSQL, FastAPI, ML training, and the React dashboard on a single URL.
```bash
cp .env.example .env
python -m pip install -r requirements.txt
python data/generate_data.py
python backend/ml/train.py
python scripts/init_db.py
python database/benchmark_indexes.py
python -m pytest -v
```
Start API & UI (`.\scripts\run_local.ps1` on Windows, or `docker compose up --build` for backend + PostgreSQL):
```bash
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
cd frontend && npm install && npm run dev
```

## Known Limitations
- Synthetic dataset (`seed=42`) does not reflect real courier GPS traces.
- Windows Application Control on the local build machine blocked unsigned `xgboost.dll` (`XGBRegressor` gracefully skipped) and native `.node` Rollup binaries (frontend uses `@rollup/wasm-node`).
- Festival-season surge shifts cause `-3.04 min` under-prediction without festival-specific recalibration.

## Documentation & Submissions
- [DATA.md](DATA.md) — Dataset source, fields, chronological seal, and gaps
- [AI_USAGE.md](AI_USAGE.md) — AI tools used and 3 concrete mistakes caught & fixed
- [predictions.csv](predictions.csv) — Sealed test set predictions (`9,000` orders)
- [Operations Recommendations](docs/OPERATIONS_RECOMMENDATIONS.md)
- [Model Evaluation & Error Analysis](docs/MODEL_EVALUATION.md)
- [Database Optimization & Query Plans](docs/DATABASE_OPTIMIZATION.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Setup Guide](docs/SETUP_GUIDE.md)

## Team Contributions
| Member (GitHub) | Ownership & Modules Built |
|---|---|
| `harshitatanvie` | Data generator (`data/generate_data.py`), ML pipeline (`backend/ml/`), PostgreSQL schema & 505k `EXPLAIN ANALYZE` benchmarks (`database/`), FastAPI backend (`backend/app/`), React dashboard (`frontend/`), Docker/Render CI & docs |
| `<teammate-2-github>` | _Fill in teammate's commits/ownership (e.g., feature engineering review, error analysis, test expansion)_ |
| `<teammate-3-github>` | _Fill in teammate's commits/ownership (e.g., SQL window queries, frontend charts, docs verification)_ |
