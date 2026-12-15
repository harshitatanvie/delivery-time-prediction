-- Non-breaking Data-Layer Evolution Migration (Kickoff Requirement)
-- Adds `priority_tier` field and a targeted partial index without rewriting existing tables or API queries.

ALTER TABLE deliveries
    ADD COLUMN IF NOT EXISTS priority_tier VARCHAR(16) NOT NULL DEFAULT 'standard';

ALTER TABLE predictions
    ADD COLUMN IF NOT EXISTS priority_tier VARCHAR(16) NOT NULL DEFAULT 'standard';

CREATE INDEX IF NOT EXISTS idx_deliveries_express_zone
    ON deliveries (city_zone, order_time DESC)
    WHERE priority_tier = 'express';
