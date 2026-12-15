"""Database ORM, filtering, and analytics query tests."""

from __future__ import annotations

from pathlib import Path

from backend.app.models.db_models import Delivery, Prediction
from backend.app.schemas.delivery import PredictionRequest
from backend.app.services.prediction_service import (
    compute_analytics_summary,
    create_prediction,
    list_deliveries,
    list_predictions,
)
from backend.ml.predict import DeliveryPredictor

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_database_prediction_and_filtering(test_db_session) -> None:
    session, _ = test_db_session
    predictor = DeliveryPredictor(
        PROJECT_ROOT / "models" / "best_model.joblib",
        PROJECT_ROOT / "models" / "model_metadata.json",
    )

    req1 = PredictionRequest(
        order_id="ORD-DB-1",
        city_zone="University",
        distance_km=3.2,
        traffic_level="Low",
        weather_condition="Clear",
        preparation_time=10.0,
        courier_experience=5.0,
        rider_rating=4.8,
        active_orders=0,
        vehicle_type="Bicycle",
        order_complexity="Low",
    )
    req2 = PredictionRequest(
        order_id="ORD-DB-2",
        city_zone="Downtown",
        distance_km=9.4,
        traffic_level="Severe",
        weather_condition="Storm",
        preparation_time=24.0,
        courier_experience=1.0,
        rider_rating=4.1,
        active_orders=3,
        vehicle_type="Car",
        order_complexity="High",
    )
    create_prediction(session, predictor, req1)
    create_prediction(session, predictor, req2)

    total, items = list_predictions(session, traffic_level="Severe")
    assert total == 1
    assert items[0].order_id == "ORD-DB-2"

    deliv_total, deliv_items = list_deliveries(session, search="Downtown")
    assert deliv_total == 1
    assert deliv_items[0].order_id == "ORD-TEST-001"

    summary = compute_analytics_summary(session)
    assert summary["database_stats"]["total_deliveries"] == 1
    assert summary["database_stats"]["total_predictions"] == 2
    assert len(summary["traffic_impact"]) == 1
    assert len(summary["duration_distribution"]) == 1


def test_schema_indexes_declared_on_models() -> None:
    delivery_idx = {idx.name for idx in Delivery.__table__.indexes}
    prediction_idx = {idx.name for idx in Prediction.__table__.indexes}
    assert {"idx_deliveries_order_time", "idx_deliveries_zone_time", "idx_deliveries_courier_time"}.issubset(
        delivery_idx
    )
    assert {"idx_predictions_created_at", "idx_predictions_traffic_vehicle"}.issubset(prediction_idx)
