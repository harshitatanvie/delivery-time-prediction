-- PostgreSQL Schema for AI-Based Delivery Time Prediction System
-- Includes tables: model_versions, deliveries, predictions, plus analytical indexes.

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
    distance_km DOUBLE PRECISION NOT NULL CHECK (distance_km > 0),
    traffic_level VARCHAR(20),
    weather_condition VARCHAR(20),
    preparation_time DOUBLE PRECISION NOT NULL CHECK (preparation_time >= 0),
    courier_experience DOUBLE PRECISION CHECK (courier_experience >= 0),
    vehicle_type VARCHAR(20) NOT NULL,
    order_complexity VARCHAR(20) NOT NULL,
    delivery_duration DOUBLE PRECISION CHECK (delivery_duration > 0),
    split_tag VARCHAR(16) NOT NULL DEFAULT 'live',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS predictions (
    id SERIAL PRIMARY KEY,
    delivery_id INTEGER REFERENCES deliveries(id) ON DELETE SET NULL,
    model_version_id INTEGER NOT NULL REFERENCES model_versions(id) ON DELETE RESTRICT,
    order_id VARCHAR(32),
    distance_km DOUBLE PRECISION NOT NULL CHECK (distance_km > 0),
    traffic_level VARCHAR(20) NOT NULL,
    weather_condition VARCHAR(20) NOT NULL,
    preparation_time DOUBLE PRECISION NOT NULL CHECK (preparation_time >= 0),
    courier_experience DOUBLE PRECISION NOT NULL CHECK (courier_experience >= 0),
    vehicle_type VARCHAR(20) NOT NULL,
    order_complexity VARCHAR(20) NOT NULL,
    predicted_duration DOUBLE PRECISION NOT NULL CHECK (predicted_duration > 0),
    actual_duration DOUBLE PRECISION,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes for frequent filtering, sorting, and join paths
CREATE INDEX IF NOT EXISTS idx_deliveries_order_time ON deliveries (order_time DESC);
CREATE INDEX IF NOT EXISTS idx_deliveries_traffic_weather ON deliveries (traffic_level, weather_condition);
CREATE INDEX IF NOT EXISTS idx_deliveries_restaurant_time ON deliveries (restaurant_id, order_time DESC);
CREATE INDEX IF NOT EXISTS idx_deliveries_split_tag ON deliveries (split_tag);

CREATE INDEX IF NOT EXISTS idx_predictions_created_at ON predictions (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_predictions_model_version ON predictions (model_version_id);
CREATE INDEX IF NOT EXISTS idx_predictions_traffic_vehicle ON predictions (traffic_level, vehicle_type);
CREATE INDEX IF NOT EXISTS idx_predictions_delivery_id ON predictions (delivery_id);
