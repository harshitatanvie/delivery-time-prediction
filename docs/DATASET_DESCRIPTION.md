# Dataset Description (Synthetic)

> **Disclosure**: This dataset is **100% synthetic** and created programmatically by `data/generate_data.py` (`RANDOM_SEED = 42`). It is not actual competition or production courier data.

## Dataset Summary
- **Total Records**: 25,000
- **Time Span**: 180-day synthetic window starting `2026-01-01`
- **Chronological Splits (Zero Temporal Leakage)**:
  - `data/processed/train.csv`: **17,500 rows** (earliest 70%)
  - `data/processed/val.csv`: **3,750 rows** (middle 15%)
  - `data/processed/test.csv`: **3,750 rows** (latest 15%, strictly held out until final evaluation)
- **Combined Archive**: `data/raw/deliveries_synthetic.csv`

## Feature Schema (Pre-Dispatch Only)

| Column | Type | Range / Allowed Values | Leakage Risk |
|---|---|---|---|
| `order_id` | string | `ORD-000001` .. `ORD-025000` | Identifier only (not used by model) |
| `restaurant_id` | string | `REST-001` .. `REST-060` | Identifier only (not used by model) |
| `courier_id` | string | `COUR-001` .. `COUR-150` | Identifier only (not used by model) |
| `order_time` | timestamp | ISO-8601 datetime | Known at order placement |
| `distance_km` | float | `0.5` – `25.0` km | Known at dispatch |
| `traffic_level` | category | `Low`, `Medium`, `High`, `Severe` (~1.2% synthetic missingness) | Observed at dispatch |
| `weather_condition` | category | `Clear`, `Cloudy`, `Rain`, `Fog`, `Storm` (~1.5% synthetic missingness) | Observed at dispatch |
| `preparation_time` | float | `5.0` – `45.0` min | Estimated/scheduled at order time |
| `courier_experience` | float | `0.0` – `10.0` years (~1.5% synthetic missingness) | Courier profile at dispatch |
| `vehicle_type` | category | `Bicycle`, `Scooter`, `Motorcycle`, `Car` | Courier profile at dispatch |
| `order_complexity` | category | `Low`, `Medium`, `High` | Order basket size at placement |
| `delivery_duration` | float | `8.0` – `150.0` min (**Target**) | Outcome variable |

## Leakage Prevention & Cleaning
1. No post-dispatch variables (such as actual pickup timestamp, route detours, or customer wait feedback) are included.
2. Time-based splitting ensures the model never trains on future orders to predict past orders.
3. Missing values in `traffic_level`, `weather_condition`, and `courier_experience` are imputed inside a `ColumnTransformer` fit **exclusively** on `train.csv`.
