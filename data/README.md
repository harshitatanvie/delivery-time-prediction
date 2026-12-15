# Delivery Dataset (Synthetic)

> **Important Disclosure**: This dataset is **100% synthetically generated** for the Track B – Delivery Time Prediction hackathon project using `data/generate_data.py`. It does **not** represent real customer orders, restaurant operations, or actual competition delivery records. Do **not** claim real-world delivery accuracy from metrics measured on this synthetic dataset.

## Generation & Reproducibility

Run the generator from the project root:

```bash
python data/generate_data.py
```

By default, the script uses a fixed random seed (`RANDOM_SEED = 42`) and produces:
- `data/processed/train.csv` (70% of records, chronological earliest)
- `data/processed/val.csv` (15% of records, middle chronological window)
- `data/processed/test.csv` (15% of records, latest chronological window — held out and strictly isolated)
- `data/raw/deliveries_synthetic.csv` (complete combined synthetic dataset for database seeding and inspection)

Running the script again with the same `--seed` produces byte-for-byte identical splits.

## Schema & Leakage Prevention

Every feature is strictly available **at or before order dispatch** (no post-dispatch or future information is included):

| Column | Type | Description |
|---|---|---|
| `order_id` | `str` | Unique synthetic order identifier (`ORD-000001`, ...) |
| `restaurant_id` | `str` | Synthetic restaurant identifier (`REST-001` .. `REST-050`) |
| `courier_id` | `str` | Synthetic courier identifier (`COUR-001` .. `COUR-120`) |
| `order_time` | `datetime` | Timestamp when order was placed (ISO-8601) |
| `distance_km` | `float` | Road distance from restaurant to drop-off in kilometers (`0.5` – `25.0`) |
| `traffic_level` | `str` | Observed traffic at order time (`Low`, `Medium`, `High`, `Severe`) |
| `weather_condition` | `str` | Observed weather at order time (`Clear`, `Cloudy`, `Rain`, `Storm`, `Fog`) |
| `preparation_time` | `float` | Estimated/scheduled kitchen prep time in minutes (`5.0` – `45.0`) |
| `courier_experience` | `float` | Courier tenure/experience in years (`0.0` – `10.0`) |
| `vehicle_type` | `str` | Courier vehicle (`Bicycle`, `Scooter`, `Motorcycle`, `Car`) |
| `order_complexity` | `str` | Order size/packaging complexity (`Low`, `Medium`, `High`) |
| `delivery_duration` | `float` | **Target variable**: total delivery duration in minutes |
