-- Non-Leaking SQL Window Feature Engineering (Track B Core Requirement)
-- All windows look strictly at PRIOR rows (`1 PRECEDING` or `1 second PRECEDING`),
-- guaranteeing zero current-row or future-row data leakage.

SELECT
    order_id,
    courier_id,
    city_zone,
    order_time,
    delivery_duration,
    -- Rider's rolling average delivery duration over their previous 20 completed orders
    ROUND(
        AVG(delivery_duration) OVER (
            PARTITION BY courier_id
            ORDER BY order_time, id
            ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING
        )::numeric,
        2
    ) AS rider_prev20_avg_duration,
    -- Rider's cumulative completed order count prior to this dispatch
    COUNT(*) OVER (
        PARTITION BY courier_id
        ORDER BY order_time, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
    ) AS rider_prev_order_count,
    -- Zone's average kitchen preparation time over the previous 1-hour window (excluding current timestamp)
    ROUND(
        AVG(preparation_time) OVER (
            PARTITION BY city_zone
            ORDER BY order_time
            RANGE BETWEEN INTERVAL '1 hour' PRECEDING AND INTERVAL '1 second' PRECEDING
        )::numeric,
        2
    ) AS zone_prev1h_avg_prep
FROM deliveries
ORDER BY order_time, id;
