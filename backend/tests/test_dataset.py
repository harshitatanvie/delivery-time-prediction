"""Tests for reproducible synthetic dataset generation and leakage-free splitting."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from data.generate_data import (
    CITY_ZONES,
    COMPLEXITY_LEVELS,
    TRAFFIC_LEVELS,
    VEHICLE_TYPES,
    WEATHER_CONDITIONS,
    generate_synthetic_deliveries,
    split_and_save_datasets,
)


def test_dataset_reproducibility_same_seed() -> None:
    df1 = generate_synthetic_deliveries(n_records=300, seed=42, inject_missing=True)
    df2 = generate_synthetic_deliveries(n_records=300, seed=42, inject_missing=True)
    pd.testing.assert_frame_equal(df1, df2)


def test_dataset_different_seed_differs() -> None:
    df1 = generate_synthetic_deliveries(n_records=300, seed=42, inject_missing=False)
    df2 = generate_synthetic_deliveries(n_records=300, seed=99, inject_missing=False)
    assert not df1["delivery_duration"].equals(df2["delivery_duration"])


def test_dataset_schema_and_value_ranges() -> None:
    df = generate_synthetic_deliveries(n_records=500, seed=42, inject_missing=False)
    expected_cols = {
        "order_id",
        "restaurant_id",
        "courier_id",
        "order_time",
        "city_zone",
        "distance_km",
        "traffic_level",
        "weather_condition",
        "preparation_time",
        "courier_experience",
        "rider_rating",
        "active_orders",
        "vehicle_type",
        "order_complexity",
        "is_festival_peak",
        "delivery_duration",
    }
    assert expected_cols.issubset(set(df.columns))
    assert df["order_id"].is_unique
    assert (df["distance_km"] >= 0.5).all() and (df["distance_km"] <= 25.0).all()
    assert (df["rider_rating"] >= 2.5).all() and (df["rider_rating"] <= 5.0).all()
    assert (df["active_orders"] >= 0).all() and (df["active_orders"] <= 5).all()
    assert (df["delivery_duration"] >= 8.0).all()
    assert set(df["city_zone"].unique()).issubset(set(CITY_ZONES))
    assert set(df["traffic_level"].unique()).issubset(set(TRAFFIC_LEVELS))
    assert set(df["weather_condition"].unique()).issubset(set(WEATHER_CONDITIONS))
    assert set(df["vehicle_type"].unique()).issubset(set(VEHICLE_TYPES))
    assert set(df["order_complexity"].unique()).issubset(set(COMPLEXITY_LEVELS))


def test_chronological_splits_and_festival_slice(tmp_path: Path) -> None:
    df = generate_synthetic_deliveries(n_records=400, seed=42, inject_missing=True)
    fest = generate_synthetic_deliveries(n_records=120, seed=100, festival_shift=True, start_date="2026-07-01", span_days=10)
    counts = split_and_save_datasets(df, tmp_path, modeling_rows=400, festival_df=fest)
    assert counts["train"] == 280
    assert counts["val"] == 60
    assert counts["test"] == 60
    assert counts["festival_shift"] == 120

    train_df = pd.read_csv(tmp_path / "processed" / "train.csv")
    val_df = pd.read_csv(tmp_path / "processed" / "val.csv")
    test_df = pd.read_csv(tmp_path / "processed" / "test.csv")
    fest_df = pd.read_csv(tmp_path / "processed" / "test_festival_shift.csv")

    assert train_df["order_time"].max() <= val_df["order_time"].min()
    assert val_df["order_time"].max() <= test_df["order_time"].min()
    assert test_df["order_time"].max() <= fest_df["order_time"].min()
    assert set(train_df["order_id"]).isdisjoint(set(test_df["order_id"]))


def test_dataset_minimum_records_validation() -> None:
    with pytest.raises(ValueError):
        generate_synthetic_deliveries(n_records=50, seed=42)
