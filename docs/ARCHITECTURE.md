# System Architecture

## End-to-End Flow

```mermaid
flowchart LR
    DG["data/generate_data.py<br/>(Seed=42, 25k rows)"] -->|"train / val / test CSVs"| ML["backend/ml/train.py<br/>(Linear, RF, GBR, XGB)"]
    ML -->|"best_model.joblib + metadata"| API["FastAPI Backend<br/>(uvicorn :8000)"]
    DG -->|"scripts/init_db.py"| PG[("PostgreSQL 17<br/>deliveries, predictions, model_versions")]
    API <-->|"SQLAlchemy + Indexed SQL"| PG
    UI["React + Vite + Tailwind<br/>Recharts Dashboard (:5173)"] <-->|"Axios REST JSON"| API
```

## Prediction Request Sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as React Dashboard
    participant API as FastAPI (/predict)
    participant ML as DeliveryPredictor (Joblib)
    participant DB as PostgreSQL

    User->>UI: Enter order features & click Predict
    UI->>API: POST /predict (JSON payload)
    API->>API: Validate via Pydantic PredictionRequest
    API->>ML: predict_one(features)
    ML->>ML: DeliveryFeatureEngineer + ColumnTransformer + GBR
    ML-->>API: predicted_duration (minutes)
    API->>DB: INSERT INTO predictions (...)
    DB-->>API: Saved row ID & timestamp
    API-->>UI: 201 Created (predicted_duration, model_version)
    UI-->>User: Display ETA card & refresh history
```

## Module Layout
- **`data/`**: Reproducible synthetic data generator (`generate_data.py`) and dataset disclosure (`README.md`).
- **`backend/ml/`**: Leakage-free feature engineering (`features.py`), training & comparison (`train.py`), metrics (`evaluate.py`), and inference (`predict.py`).
- **`backend/app/`**: FastAPI configuration (`config.py`), SQLAlchemy session/ORM (`database/`, `models/`), Pydantic schemas (`schemas/`), business logic (`services/`), and HTTP endpoints (`routes/`).
- **`database/`**: PostgreSQL schema (`schema.sql`), secondary indexes (`indexes.sql`), and live `EXPLAIN (ANALYZE, BUFFERS)` benchmark script (`benchmark_indexes.py`).
- **`frontend/`**: Modular React UI (`OverviewTab`, `PredictTab`, `AnalyticsTab`, `HistoryTab`) using Tailwind CSS, Recharts, and Axios.
