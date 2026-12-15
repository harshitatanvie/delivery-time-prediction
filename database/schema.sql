-- PostgreSQL Schema for Track B – Food Delivery Time Prediction
-- Design choice: One wide `deliveries` table for ML + operational queries (justified in README.md),
-- plus `model_versions` and `predictions`, a range-partitioned 500k history table, and a live serving materialized view.

CREATE TABLE IF NOT EXISTS model_versions (
    id SERIAL PRIMARY KEY,
    version VARCHAR(50) NOT NULL UNIQUE,
    model_name VARCHAR(100) NOT NULL,
    mae DOUBLE PRECISION NOT NULL,
    rmse DOUBLE PRECISION NOT NULL,
    r2 DOUBLE PRECISION NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE,
    trained_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    metadata_json JSONB
);

CREATE TABLE IF NOT EXISTS deliveries (
    id SERIAL PRIMARY KEY,
    order_id VARCHAR(32) NOT NULL UNIQUE,
    restaurant_id VARCHAR(32) NOT NULL,
    courier_id VARCHAR(32) NOT NULL,
    order_time TIMESTAMP NOT NULL,
    city_zone VARCHAR(32) NOT NULL DEFAULT 'Midtown',
    distance_km DOUBLE PRECISION NOT NULL CHECK (distance_km > 0),
    traffic_level VARCHAR(20),
    weather_condition VARCHAR(20),
    preparation_time DOUBLE PRECISION NOT NULL CHECK (preparation_time >= 0),
    courier_experience DOUBLE PRECISION CHECK (courier_experience >= 0),
    rider_rating DOUBLE PRECISION CHECK (rider_rating >= 1.0 AND rider_rating <= 5.0),
    active_orders INTEGER NOT NULL DEFAULT 0 CHECK (active_orders >= 0),
    vehicle_type VARCHAR(20) NOT NULL,
    order_complexity VARCHAR(20) NOT NULL,
    is_festival_peak BOOLEAN NOT NULL DEFAULT FALSE,
    delivery_duration DOUBLE PRECISION CHECK (delivery_duration > 0),
    split_tag VARCHAR(24) NOT NULL DEFAULT 'live',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS predictions (
    id SERIAL PRIMARY KEY,
    delivery_id INTEGER REFERENCES deliveries(id) ON DELETE SET NULL,
    model_version_id INTEGER NOT NULL REFERENCES model_versions(id) ON DELETE RESTRICT,
    order_id VARCHAR(32),
    city_zone VARCHAR(32) NOT NULL DEFAULT 'Midtown',
    distance_km DOUBLE PRECISION NOT NULL CHECK (distance_km > 0),
    traffic_level VARCHAR(20) NOT NULL,
    weather_condition VARCHAR(20) NOT NULL,
    preparation_time DOUBLE PRECISION NOT NULL CHECK (preparation_time >= 0),
    courier_experience DOUBLE PRECISION NOT NULL CHECK (courier_experience >= 0),
    rider_rating DOUBLE PRECISION NOT NULL DEFAULT 4.5 CHECK (rider_rating >= 1.0 AND rider_rating <= 5.0),
    active_orders INTEGER NOT NULL DEFAULT 1 CHECK (active_orders >= 0),
    vehicle_type VARCHAR(20) NOT NULL,
    order_complexity VARCHAR(20) NOT NULL,
    predicted_duration DOUBLE PRECISION NOT NULL CHECK (predicted_duration > 0),
    actual_duration DOUBLE PRECISION,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- STRETCH: Monthly range-partitioned deliveries history table for time-split isolation, pruning, and archival
CREATE TABLE IF NOT EXISTS deliveries_partitioned (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    order_id VARCHAR(32) NOT NULL,
    restaurant_id VARCHAR(32) NOT NULL,
    courier_id VARCHAR(32) NOT NULL,
    order_time TIMESTAMP NOT NULL,
    city_zone VARCHAR(32) NOT NULL DEFAULT 'Midtown',
    distance_km DOUBLE PRECISION NOT NULL CHECK (distance_km > 0),
    traffic_level VARCHAR(20),
    weather_condition VARCHAR(20),
    preparation_time DOUBLE PRECISION NOT NULL CHECK (preparation_time >= 0),
    courier_experience DOUBLE PRECISION,
    rider_rating DOUBLE PRECISION,
    active_orders INTEGER NOT NULL DEFAULT 0,
    vehicle_type VARCHAR(20) NOT NULL,
    order_complexity VARCHAR(20) NOT NULL,
    is_festival_peak BOOLEAN NOT NULL DEFAULT FALSE,
    delivery_duration DOUBLE PRECISION,
    split_tag VARCHAR(24) NOT NULL DEFAULT 'history',
    PRIMARY KEY (order_id, order_time)
) PARTITION BY RANGE (order_time);

CREATE TABLE IF NOT EXISTS deliveries_p_2026_01 PARTITION OF deliveries_partitioned
    FOR VALUES FROM ('2026-01-01') TO ('2026-02-01');
CREATE TABLE IF NOT EXISTS deliveries_p_2026_02 PARTITION OF deliveries_partitioned
    FOR VALUES FROM ('2026-02-01') TO ('2026-03-01');
CREATE TABLE IF NOT EXISTS deliveries_p_2026_03 PARTITION OF deliveries_partitioned
    FOR VALUES FROM ('2026-03-01') TO ('2026-04-01');
CREATE TABLE IF NOT EXISTS deliveries_p_2026_04 PARTITION OF deliveries_partitioned
    FOR VALUES FROM ('2026-04-01') TO ('2026-05-01');
CREATE TABLE IF NOT EXISTS deliveries_p_2026_05 PARTITION OF deliveries_partitioned
    FOR VALUES FROM ('2026-05-01') TO ('2026-06-01');
CREATE TABLE IF NOT EXISTS deliveries_p_2026_06 PARTITION OF deliveries_partitioned
    FOR VALUES FROM ('2026-06-01') TO ('2026-07-01');
CREATE TABLE IF NOT EXISTS deliveries_p_2026_07_festival PARTITION OF deliveries_partitioned
    FOR VALUES FROM ('2026-07-01') TO ('2026-08-01');
CREATE TABLE IF NOT EXISTS deliveries_p_default PARTITION OF deliveries_partitioned DEFAULT;

-- STRETCH: Materialized view for low-latency live zone feature serving (freshness vs read latency trade-off)
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_live_zone_stats AS
SELECT
    city_zone,
    COUNT(*) AS total_orders,
    ROUND(AVG(preparation_time)::numeric, 2) AS avg_prep_minutes,
    ROUND(AVG(delivery_duration)::numeric, 2) AS avg_duration_minutes,
    ROUND(AVG(active_orders)::numeric, 2) AS avg_rider_active_orders
FROM deliveries
GROUP BY city_zone;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_live_zone_stats_zone ON mv_live_zone_stats (city_zone);
