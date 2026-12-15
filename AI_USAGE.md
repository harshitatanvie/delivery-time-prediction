# AI Usage Log (`AI_USAGE.md`)

## AI Tools & Agents Used
- **Antigravity AI Coding Agent (Gemini)**: Used for system architecture planning, scaffolding FastAPI/PostgreSQL/React modules, writing data generation and ML training scripts, generating test suites, and executing local verification commands.

## 3 Places Where the AI Agent Was Wrong & How We Caught and Fixed It

1. **Missing Track B Schema Columns, 500k History Scale, and SQL Window Features in First Pass**
   - **What went wrong**: In the initial build, the synthetic dataset generator produced `25,000` rows without `rider_rating`, `active_orders`, or `city_zone`, omitted a naive baseline and festival-season shift slice, and performed feature engineering only in Python rather than including SQL window functions and monthly range partitioning.
   - **How it was caught**: Reviewing the official Track B rubric PDF (`Page 1–2`) against the generated schema and `model_metadata.json` immediately exposed the missing columns, scale gap (`25k` vs `500k`), and missing SQL window queries.
   - **Fix**: Rewrote `data/generate_data.py` with vectorized NumPy generation for `500,000` history rows + `5,000` festival-shift rows, added `city_zone`, `rider_rating`, and `active_orders`, added `DummyRegressor` naive baseline + shift evaluation to `backend/ml/train.py`, created `database/sql_features.sql` (`ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING` and `1 hour` `RANGE` windows), and implemented monthly range partitioning on `deliveries_partitioned`.

2. **XGBoost Import Failure & Windows Rollup Native Binary Assumption**
   - **What went wrong**: `backend/ml/train.py` initially caught only `ImportError` when importing `xgboost`, causing training to crash when Windows Application Control blocked loading unsigned `xgboost.dll` (`XGBoostError` / `WinError 4551`). Similarly, the initial Vite + Tailwind v4 setup relied on native `.node` addons (`@rollup/rollup-win32-x64-msvc`), causing `npm run build` to fail with `ERR_DLOPEN_FAILED`.
   - **How it was caught**: Executing `python backend/ml/train.py` and `npm run build` directly on the target machine immediately surfaced both Windows Application Control errors.
   - **Fix**: Updated `train.py` to catch `Exception` around `XGBRegressor` import so it degrades gracefully to Scikit-learn models when `xgboost.dll` is blocked, and configured `frontend/package.json` with `"rollup": "npm:@rollup/wasm-node@*"` and Tailwind CSS v3 so Vite builds cleanly without native `.node` binaries.

3. **PostgreSQL Daemon Lifecycle & Query Plan Assumption on Indexes**
   - **What went wrong**: Initial `pg_ctl start` inside a single shell command exited when the Windows command job object closed, causing subsequent `init_db.py` calls to get `Connection refused`. Separately, we initially added indexes (`idx_deliveries_split_tag`, `idx_deliveries_order_time_brin`) assuming PostgreSQL's planner would always choose each named index.
   - **How it was caught**: Running `pg_ctl status` revealed no server was running across separate commands, and inspecting `EXPLAIN (ANALYZE, BUFFERS)` output in `database/explain_analyze_results.json` showed PostgreSQL chose `idx_deliveries_order_time` (B-tree) over BRIN/zone indexes for `Limit` and 7-day queries.
   - **Fix**: Managed PostgreSQL cleanly as a persistent daemon during verification and documented the **actual** query plans selected by PostgreSQL 17.12 rather than claiming unverified index usage.
