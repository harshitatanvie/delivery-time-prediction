"""Reproducible synthetic dataset generator for Track B – Food Delivery Time Prediction.

IMPORTANT DISCLOSURE:
This script generates 100% synthetic delivery records for hackathon demonstration
and evaluation. It does NOT represent real customer, restaurant, or rider data.

Features (strictly pre-dispatch, zero leakage):
- order_id, restaurant_id, courier_id, order_time
- distance_km, preparation_time, traffic_level, weather_condition
- courier_experience, rider_rating, active_orders, vehicle_type, city_zone, order_complexity
- delivery_duration (target variable in minutes)
- is_festival_peak (for festival-season distribution shift evaluation)

Outputs:
- data/raw/deliveries_synthetic.csv (500,000-row history table by default, fast vectorized generation)
- data/processed/train.csv (chronological first 70% of dev+test window)
- data/processed/val.csv (chronological next 15%)
- data/processed/test.csv (sealed final 15% normal test set — never tuned on)
- data/processed/test_festival_shift.csv (sealed festival-season shifted evaluation slice)
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

RANDOM_SEED = 42
DEFAULT_NUM_RECORDS = 500_000
MODELING_SAMPLE_SIZE = 60_000  # Chronological modeling subset from history for fast reproducible training

TRAFFIC_LEVELS = np.array(["Low", "Medium", "High", "Severe"], dtype=object)
WEATHER_CONDITIONS = np.array(["Clear", "Cloudy", "Rain", "Storm", "Fog"], dtype=object)
VEHICLE_TYPES = np.array(["Bicycle", "Scooter", "Motorcycle", "Car"], dtype=object)
COMPLEXITY_LEVELS = np.array(["Low", "Medium", "High"], dtype=object)
CITY_ZONES = np.array(["Downtown", "Midtown", "Suburbs", "TechPark", "University"], dtype=object)


def generate_synthetic_deliveries(
    n_records: int = DEFAULT_NUM_RECORDS,
    seed: int = RANDOM_SEED,
    inject_missing: bool = True,
    festival_shift: bool = False,
    start_date: str = "2026-01-01",
    span_days: int = 180,
    order_id_offset: int = 0,
) -> pd.DataFrame:
    """Vectorized, reproducible synthetic delivery data generator."""
    if n_records < 100:
        raise ValueError("n_records must be at least 100 for valid train/val/test splits.")

    rng = np.random.default_rng(seed)

    # Chronological timestamps across span_days
    start_ts = np.datetime64(f"{start_date}T00:00:00")
    day_offsets = rng.integers(0, span_days, size=n_records)
    hour_weights = np.array(
        [
            0.005, 0.003, 0.002, 0.002, 0.003, 0.008,
            0.015, 0.030, 0.045, 0.045, 0.050, 0.080,
            0.115, 0.110, 0.070, 0.045, 0.045, 0.065,
            0.095, 0.110, 0.090, 0.055, 0.025, 0.012,
        ]
    )
    hour_weights /= hour_weights.sum()
    hours = rng.choice(24, size=n_records, p=hour_weights)
    minutes = rng.integers(0, 60, size=n_records)
    seconds = rng.integers(0, 60, size=n_records)

    total_seconds = day_offsets * 86400 + hours * 3600 + minutes * 60 + seconds
    total_seconds.sort()

    timestamps = pd.to_datetime(start_ts) + pd.to_timedelta(total_seconds, unit="s")
    hours_sorted = timestamps.hour.to_numpy()
    weekdays = timestamps.weekday.to_numpy()
    is_weekend = (weekdays >= 5).astype(int)
    is_rush_hour = (((hours_sorted >= 12) & (hours_sorted <= 14)) | ((hours_sorted >= 18) & (hours_sorted <= 21))).astype(int)

    prefix = "FEST" if festival_shift else "ORD"
    order_ids = [f"{prefix}-{order_id_offset + i + 1:06d}" for i in range(n_records)]

    rest_nums = rng.integers(1, 121, size=n_records)
    cour_nums = rng.integers(1, 501, size=n_records)
    restaurant_ids = [f"REST-{r:03d}" for r in rest_nums]
    courier_ids = [f"COUR-{c:03d}" for c in cour_nums]

    # City zone correlated mildly with restaurant ID
    zone_idx = (rest_nums + rng.integers(0, 2, size=n_records)) % len(CITY_ZONES)
    city_zones = CITY_ZONES[zone_idx]

    # Distance in km
    distance_scale = 2.6 if festival_shift else 2.3
    distance_km = np.round(np.clip(rng.gamma(shape=2.4, scale=distance_scale, size=n_records), 0.5, 25.0), 2)

    # Traffic level probabilities (shifted upward during festival season & rush hours)
    u_traffic = rng.random(n_records)
    if festival_shift:
        # Heavy congestion shift
        c1 = np.where(is_rush_hour == 1, 0.04, 0.14)
        c2 = np.where(is_rush_hour == 1, 0.22, 0.44)
        c3 = np.where(is_rush_hour == 1, 0.60, 0.80)
    else:
        c1 = np.where(is_rush_hour == 1, 0.10, 0.34)
        c2 = np.where(is_rush_hour == 1, 0.40, 0.76)
        c3 = np.where(is_rush_hour == 1, 0.80, 0.94)

    traffic_idx = np.where(u_traffic < c1, 0, np.where(u_traffic < c2, 1, np.where(u_traffic < c3, 2, 3)))
    traffic_levels = TRAFFIC_LEVELS[traffic_idx]

    weather_conditions = rng.choice(
        WEATHER_CONDITIONS,
        size=n_records,
        p=[0.42, 0.24, 0.20, 0.07, 0.07] if festival_shift else [0.46, 0.25, 0.17, 0.05, 0.07],
    )

    order_complexities = rng.choice(
        COMPLEXITY_LEVELS,
        size=n_records,
        p=[0.28, 0.44, 0.28] if festival_shift else [0.42, 0.40, 0.18],
    )

    # Restaurant prep time (festival season adds kitchen backlog)
    complexity_prep_base = np.where(
        order_complexities == "Low",
        10.0,
        np.where(order_complexities == "Medium", 16.5, 25.0),
    )
    festival_prep_bump = 5.5 if festival_shift else 0.0
    zone_prep_bump = np.where(city_zones == "Downtown", 2.0, np.where(city_zones == "TechPark", 1.2, 0.0))
    preparation_time = np.round(
        np.clip(
            complexity_prep_base
            + rng.normal(0.0, 3.5, size=n_records)
            + is_rush_hour * 2.8
            + zone_prep_bump
            + festival_prep_bump,
            5.0,
            55.0,
        ),
        1,
    )

    # Courier attributes (persistent rider traits + dynamic active order load)
    courier_base_exp = np.round(np.clip(rng.default_rng(seed + 1) if False else rng.beta(2.0, 2.5, size=n_records) * 10.0, 0.0, 10.0), 1)
    rider_rating = np.round(np.clip(3.9 + courier_base_exp * 0.09 + rng.normal(0.0, 0.22, size=n_records), 2.5, 5.0), 2)

    active_orders_lambda = (1.9 if festival_shift else 0.85) + is_rush_hour * 0.95
    active_orders = np.clip(rng.poisson(lam=active_orders_lambda, size=n_records), 0, 5)

    # Vehicle type correlated with distance
    u_veh = rng.random(n_records)
    v_c1 = np.where(distance_km < 3.0, 0.35, np.where(distance_km < 8.0, 0.10, 0.02))
    v_c2 = np.where(distance_km < 3.0, 0.70, np.where(distance_km < 8.0, 0.45, 0.20))
    v_c3 = np.where(distance_km < 3.0, 0.90, np.where(distance_km < 8.0, 0.80, 0.60))
    veh_idx = np.where(u_veh < v_c1, 0, np.where(u_veh < v_c2, 1, np.where(u_veh < v_c3, 2, 3)))
    vehicle_types = VEHICLE_TYPES[veh_idx]

    # Physics & non-linear interaction target formula
    base_speed_kmh = np.where(
        vehicle_types == "Bicycle",
        14.5,
        np.where(vehicle_types == "Scooter", 24.0, np.where(vehicle_types == "Motorcycle", 31.0, 26.5)),
    )
    traffic_factor = np.where(
        traffic_levels == "Low",
        1.00,
        np.where(traffic_levels == "Medium", 1.22, np.where(traffic_levels == "High", 1.56, 2.02)),
    )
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
            np.where(weather_conditions == "Fog", 1.18, np.where(weather_conditions == "Rain", 1.26, 1.52)),
        ),
    )
    zone_congestion = np.where(
        city_zones == "Downtown",
        1.14,
        np.where(city_zones == "Midtown", 1.07, np.where(city_zones == "University", 1.05, 1.00)),
    )
    bicycle_fatigue = np.where((vehicle_types == "Bicycle") & (distance_km > 6.0), (distance_km - 6.0) * 1.4, 0.0)

    experience_multiplier = 1.0 - np.minimum(courier_base_exp, 10.0) * 0.015
    rating_multiplier = 1.0 - (rider_rating - 4.0) * 0.035

    travel_minutes = (
        (distance_km / base_speed_kmh)
        * 60.0
        * traffic_factor
        * weather_factor
        * zone_congestion
        * experience_multiplier
        * rating_multiplier
        + bicycle_fatigue
    )

    # Batching penalty: each extra active order on the rider adds ~3.4 min stop/detour time (non-linear above 2)
    batch_delay = active_orders * 3.4 + np.maximum(0, active_orders - 2) * 2.2
    complexity_handoff = np.where(order_complexities == "Low", 1.5, np.where(order_complexities == "Medium", 3.5, 6.5))
    prep_contribution = preparation_time * 0.72 + np.maximum(0.0, preparation_time - 22.0) * 0.25
    festival_handoff_delay = 2.8 if festival_shift else 0.0

    noise_std = 1.8 + 0.09 * distance_km + np.where(weather_conditions == "Storm", 1.4, 0.0) + (0.8 if festival_shift else 0.0)
    noise = rng.normal(0.0, noise_std)

    delivery_duration = np.round(
        np.clip(
            3.2
            + prep_contribution
            + travel_minutes
            + batch_delay
            + complexity_handoff
            + is_weekend * 1.1
            + festival_handoff_delay
            + noise,
            8.0,
            160.0,
        ),
        2,
    )

    df = pd.DataFrame(
        {
            "order_id": order_ids,
            "restaurant_id": restaurant_ids,
            "courier_id": courier_ids,
            "order_time": timestamps.strftime("%Y-%m-%dT%H:%M:%S"),
            "city_zone": city_zones,
            "distance_km": distance_km,
            "traffic_level": traffic_levels,
            "weather_condition": weather_conditions,
            "preparation_time": preparation_time,
            "courier_experience": courier_base_exp,
            "rider_rating": rider_rating,
            "active_orders": active_orders,
            "vehicle_type": vehicle_types,
            "order_complexity": order_complexities,
            "is_festival_peak": np.full(n_records, festival_shift, dtype=bool),
            "delivery_duration": delivery_duration,
        }
    )

    if inject_missing:
        for col, rate in [
            ("traffic_level", 0.012),
            ("weather_condition", 0.015),
            ("courier_experience", 0.015),
            ("rider_rating", 0.010),
        ]:
            mask = rng.random(n_records) < rate
            df.loc[mask, col] = np.nan

    return df


def split_and_save_datasets(
    df: pd.DataFrame,
    output_dir: Path,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    modeling_rows: int = MODELING_SAMPLE_SIZE,
    festival_df: pd.DataFrame | None = None,
) -> dict[str, int]:
    """Save 500k history CSV and strictly chronological train/val/test + festival shift splits."""
    raw_dir = output_dir / "raw"
    processed_dir = output_dir / "processed"
    raw_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    df_sorted = df.sort_values("order_time").reset_index(drop=True)
    df_sorted.to_csv(raw_dir / "deliveries_synthetic.csv", index=False)

    # Use chronological modeling subset (or full df if smaller) so ML training stays fast & clean
    model_df = df_sorted.tail(min(len(df_sorted), modeling_rows)).reset_index(drop=True)
    n = len(model_df)
    train_end = int(n * train_ratio)
    val_end = int(n * (train_ratio + val_ratio))

    train_df = model_df.iloc[:train_end].copy()
    val_df = model_df.iloc[train_end:val_end].copy()
    test_df = model_df.iloc[val_end:].copy()

    train_df.to_csv(processed_dir / "train.csv", index=False)
    val_df.to_csv(processed_dir / "val.csv", index=False)
    test_df.to_csv(processed_dir / "test.csv", index=False)

    fest_count = 0
    if festival_df is not None:
        fest_sorted = festival_df.sort_values("order_time").reset_index(drop=True)
        fest_sorted.to_csv(processed_dir / "test_festival_shift.csv", index=False)
        fest_count = len(fest_sorted)

    summary = {
        "is_synthetic": True,
        "random_seed": RANDOM_SEED,
        "history_total_records": len(df_sorted),
        "modeling_records": n,
        "train_records": len(train_df),
        "val_records": len(val_df),
        "test_records": len(test_df),
        "festival_shift_records": fest_count,
        "train_time_range": [str(train_df["order_time"].iloc[0]), str(train_df["order_time"].iloc[-1])],
        "val_time_range": [str(val_df["order_time"].iloc[0]), str(val_df["order_time"].iloc[-1])],
        "test_time_range": [str(test_df["order_time"].iloc[0]), str(test_df["order_time"].iloc[-1])],
    }
    (processed_dir / "dataset_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return {
        "total": len(df_sorted),
        "train": len(train_df),
        "val": len(val_df),
        "test": len(test_df),
        "festival_shift": fest_count,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate reproducible synthetic delivery datasets.")
    parser.add_argument("--records", type=int, default=DEFAULT_NUM_RECORDS, help="Total history records")
    parser.add_argument("--festival-records", type=int, default=5000, help="Festival shifted test records")
    parser.add_argument("--modeling-rows", type=int, default=MODELING_SAMPLE_SIZE, help="Rows used for train/val/test CSVs")
    parser.add_argument("--seed", type=int, default=RANDOM_SEED, help="Random seed")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()

    history_df = generate_synthetic_deliveries(
        n_records=args.records,
        seed=args.seed,
        inject_missing=True,
        festival_shift=False,
        start_date="2026-01-01",
        span_days=180,
    )
    festival_df = generate_synthetic_deliveries(
        n_records=args.festival_records,
        seed=args.seed + 777,
        inject_missing=True,
        festival_shift=True,
        start_date="2026-07-01",
        span_days=15,
    )
    counts = split_and_save_datasets(
        history_df,
        args.output_dir,
        modeling_rows=args.modeling_rows,
        festival_df=festival_df,
    )
    print(f"Generated {counts['total']:,} synthetic history records (seed={args.seed}).")
    print(
        f"Modeling splits -> train: {counts['train']:,}, val: {counts['val']:,}, "
        f"test: {counts['test']:,}, festival_shift: {counts['festival_shift']:,}"
    )


if __name__ == "__main__":
    main()
