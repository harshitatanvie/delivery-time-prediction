# Delivery Dataset (Synthetic, 500k History + Festival Shift)

> **Important Disclosure**: This dataset is **100% synthetically generated** for Track B – Food Delivery Time Prediction using `data/generate_data.py` (`RANDOM_SEED = 42`). It does **not** represent real customer orders, restaurant operations, or courier logs.

## Generation & Reproducibility

```bash
python data/generate_data.py
```

By default (`seed=42`), this generates:
- `data/raw/deliveries_synthetic.csv` (**500,000** chronological orders across `2026-01-01` – `2026-06-30` for PostgreSQL indexing & partitioning benchmarks)
- `data/processed/train.csv` (`42,000` rows, earliest 70% of the modeling window)
- `data/processed/val.csv` (`9,000` rows, middle 15%)
- `data/processed/test.csv` (`9,000` rows, latest 15% — sealed and isolated)
- `data/processed/test_festival_shift.csv` (`5,000` rows across `2026-07-01` – `2026-07-15` simulating festival-season demand/traffic/prep shift)

## Schema (Strictly Pre-Dispatch)

| Column | Type | Description |
|---|---|---|
| `order_id` | `str` | Unique order ID (`ORD-000001`..`ORD-500000`, `FEST-000001`..) |
| `restaurant_id` | `str` | Restaurant identifier (`REST-001` .. `REST-120`) |
| `courier_id` | `str` | Rider/courier identifier (`COUR-001` .. `COUR-500`) |
| `order_time` | `datetime` | Order placement timestamp (ISO-8601) |
| `city_zone` | `str` | Delivery zone (`Downtown`, `Midtown`, `Suburbs`, `TechPark`, `University`) |
| `distance_km` | `float` | Restaurant-to-customer road distance (`0.5` – `25.0` km) |
| `traffic_level` | `str` | Traffic at dispatch (`Low`, `Medium`, `High`, `Severe`) |
| `weather_condition` | `str` | Weather at dispatch (`Clear`, `Cloudy`, `Rain`, `Fog`, `Storm`) |
| `preparation_time` | `float` | Restaurant prep estimate in minutes (`5.0` – `55.0`) |
| `courier_experience` | `float` | Rider tenure in years (`0.0` – `10.0`) |
| `rider_rating` | `float` | Rider historical rating (`2.5` – `5.0`) |
| `active_orders` | `int` | Concurrent active orders held by rider at dispatch (`0` – `5`) |
| `vehicle_type` | `str` | Vehicle (`Bicycle`, `Scooter`, `Motorcycle`, `Car`) |
| `order_complexity` | `str` | Order complexity (`Low`, `Medium`, `High`) |
| `is_festival_peak` | `bool` | Festival-season demand flag (`false` in normal history, `true` in festival slice) |
| `delivery_duration` | `float` | **Target**: actual delivery duration in minutes (`8.0` – `160.0`) |
