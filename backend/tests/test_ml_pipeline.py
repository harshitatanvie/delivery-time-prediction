"""Tests for data cleaning, feature engineering, preprocessing, and ML inference."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from backend.ml.evaluate import compute_regression_metrics
from backend.ml.features import (
    ALL_NUMERIC_COLS,
    CATEGORICAL_COLS,
    DeliveryFeatureEngineer,
    build_preprocessor,
    clean_delivery_dataframe,
)
from backend.ml.predict import DeliveryPredictor

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_clean_delivery_dataframe_handles_invalid_and_missing_values() -> None:
    raw = pd.DataFrame(
        [
            {
                "order_time": "2026-03-01T13:00:00",
                "distance_km": -2.0,
                "traffic_level": " High ",
                "weather_condition": None,
                "preparation_time": 12.0,
                "courier_experience": 3.0,
                "vehicle_type": "Scooter",
                "order_complexity": "Medium",
                "delivery_duration": 25.0,
            },
            {
                "order_time": "2026-03-01T14:00:00",
                "distance_km": 4.0,
                "traffic_level": "Low",
                "weather_condition": "Clear",
                "preparation_time": 10.0,
                "courier_experience": 2.0,
                "vehicle_type": "Bicycle",
                "order_complexity": "Low",
                "delivery_duration": -5.0,
            },
        ]
    )
    cleaned = clean_delivery_dataframe(raw, is_training=True)
    # Row with non-positive delivery_duration should be dropped
    assert len(cleaned) == 1
    assert pd.isna(cleaned.loc[0, "distance_km"])
    assert cleaned.loc[0, "traffic_level"] == "High"


def test_feature_engineering_and_preprocessor_impute_missing() -> None:
    sample = pd.DataFrame(
        [
            {
                "order_time": "2026-03-07T19:15:00",  # Saturday evening rush hour
                "distance_km": 7.5,
                "traffic_level": np.nan,
                "weather_condition": "Rain",
                "preparation_time": 20.0,
                "courier_experience": np.nan,
                "vehicle_type": "Bicycle",
                "order_complexity": "High",
            },
            {
                "order_time": "2026-03-04T10:00:00",  # Wednesday off-peak
                "distance_km": 3.0,
                "traffic_level": "Low",
                "weather_condition": "Clear",
                "preparation_time": 12.0,
                "courier_experience": 4.5,
                "vehicle_type": "Scooter",
                "order_complexity": "Low",
            },
        ]
    )
    engineer = DeliveryFeatureEngineer()
    engineered = engineer.transform(sample)
    assert set(ALL_NUMERIC_COLS + CATEGORICAL_COLS).issubset(set(engineered.columns))
    assert engineered.loc[0, "is_weekend"] == 1.0
    assert engineered.loc[0, "is_rush_hour"] == 1.0
    assert engineered.loc[0, "is_long_bicycle"] == 1.0
    assert engineered.loc[1, "is_weekend"] == 0.0

    preprocessor = build_preprocessor()
    transformed = preprocessor.fit_transform(engineered)
    assert not np.isnan(transformed).any()


def test_compute_regression_metrics() -> None:
    metrics = compute_regression_metrics(np.array([20.0, 30.0, 40.0]), np.array([22.0, 29.0, 39.0]))
    assert metrics["mae"] == 1.3333
    assert metrics["rmse"] > 1.0
    assert metrics["r2"] > 0.9


def test_trained_predictor_monotonicity_and_bounds() -> None:
    model_path = PROJECT_ROOT / "models" / "best_model.joblib"
    meta_path = PROJECT_ROOT / "models" / "model_metadata.json"
    predictor = DeliveryPredictor(model_path, meta_path)

    short_easy = predictor.predict_one(
        {
            "order_time": "2026-05-01T10:00:00",
            "distance_km": 1.5,
            "traffic_level": "Low",
            "weather_condition": "Clear",
            "preparation_time": 8.0,
            "courier_experience": 6.0,
            "vehicle_type": "Motorcycle",
            "order_complexity": "Low",
        }
    )
    long_hard = predictor.predict_one(
        {
            "order_time": "2026-05-01T19:30:00",
            "distance_km": 14.0,
            "traffic_level": "Severe",
            "weather_condition": "Storm",
            "preparation_time": 30.0,
            "courier_experience": 0.5,
            "vehicle_type": "Car",
            "order_complexity": "High",
        }
    )
    assert short_easy >= 5.0
    assert long_hard > short_easy + 20.0
