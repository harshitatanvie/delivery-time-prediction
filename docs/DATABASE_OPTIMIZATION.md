# Database Optimization, Partitioning & SQL Features

## 1. Storage Choice & Schema Rationale (`database/schema.sql`)
- **Choice**: **PostgreSQL 17** relational store.
- **Why one wide `deliveries` table**: ML feature extraction, operational feeds, and SQL window aggregations require scanning ordered rows across rider (`courier_id`), zone (`city_zone`), and time (`order_time`). A single wide table eliminates multi-way joins on hot 500k-row reads while enforcing domain integrity with `CHECK` constraints (`distance_km > 0`, `rider_rating BETWEEN 1.0 AND 5.0`, `active_orders >= 0`) and unique `order_id`.

## 2. Non-Leaking SQL Window Feature Engineering (`database/sql_features.sql`)
Computes historical rolling aggregates strictly from prior observations:
- **Rider rolling 20-order average duration**: `ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING`
- **Rider prior order count**: `ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING`
- **Zone 1-hour average prep time**: `RANGE BETWEEN INTERVAL '1 hour' PRECEDING AND INTERVAL '1 second' PRECEDING`
Every window explicitly excludes the current row (`1 PRECEDING` / `1 second PRECEDING`), preventing current-row and future-row leakage.

## 3. Real PostgreSQL 17.12 `EXPLAIN (ANALYZE, BUFFERS)` Results (505,000 Rows)
Measured directly on PostgreSQL 17.12 against `505,000` rows in `deliveries` via `python database/benchmark_indexes.py` (raw verbatim plans in `database/explain_analyze_results.json` and `database/explain_analyze_report.txt`):

| Query | Before (ms) | After (ms) | Speedup | Actual PostgreSQL Plan Chosen |
|---|---:|---:|---:|---|
| **Q1**: Latest 50 Deliveries Chronological Feed | 162.867 | 0.037 | **4,401.81x** | `Parallel Seq Scan + Gather Merge Sort` (11,568 buffers) → `Index Scan (idx_deliveries_order_time)` (**5 buffers**) |
| **Q2**: Zone Recent Orders Timeline (`Downtown`) | 152.975 | 0.056 | **2,731.70x** | `Parallel Seq Scan + Sort` (11,568 buffers) → `Index Scan (idx_deliveries_order_time)` (**9 buffers**) |
| **Q3**: Rider Recent 20 Orders (`COUR-042`) | 160.185 | 0.039 | **4,107.31x** | `Parallel Seq Scan + Sort` (11,568 buffers) → `Index Scan (idx_deliveries_courier_time)` (**22 buffers**) |
| **Q4**: Severe/High Traffic Operations Alert Feed | 148.234 | 0.031 | **4,781.74x** | `Parallel Seq Scan + Sort` (11,571 buffers) → `Index Scan (idx_deliveries_high_traffic_partial)` (**5 buffers**) |
| **Q5**: 7-Day Time-Window Aggregation | 159.185 | 7.376 | **21.58x** | `Parallel Seq Scan` (11,496 buffers) → `Index Scan (idx_deliveries_order_time)` (**505 buffers**) |

> **Honest Planner Note**: For Q2 (`city_zone = 'Downtown'`, ~19% selectivity) and Q5 (7-day window), PostgreSQL's cost-based planner chose `idx_deliveries_order_time` (B-tree) over `idx_deliveries_zone_time` and `idx_deliveries_order_time_brin` because walking backwards on `order_time DESC` finds 50 matching `Downtown` rows in just 9 buffer reads (`0.056 ms`).

## 4. STRETCH: Monthly Range Partitioning & Pruning (`deliveries_partitioned`)
`deliveries_partitioned` is range-partitioned monthly on `order_time` (`2026-01` .. `2026-07` + `DEFAULT`).
- **Festival-Season Query (`2026-07-01` to `2026-07-16`)**: PostgreSQL pruned all 7 non-matching partitions and ran `Seq Scan on deliveries_p_2026_07_festival` in **`3.939 ms`** (`128` shared buffers).
- **Why time partitions fit Track B**: Chronological `train`/`val`/`test` splits map cleanly onto partition boundaries, and old historical months can be detached or dropped instantly via `ALTER TABLE ... DETACH PARTITION` without vacuum overhead.

## 5. STRETCH: Live Feature Serving (`mv_live_zone_stats`) & Schema Evolution
- **Materialized View**: `mv_live_zone_stats` pre-aggregates `total_orders`, `avg_prep_minutes`, `avg_duration_minutes`, and `avg_rider_active_orders` per `city_zone`.
- **Trade-off**: Sub-millisecond reads vs. staleness between `REFRESH MATERIALIZED VIEW CONCURRENTLY` cycles (unlike querying `deliveries` directly with `sql_features.sql`).
- **Non-Breaking Schema Evolution (`database/migrations/001_add_delivery_priority_tier.sql`)**: Verified adding `priority_tier` + partial index `idx_deliveries_express_zone` cleanly with zero table/query rewrites.
