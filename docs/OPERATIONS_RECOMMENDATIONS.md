# Operations Team Recommendations: Reducing Late Deliveries

Based on feature importances, error slices, and festival-shift evaluation from our 500,000-order history and Gradient Boosting model (`MAE = 2.14 min` normal / `3.92 min` festival shift):

## 1. Cap Concurrent Rider Batching at 2 Active Orders During Rush Hours
- **Evidence**: `active_orders` and `active_orders_penalty` directly drive nonlinear route detour delays (~3.4 min per order, accelerating above 2 orders).
- **Action**: Enforce a soft dispatch cap of `active_orders <= 2` during peak windows (`12:00–14:00` and `18:00–21:00`), or restrict 3-order stacking strictly to same-zone orders on `Motorcycle` / `Scooter`.

## 2. Protect Long-Distance Orders from Bicycle Assignment
- **Evidence**: Orders > 6 km assigned to `Bicycle` incur steep speed and fatigue penalties compared to `Scooter` (`24 km/h`) and `Motorcycle` (`31 km/h`).
- **Action**: Automatically filter out `Bicycle` couriers for `distance_km > 5.0` km unless traffic is `Severe` inside dense `Downtown` micro-zones (< 2.5 km).

## 3. Add Explicit Kitchen & Traffic Buffers During Festival Peaks
- **Evidence**: On the festival-season shifted slice (`test_festival_shift.csv`), model MAE rose from `2.14 min` to `3.92 min` with a **`-3.04 min` systematic under-prediction bias** caused by unmodeled kitchen handoff queues and sustained congestion.
- **Action**: Activate a dynamic `+3` to `+5 min` festival-mode ETA buffer whenever `is_festival_peak = true` or rolling 1-hour zone prep (`zone_prev1h_avg_prep` from `database/sql_features.sql`) exceeds baseline by >20%, and retrain weekly on recent festival observations.

## 4. Prioritize Weather & Telemetry Completeness at Dispatch
- **Evidence**: Error analysis on the sealed test set showed the highest MAE slices were **missing traffic telemetry** (`4.77 min` MAE) and **Storm weather** (`3.76 min` MAE), vs `2.01 min` MAE in Clear/Medium conditions.
- **Action**: Require fallback traffic/weather feeds from zone-level materialized views (`mv_live_zone_stats`) when rider telemetry drops, and widen promised customer ETA intervals by `+4 min` during `Storm` alerts to cut cancellation complaints.

## 5. Pre-Position Riders in High-Congestion Zones (`Downtown` & `TechPark`)
- **Evidence**: `Downtown` has both the highest zone congestion multiplier (`1.14x`) and the highest zone MAE (`2.25 min`, `-0.32 min` under-prediction bias).
- **Action**: Monitor the partial index alert feed (`idx_deliveries_high_traffic_partial`) in real time and offer surge incentives to shift idle `Suburbs` scooters into `Downtown` 30 minutes before lunch and dinner peaks.
