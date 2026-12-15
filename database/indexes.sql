-- Performance Indexes for Delivery Time Prediction Queries

CREATE INDEX IF NOT EXISTS idx_deliveries_order_time ON deliveries (order_time DESC);
CREATE INDEX IF NOT EXISTS idx_deliveries_traffic_weather ON deliveries (traffic_level, weather_condition);
CREATE INDEX IF NOT EXISTS idx_deliveries_restaurant_time ON deliveries (restaurant_id, order_time DESC);
CREATE INDEX IF NOT EXISTS idx_deliveries_split_tag ON deliveries (split_tag);

CREATE INDEX IF NOT EXISTS idx_predictions_created_at ON predictions (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_predictions_model_version ON predictions (model_version_id);
CREATE INDEX IF NOT EXISTS idx_predictions_traffic_vehicle ON predictions (traffic_level, vehicle_type);
CREATE INDEX IF NOT EXISTS idx_predictions_delivery_id ON predictions (delivery_id);
