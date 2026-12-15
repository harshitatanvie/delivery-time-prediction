"""Feature engineering and preprocessing definitions for delivery duration prediction.

All transformations depend strictly on pre-dispatch order attributes to avoid data leakage.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

NUMERIC_RAW_COLS = [
    "distance_km",
    "preparation_time",
    "courier_experience",
    "rider_rating",
    "active_orders",
]
CATEGORICAL_COLS = [
    "traffic_level",
    "weather_condition",
    "vehicle_type",
    "order_complexity",
    "city_zone",
    "distance_band",
]
ENGINEERED_NUMERIC_COLS = [
    "order_hour",
    "day_of_week",
    "is_weekend",
    "is_rush_hour",
    "est_base_travel_min",
    "distance_x_prep",
    "active_orders_penalty",
    "is_long_bicycle",
]

ALL_NUMERIC_COLS = NUMERIC_RAW_COLS + ENGINEERED_NUMERIC_COLS
REQUIRED_INPUT_COLS = NUMERIC_RAW_COLS + [
    "traffic_level",
    "weather_condition",
    "vehicle_type",
    "order_complexity",
    "city_zone",
]

VEHICLE_NOMINAL_SPEED_KMH = {
    "Bicycle": 14.5,
    "Scooter": 24.0,
    "Motorcycle": 31.0,
    "Car": 26.5,
}


def clean_delivery_dataframe(df: pd.DataFrame, is_training: bool = True) -> pd.DataFrame:
    """Clean delivery DataFrame without leaking aggregate statistics across splits."""
    cleaned = df.copy()

    if "city_zone" not in cleaned.columns:
        cleaned["city_zone"] = "Midtown"
    if "rider_rating" not in cleaned.columns:
        cleaned["rider_rating"] = 4.5
    if "active_orders" not in cleaned.columns:
        cleaned["active_orders"] = 1

    for col in ["traffic_level", "weather_condition", "vehicle_type", "order_complexity", "city_zone"]:
        if col in cleaned.columns:
            cleaned[col] = cleaned[col].where(cleaned[col].notna(), np.nan)
            mask = cleaned[col].notna()
            cleaned.loc[mask, col] = cleaned.loc[mask, col].astype(str).str.strip()

    for col in NUMERIC_RAW_COLS:
        if col in cleaned.columns:
            cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")

    if "distance_km" in cleaned.columns:
        cleaned.loc[cleaned["distance_km"] <= 0, "distance_km"] = np.nan
    if "preparation_time" in cleaned.columns:
        cleaned.loc[cleaned["preparation_time"] < 0, "preparation_time"] = np.nan
    if "courier_experience" in cleaned.columns:
        cleaned.loc[cleaned["courier_experience"] < 0, "courier_experience"] = np.nan
    if "rider_rating" in cleaned.columns:
        cleaned.loc[(cleaned["rider_rating"] < 1.0) | (cleaned["rider_rating"] > 5.0), "rider_rating"] = np.nan
    if "active_orders" in cleaned.columns:
        cleaned.loc[cleaned["active_orders"] < 0, "active_orders"] = 0

    if is_training and "delivery_duration" in cleaned.columns:
        cleaned["delivery_duration"] = pd.to_numeric(cleaned["delivery_duration"], errors="coerce")
        cleaned = cleaned.dropna(subset=["delivery_duration"])
        cleaned = cleaned[cleaned["delivery_duration"] > 0].reset_index(drop=True)

    return cleaned


class DeliveryFeatureEngineer(BaseEstimator, TransformerMixin):
    """Stateless transformer deriving pre-dispatch temporal, band, and domain features."""

    def fit(self, X: pd.DataFrame, y: pd.Series | None = None) -> "DeliveryFeatureEngineer":
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        df = X.copy()

        if "city_zone" not in df.columns:
            df["city_zone"] = "Midtown"
        if "rider_rating" not in df.columns:
            df["rider_rating"] = 4.5
        if "active_orders" not in df.columns:
            df["active_orders"] = 1

        if "order_time" in df.columns:
            parsed_time = pd.to_datetime(df["order_time"], errors="coerce")
        else:
            parsed_time = pd.Series(pd.Timestamp("2026-04-01T12:30:00"), index=df.index)

        fallback = pd.Timestamp("2026-04-01T12:30:00")
        parsed_time = parsed_time.fillna(fallback)

        order_hour = parsed_time.dt.hour.astype(float)
        day_of_week = parsed_time.dt.dayofweek.astype(float)
        is_weekend = (day_of_week >= 5).astype(float)
        is_rush_hour = (
            ((order_hour >= 12) & (order_hour <= 14))
            | ((order_hour >= 18) & (order_hour <= 21))
        ).astype(float)

        dist = pd.to_numeric(df["distance_km"], errors="coerce").fillna(4.0)
        prep = pd.to_numeric(df["preparation_time"], errors="coerce").fillna(15.0)
        active_ord = pd.to_numeric(df["active_orders"], errors="coerce").fillna(1.0)
        vehicle = df["vehicle_type"].fillna("Scooter").astype(str)

        nominal_speed = vehicle.map(VEHICLE_NOMINAL_SPEED_KMH).fillna(24.0)
        est_base_travel_min = (dist / nominal_speed) * 60.0
        distance_x_prep = dist * prep
        active_orders_penalty = active_ord * 3.4 + np.maximum(0.0, active_ord - 2.0) * 2.2
        is_long_bicycle = ((vehicle == "Bicycle") & (dist > 6.0)).astype(float)

        distance_band = np.where(
            dist < 2.5,
            "Short",
            np.where(dist < 6.0, "Medium", np.where(dist < 12.0, "Long", "ExtraLong")),
        )

        df["order_hour"] = order_hour
        df["day_of_week"] = day_of_week
        df["is_weekend"] = is_weekend
        df["is_rush_hour"] = is_rush_hour
        df["est_base_travel_min"] = est_base_travel_min
        df["distance_x_prep"] = distance_x_prep
        df["active_orders_penalty"] = active_orders_penalty
        df["is_long_bicycle"] = is_long_bicycle
        df["distance_band"] = distance_band

        return df[ALL_NUMERIC_COLS + CATEGORICAL_COLS]


def build_preprocessor() -> ColumnTransformer:
    """Create the scikit-learn ColumnTransformer for numeric and categorical features."""
    numeric_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("num", numeric_pipe, ALL_NUMERIC_COLS),
            ("cat", categorical_pipe, CATEGORICAL_COLS),
        ],
        remainder="drop",
    )
