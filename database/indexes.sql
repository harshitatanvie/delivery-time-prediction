-- Purpose-Built Performance Indexes (every index corresponds to an API or analytical query)

-- 1. Chronological feed & dashboard pagination (GET /deliveries, Q1)
CREATE INDEX IF NOT EXISTS idx_deliveries_order_time ON deliveries (order_time DESC);

-- 2. Zone + chronological lookups and 1-hour zone window features (Q2)
CREATE INDEX IF NOT EXISTS idx_deliveries_zone_time ON deliveries (city_zone, order_time DESC);

-- 3. Rider/courier history lookups and 20-order rider window features (Q3)
CREATE INDEX IF NOT EXISTS idx_deliveries_courier_time ON deliveries (courier_id, order_time DESC);

-- 4. Partial index targeting congested deliveries for operations delay monitoring (Q4)
CREATE INDEX IF NOT EXISTS idx_deliveries_high_traffic_partial
    ON deliveries (order_time DESC)
    WHERE traffic_level IN ('High', 'Severe');

-- 5. Lightweight BRIN index for large time-range aggregations over chronologically inserted 500k rows (Q5)
CREATE INDEX IF NOT EXISTS idx_deliveries_order_time_brin
    ON deliveries USING BRIN (order_time) WITH (pages_per_range = 64);

-- 6. Prediction history table indexes (GET /predictions with search/filters)
CREATE INDEX IF NOT EXISTS idx_predictions_created_at ON predictions (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_predictions_traffic_vehicle ON predictions (traffic_level, vehicle_type);
