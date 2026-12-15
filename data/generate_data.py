"""Reproducible synthetic dataset generator for Track B – Delivery Time Prediction.

IMPORTANT DISCLOSURE:
This script generates 100% synthetic delivery records for educational and hackathon
demonstration purposes. It does NOT represent real customer orders, courier logs,
or actual competition data. Never claim real-world delivery accuracy from metrics
measured on this synthetic dataset.

Leakage Prevention:
- All features represent information available at or before order dispatch.
- Records are generated chronologically and split strictly by time
  (70% train / 15% validation / 15% test) so no future records leak into training.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

RANDOM_SEED = 42
DEFAULT_NUM_RECORDS = 25000

TRAFFIC_LEVELS = ["Low", "Medium", "High", "Severe"]
WEATHER_CONDITIONS = ["Clear", "Cloudy", "Rain", "Storm", "Fog"]
VEHICLE_TYPES = ["Bicycle", "Scooter", "Motorcycle", "Car"]
COMPLEXITY_LEVELS = ["Low", "Medium", "High"]


def _generate_order_timestamps(rng: np.random.Generator, n: int) -> pd.DatetimeIndex:
    """Generate sorted chronological order timestamps across 180 days."""
    start = datetime(2026, 1, 1, 7, 0, 0)
    # Sample days uniformly across 180 days and hours weighted toward meal times
    day_offsets = rng.integers(0, 180, size=n)
    hour_weights = np.array(
        [
            0.005, 0.003, 0.002, 0.002, 0.003, 0.008,  # 00-05
            0.015, 0.030, 0.045, 0.045, 0.050, 0.080,  # 06-11
            0.115, 0.110, 0.070, 0.045, 0.045, 0.065,  # 12-17
            0.095, 0.110, 0.090, 0.055, 0.025, 0.012,  # 18-23
        ]
    )
    hour_weights = hour_weights / hour_weights.sum()
    hours = rng.choice(24, size=n, p=hour_weights)
    minutes = rng.integers(0, 60, size=n)
    seconds = rng.integers(0, 60, size=n)

    timestamps = [
        start + timedelta(days=int(d), hours=int(h), minutes=int(m), seconds=int(s))
        for d, h, m, s in zip(day_offsets, hours, minutes, seconds)
    ]
    timestamps.sort()
    return pd.DatetimeIndex(timestamps)


def generate_synthetic_deliveries(
    n_records: int = DEFAULT_NUM_RECORDS,
    seed: int = RANDOM_SEED,
    inject_missing: bool = True,
) -> pd.DataFrame:
    """Generate a reproducible synthetic delivery dataset with realistic dynamics.

    Args:
        n_records: Total number of delivery orders to generate.
        seed: Fixed random seed for full reproducibility.
        inject_missing: Whether to inject small realistic missingness (~1.5%)
            into telemetry columns for pipeline cleaning verification.

    Returns:
        Chronologically ordered DataFrame with features and `delivery_duration`.
    """
    if n_records < 100:
        raise ValueError("n_records must be at least 100 for valid train/val/test splits.")

    rng = np.random.default_rng(seed)

    timestamps = _generate_order_timestamps(rng, n_records)
    hours = timestamps.hour.to_numpy()
    weekdays = timestamps.weekday.to_numpy()
    is_weekend = (weekdays >= 5).astype(int)
    is_rush_hour = (((hours >= 12) & (hours <= 14)) | ((hours >= 18) & (hours <= 21))).astype(int)

    order_ids = [f"ORD-{i + 1:06d}" for i in range(n_records)]
    restaurant_ids = [f"REST-{int(r):03d}" for r in rng.integers(1, 61, size=n_records)]
    courier_ids = [f"COUR-{int(c):03d}" for c in rng.integers(1, 151, size=n_records)]

    # Distance in km (right-skewed urban delivery distribution)
    distance_km = np.clip(rng.gamma(shape=2.4, scale=2.3, size=n_records), 0.5, 25.0)
    distance_km = np.round(distance_km, 2)

    # Traffic depends on rush hour & weekday/weekend
    traffic_levels = np.empty(n_records, dtype=object)
    for i in range(n_records):
        if is_rush_hour[i]:
            probs = [0.10, 0.30, 0.40, 0.20]
        elif 7 <= hours[i] <= 22:
            probs = [0.28, 0.44, 0.21, 0.07]
        else:
            probs = [0.65, 0.25, 0.08, 0.02]
        traffic_levels[i] = rng.choice(TRAFFIC_LEVELS, p=probs)

    weather_conditions = rng.choice(
        WEATHER_CONDITIONS,
        size=n_records,
        p=[0.46, 0.25, 0.17, 0.05, 0.07],
    )

    order_complexities = rng.choice(
        COMPLEXITY_LEVELS,
        size=n_records,
        p=[0.42, 0.40, 0.18],
    )

    # Preparation time is strongly shaped by order complexity + kitchen variability
    complexity_prep_base = np.where(
        order_complexities == "Low",
        10.0,
        np.where(order_complexities == "Medium", 16.5, 25.0),
    )
    preparation_time = np.clip(
        complexity_prep_base + rng.normal(0.0, 3.5, size=n_records) + is_rush_hour * 2.5,
        5.0,
        45.0,
    )
    preparation_time = np.round(preparation_time, 1)

    courier_experience = np.round(np.clip(rng.beta(2.0, 2.5, size=n_records) * 10.0, 0.0, 10.0), 1)

    # Vehicle choice correlated mildly with distance (longer orders favor motorcycle/car)
    vehicle_types = np.empty(n_records, dtype=object)
    for i in range(n_records):
        if distance_km[i] < 3.0:
            v_probs = [0.35, 0.35, 0.20, 0.10]
        elif distance_km[i] < 8.0:
            v_probs = [0.10, 0.35, 0.35, 0.20]
        else:
            v_probs = [0.02, 0.18, 0.40, 0.40]
        vehicle_types[i] = rng.choice(VEHICLE_TYPES, p=v_probs)

    # Realistic non-linear target generation (minutes)
    base_speed_kmh = np.where(
        vehicle_types == "Bicycle",
        14.5,
        np.where(
            vehicle_types == "Scooter",
            24.0,
            np.where(vehicle_types == "Motorcycle", 31.0, 26.5),
        ),
    )

    traffic_factor = np.where(
        traffic_levels == "Low",
        1.00,
        np.where(
            traffic_levels == "Medium",
            1.22,
            np.where(traffic_levels == "High", 1.56, 2.02),
        ),
    )
    # Vehicle x Traffic interaction: bicycles bypass heavy road congestion better; cars suffer more
    traffic_factor = np.where(
        vehicle_types == "Bicycle",
        1.0 + (traffic_factor - 1.0) * 0.28,
        np.where(
            vehicle_types == "Motorcycle",
            1.0 + (traffic_factor - 1.0) * 0.72,
            np.where(vehicle_types == "Car", 1.0 + (traffic_factor - 1.0) * 1.18, traffic_factor),
        ),
    )

    weather_factor = np.where(
        weather_conditions == "Clear",
        1.00,
        np.where(
            weather_conditions == "Cloudy",
            1.04,
            np.where(
                weather_conditions == "Fog",
                1.18,
                np.where(weather_conditions == "Rain", 1.26, 1.52),
            ),
        ),
    )

    # Fatigue penalty for bicycles on long trips (> 6 km)
    bicycle_fatigue = np.where(
        (vehicle_types == "Bicycle") & (distance_km > 6.0),
        (distance_km - 6.0) * 1.4,
        0.0,
    )

    experience_multiplier = 1.0 - np.minimum(courier_experience, 10.0) * 0.017

    travel_minutes = (
        (distance_km / base_speed_kmh) * 60.0 * traffic_factor * weather_factor * experience_multiplier
        + bicycle_fatigue
    )

    complexity_handoff = np.where(
        order_complexities == "Low",
        1.5,
        np.where(order_complexities == "Medium", 3.5, 6.5),
    )
    # Courier travels partly while kitchen prepares; high prep still adds net wait
    prep_contribution = preparation_time * 0.72 + np.maximum(0.0, preparation_time - 22.0) * 0.25

    noise_std = 1.8 + 0.10 * distance_km + np.where(weather_conditions == "Storm", 1.4, 0.0)
    noise = rng.normal(0.0, noise_std)

    delivery_duration = (
        3.2
        + prep_contribution
        + travel_minutes
        + complexity_handoff
        + is_weekend * 1.1
        + noise
    )
    delivery_duration = np.round(np.clip(delivery_duration, 8.0, 150.0), 2)

    df = pd.DataFrame(
        {
            "order_id": order_ids,
            "restaurant_id": restaurant_ids,
            "courier_id": courier_ids,
            "order_time": timestamps.strftime("%Y-%m-%dT%H:%M:%S"),
            "distance_km": distance_km,
            "traffic_level": traffic_levels,
            "weather_condition": weather_conditions,
            "preparation_time": preparation_time,
            "courier_experience": courier_experience,
            "vehicle_type": vehicle_types,
            "order_complexity": order_complexities,
            "delivery_duration": delivery_duration,
        }
    )

    if inject_missing:
        # Inject ~1.5% realistic telemetry missingness (target & IDs remain complete)
        for col, rate in [
            ("traffic_level", 0.012),
            ("weather_condition", 0.015),
            ("courier_experience", 0.015),
        ]:
            mask = rng.random(n_records) < rate
            df.loc[mask, col] = np.nan

    return df


def split_and_save_datasets(
    df: pd.DataFrame,
    output_dir: Path,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
) -> dict[str, int]:
    """Split dataset chronologically into train/val/test and persist CSV files."""
    raw_dir = output_dir / "raw"
    processed_dir = output_dir / "processed"
    raw_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    # Sort strictly by order_time to enforce chronological separation
    df_sorted = df.sort_values("order_time").reset_index(drop=True)
    n = len(df_sorted)
    train_end = int(n * train_ratio)
    val_end = int(n * (train_ratio + val_ratio))

    train_df = df_sorted.iloc[:train_end].copy()
    val_df = df_sorted.iloc[train_end:val_end].copy()
    test_df = df_sorted.iloc[val_end:].copy()

    df_sorted.to_csv(raw_dir / "deliveries_synthetic.csv", index=False)
    train_df.to_csv(processed_dir / "train.csv", index=False)
    val_df.to_csv(processed_dir / "val.csv", index=False)
    test_df.to_csv(processed_dir / "test.csv", index=False)

    summary = {
        "is_synthetic": True,
        "random_seed": RANDOM_SEED,
        "total_records": n,
        "train_records": len(train_df),
        "val_records": len(val_df),
        "test_records": len(test_df),
        "train_time_range": [str(train_df["order_time"].iloc[0]), str(train_df["order_time"].iloc[-1])],
        "val_time_range": [str(val_df["order_time"].iloc[0]), str(val_df["order_time"].iloc[-1])],
        "test_time_range": [str(test_df["order_time"].iloc[0]), str(test_df["order_time"].iloc[-1])],
    }
    (processed_dir / "dataset_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return {
        "total": n,
        "train": len(train_df),
        "val": len(val_df),
        "test": len(test_df),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate reproducible synthetic delivery dataset.")
    parser.add_argument("--records", type=int, default=DEFAULT_NUM_RECORDS, help="Number of records")
    parser.add_argument("--seed", type=int, default=RANDOM_SEED, help="Random seed")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="Base data directory",
    )
    args = parser.parse_args()

    df = generate_synthetic_deliveries(n_records=args.records, seed=args.seed, inject_missing=True)
    counts = split_and_save_datasets(df, args.output_dir)
    print(f"Generated {counts['total']} synthetic delivery records (seed={args.seed}).")
    print(f"Splits -> train: {counts['train']}, val: {counts['val']}, test: {counts['test']}")


if __name__ == "__main__":
    main()
