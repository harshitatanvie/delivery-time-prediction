# Dataset Documentation (`DATA.md`)

## 1. Source, Licence & Generation Method
- **Source**: 100% synthetically generated using [`data/generate_data.py`](data/generate_data.py) with fixed `RANDOM_SEED = 42`.
- **Licence / Privacy**: Original synthetic hackathon dataset (MIT / open educational use). Contains **zero** real customer, restaurant, or rider personal data.
- **Reproducibility Command**:
  ```bash
  python data/generate_data.py
  ```

## 2. Dataset Size & Splits
- **Full History Table (`data/raw/deliveries_synthetic.csv`)**: **500,000** chronological orders spanning `2026-01-01` to `2026-06-30` (used to populate PostgreSQL `deliveries` and `deliveries_partitioned` for realistic indexing & partitioning).
- **Modeling Window (`60,000` chronological latest normal orders)**:
  - `data/processed/train.csv`: **42,000** rows (earliest 70%)
  - `data/processed/val.csv`: **9,000** rows (middle 15%)
  - `data/processed/test.csv`: **9,000** rows (sealed latest 15% — split chronologically before modeling and never used for tuning)
- **Festival-Season Distribution Shift Slice (`data/processed/test_festival_shift.csv`)**: **5,000** synthetic orders (`2026-07-01` to `2026-07-15`, `seed = 819`) modeling festival demand surges, heavier congestion, longer prep backlogs, and higher concurrent rider `active_orders`.

## 3. Fields & Pre-Dispatch Guarantee
Every feature is available **at or before order dispatch** (no post-dispatch timestamps or target leakage):

| Field | Type | Range / Values | Notes |
|---|---|---|---|
| `order_id` | string | `ORD-000001`..`ORD-500000`, `FEST-000001`.. | Unique order identifier |
| `restaurant_id` | string | `REST-001`..`REST-120` | Synthetic restaurant ID |
| `courier_id` | string | `COUR-001`..`COUR-500` | Synthetic rider ID |
| `order_time` | timestamp | ISO-8601 datetime | Chronological dispatch time |
| `city_zone` | category | `Downtown`, `Midtown`, `Suburbs`, `TechPark`, `University` | Urban zone congestion factor |
| `distance_km` | float | `0.5` – `25.0` km | Right-skewed urban distance |
| `traffic_level` | category | `Low`, `Medium`, `High`, `Severe` | Rush-hour & festival correlated |
| `weather_condition` | category | `Clear`, `Cloudy`, `Rain`, `Fog`, `Storm` | Weather multiplier & noise |
| `preparation_time` | float | `5.0` – `55.0` min | Complexity + zone + rush-hour kitchen prep |
| `courier_experience` | float | `0.0` – `10.0` years | Rider tenure |
| `rider_rating` | float | `2.5` – `5.0` | Rider service rating |
| `active_orders` | int | `0` – `5` | Concurrent active orders held by rider |
| `vehicle_type` | category | `Bicycle`, `Scooter`, `Motorcycle`, `Car` | Interacts non-linearly with distance & traffic |
| `order_complexity` | category | `Low`, `Medium`, `High` | Packaging/handoff overhead |
| `is_festival_peak` | boolean | `false` / `true` | Marks festival-season shift period |
| `delivery_duration` | float | `8.0` – `160.0` min (**Target**) | Actual delivery time in minutes |

## 4. Known Gaps, Messiness & Biases
1. **Controlled Missingness**: Telemetry columns inject realistic missing values (`traffic_level` ~1.2%, `weather_condition` ~1.5%, `courier_experience` ~1.5%, `rider_rating` ~1.0%), imputed strictly inside `ColumnTransformer` fit on `train.csv` only.
2. **Assumed Relationships**: Travel time models non-linear `vehicle_type × traffic_level` interactions, long-distance bicycle fatigue (`> 6 km`), super-linear `active_orders` batching delays (`> 2` orders), and heteroscedastic storm/distance noise.
3. **Distribution Shift Gap**: Normal training data has `is_festival_peak=false`; unseen festival-season handoff friction (`+2.8 min` + higher kitchen backlog) introduces systematic under-prediction (`-3.04 min` bias) unless monitored or recalibrated.
