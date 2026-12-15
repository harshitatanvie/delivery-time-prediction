# Database Optimization & EXPLAIN ANALYZE Evidence

## Relational Schema (`database/schema.sql`)
- **`model_versions`**: Tracks registered ML model versions, evaluation metrics (`mae`, `rmse`, `r2`), active flag, and JSONB metadata.
- **`deliveries`**: Stores 25,000 delivery records (`train`, `val`, `test`, and `live` split tags) with `CHECK` constraints and unique `order_id`.
- **`predictions`**: Stores real-time inference outputs linked via foreign keys `model_version_id -> model_versions(id)` and optional `delivery_id -> deliveries(id)`.

## Secondary Indexes (`database/indexes.sql`)
- `idx_deliveries_order_time` on `deliveries (order_time DESC)`
- `idx_deliveries_traffic_weather` on `deliveries (traffic_level, weather_condition)`
- `idx_deliveries_restaurant_time` on `deliveries (restaurant_id, order_time DESC)`
- `idx_deliveries_split_tag` on `deliveries (split_tag)`
- `idx_predictions_created_at` on `predictions (created_at DESC)`
- `idx_predictions_model_version` on `predictions (model_version_id)`
- `idx_predictions_traffic_vehicle` on `predictions (traffic_level, vehicle_type)`
- `idx_predictions_delivery_id` on `predictions (delivery_id)`

## Real PostgreSQL 17.12 `EXPLAIN (ANALYZE, BUFFERS)` Results
Measured directly on PostgreSQL 17.12 against `25,000` rows in `deliveries` via `python database/benchmark_indexes.py` (with buffer warm-up before each measurement; full raw plans stored in `database/explain_analyze_results.json` and `database/explain_analyze_report.txt`).

| Query | Before Indexing (ms) | After Indexing (ms) | Speedup | Plan Change |
|---|---:|---:|---:|---|
| **Q1**: Recent High-Traffic Rain Deliveries | `3.385` | `0.161` | **21.02x** | `Seq Scan + Top-N Sort` (`481` buffers) → `Index Scan (idx_deliveries_order_time)` (`23` buffers) |
| **Q2**: Restaurant Recent Order Timeline | `2.863` | `0.035` | **81.80x** | `Seq Scan + Top-N Sort` (`481` buffers) → `Index Scan (idx_deliveries_restaurant_time)` (`20` buffers) |
| **Q3**: Latest 50 Deliveries Chronological Feed | `11.672` | `0.032` | **364.75x** | `Seq Scan + Top-N Sort` (`481` buffers) → `Index Scan (idx_deliveries_order_time)` (`3` buffers) |
| **Q4**: Held-Out Test Split Average Duration | `5.953` | `0.872` | **6.83x** | `Seq Scan` (`481` buffers) → `Bitmap Index/Heap Scan (idx_deliveries_split_tag)` (`78` buffers) |

### Key Takeaway
Eliminating full-table sequential scans (`481` shared buffer page reads) and in-memory sorts reduced I/O pages by **84%–99%** and cut chronological feed latency from `11.672 ms` down to `0.032 ms`.
