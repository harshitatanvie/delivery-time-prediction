# AI-Based Delivery Time Prediction System (Track B)

A production-structured, end-to-end classical Machine Learning application that estimates order delivery duration in minutes using **Scikit-learn**, **FastAPI**, **PostgreSQL**, and **React + Tailwind CSS + Recharts**.

> **Synthetic Data Notice**: Because this competition track requires self-prepared data, all 25,000 delivery records are synthetically generated (`data/generate_data.py`, `seed=42`). Reported metrics reflect synthetic evaluation and do not claim real-world delivery accuracy.

## Highlights
- **Zero-Leakage ML Pipeline**: Strict chronological 70/15/15 split (`train`: 17,500, `val`: 3,750, `test`: 3,750), pre-dispatch-only engineered features, and `ColumnTransformer` imputation/encoding fit exclusively on `train`.
- **Best Model**: **Gradient Boosting Regressor** selected by lowest validation MAE (`2.0761 min`), achieving **`2.1213 min` MAE**, **`2.7824 min` RMSE**, and **`0.9602` R²** on the held-out test set.
- **PostgreSQL 17 Optimization**: Relational schema (`deliveries`, `predictions`, `model_versions`) with B-tree indexes verified via real `EXPLAIN (ANALYZE, BUFFERS)` benchmarks (**6.83x – 364.75x speedups**).
- **Modern React Dashboard**: Overview KPIs, interactive live predictor with demo presets, Recharts analytics (model comparison, actual vs predicted, duration histogram, traffic impact), and searchable/filterable prediction history.
- **Automated Testing**: 15 passing Pytest tests covering dataset reproducibility, preprocessing, ML inference, database operations, and FastAPI validation/endpoints.

## Quick Start
1. **Generate dataset & train models**:
   ```bash
   python data/generate_data.py
   python backend/ml/train.py
   ```
2. **Initialize PostgreSQL & run index benchmarks**:
   ```bash
   python scripts/init_db.py
   python database/benchmark_indexes.py
   ```
3. **Run FastAPI & React Dashboard**:
   ```bash
   python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
   cd frontend && npm install && npm run dev
   ```
4. **Run tests**:
   ```bash
   python -m pytest -v
   ```

## Documentation
- [Project Overview](docs/PROJECT_OVERVIEW.md)
- [Dataset Description](docs/DATASET_DESCRIPTION.md)
- [Model Evaluation](docs/MODEL_EVALUATION.md)
- [Database Optimization](docs/DATABASE_OPTIMIZATION.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Setup Guide](docs/SETUP_GUIDE.md)
- [Architecture](docs/ARCHITECTURE.md)
