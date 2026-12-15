# Project Overview — AI-Based Delivery Time Prediction System

## Problem Statement (Track B)
Accurate delivery duration estimation is critical for dispatch planning, courier allocation, and customer transparency. This project implements a complete, end-to-end **classical Machine Learning regression system** that predicts food/parcel delivery duration in minutes using strictly pre-dispatch order features.

## Core Capabilities
- **Reproducible Synthetic Dataset Pipeline**: Chronological generation of 25,000 synthetic delivery records (`seed=42`) split strictly by time (70% train / 15% validation / 15% isolated test) with zero data leakage.
- **Classical ML Regression & Evaluation**: Trains, validates, and compares Linear Regression, Random Forest Regressor, and Gradient Boosting Regressor (with optional XGBoost support when native OpenMP/DLL execution is permitted). Selects the winning pipeline by validation MAE and serializes the full preprocessing + estimator pipeline via Joblib.
- **PostgreSQL Persistence & Query Optimization**: Stores historical deliveries, active model versions, and live predictions with relational foreign keys and B-tree indexes verified via `EXPLAIN (ANALYZE, BUFFERS)`.
- **FastAPI REST Backend**: Exposes `/health`, `/version`, `/predict`, `/predictions`, `/metrics`, and `/deliveries` with strict Pydantic validation, OpenAPI docs, and SQLAlchemy connection management.
- **Interactive React Dashboard**: Built with React, Vite, Tailwind CSS, Recharts, and Axios across four views: Overview, Delivery Prediction, Analytics, and Prediction History.

## Important Scope & Synthetic Data Disclosure
All training, validation, and test records are **synthetically generated** by `data/generate_data.py` to model realistic courier dynamics (distance, vehicle speed profiles, traffic congestion, weather penalties, kitchen preparation time, and rush-hour interactions). Metrics reported in this repository reflect accuracy on this synthetic distribution and **must not** be claimed as real-world operational delivery accuracy.
