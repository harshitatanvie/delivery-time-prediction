"""Business logic for delivery predictions, DB queries, and analytics."""

from __future__ import annotations

from typing import Any

from sqlalchemy import case, desc, func, or_, select
from sqlalchemy.orm import Session

from backend.app.models.db_models import Delivery, ModelVersion, Prediction
from backend.app.schemas.delivery import PredictionRequest
from backend.ml.predict import DeliveryPredictor


def ensure_active_model_version(db: Session, predictor: DeliveryPredictor) -> ModelVersion:
    """Return the active ModelVersion row, syncing from metadata if needed."""
    version = predictor.model_version
    existing = db.scalar(select(ModelVersion).where(ModelVersion.version == version))
    if existing is not None:
        return existing

    best = predictor.metadata.get("best_model", {})
    test_metrics = best.get("test_metrics") or best.get("val_metrics") or {}
    row = ModelVersion(
        version=version,
        model_name=str(best.get("model_name", predictor.best_model_name)),
        mae=float(test_metrics.get("mae", 0.0)),
        rmse=float(test_metrics.get("rmse", 0.0)),
        r2=float(test_metrics.get("r2", 0.0)),
        is_active=True,
        is_synthetic=bool(predictor.metadata.get("is_synthetic_data", True)),
        metadata_json=predictor.metadata,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def create_prediction(
    db: Session,
    predictor: DeliveryPredictor,
    payload: PredictionRequest,
) -> tuple[Prediction, ModelVersion]:
    """Run ML inference and persist the prediction record."""
    model_row = ensure_active_model_version(db, predictor)

    feature_dict = payload.model_dump()
    if feature_dict.get("order_time") is not None:
        feature_dict["order_time"] = feature_dict["order_time"].isoformat()

    predicted_minutes = predictor.predict_one(feature_dict)

    delivery_id = None
    actual_duration = None
    if payload.order_id:
        linked_delivery = db.scalar(select(Delivery).where(Delivery.order_id == payload.order_id))
        if linked_delivery is not None:
            delivery_id = linked_delivery.id
            actual_duration = linked_delivery.delivery_duration

    record = Prediction(
        delivery_id=delivery_id,
        model_version_id=model_row.id,
        order_id=payload.order_id,
        city_zone=payload.city_zone,
        distance_km=payload.distance_km,
        traffic_level=payload.traffic_level,
        weather_condition=payload.weather_condition,
        preparation_time=payload.preparation_time,
        courier_experience=payload.courier_experience,
        rider_rating=payload.rider_rating,
        active_orders=payload.active_orders,
        vehicle_type=payload.vehicle_type,
        order_complexity=payload.order_complexity,
        predicted_duration=predicted_minutes,
        actual_duration=actual_duration,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record, model_row


def list_predictions(
    db: Session,
    limit: int = 50,
    offset: int = 0,
    traffic_level: str | None = None,
    weather_condition: str | None = None,
    vehicle_type: str | None = None,
    order_complexity: str | None = None,
    search: str | None = None,
) -> tuple[int, list[Prediction]]:
    """Query historical predictions with optional search and filtering."""
    filters = []
    if traffic_level:
        filters.append(Prediction.traffic_level == traffic_level)
    if weather_condition:
        filters.append(Prediction.weather_condition == weather_condition)
    if vehicle_type:
        filters.append(Prediction.vehicle_type == vehicle_type)
    if order_complexity:
        filters.append(Prediction.order_complexity == order_complexity)
    if search:
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                Prediction.order_id.ilike(term),
                Prediction.city_zone.ilike(term),
                Prediction.traffic_level.ilike(term),
                Prediction.weather_condition.ilike(term),
                Prediction.vehicle_type.ilike(term),
            )
        )

    count_stmt = select(func.count(Prediction.id)).where(*filters)
    total = int(db.scalar(count_stmt) or 0)

    items_stmt = (
        select(Prediction)
        .where(*filters)
        .order_by(desc(Prediction.created_at), desc(Prediction.id))
        .limit(limit)
        .offset(offset)
    )
    items = list(db.scalars(items_stmt).all())
    return total, items


def list_deliveries(
    db: Session,
    limit: int = 50,
    offset: int = 0,
    traffic_level: str | None = None,
    weather_condition: str | None = None,
    vehicle_type: str | None = None,
    city_zone: str | None = None,
    split_tag: str | None = None,
    search: str | None = None,
) -> tuple[int, list[Delivery]]:
    """Query historical delivery records using indexed columns."""
    filters = []
    if traffic_level:
        filters.append(Delivery.traffic_level == traffic_level)
    if weather_condition:
        filters.append(Delivery.weather_condition == weather_condition)
    if vehicle_type:
        filters.append(Delivery.vehicle_type == vehicle_type)
    if city_zone:
        filters.append(Delivery.city_zone == city_zone)
    if split_tag:
        filters.append(Delivery.split_tag == split_tag)
    if search:
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                Delivery.order_id.ilike(term),
                Delivery.restaurant_id.ilike(term),
                Delivery.courier_id.ilike(term),
                Delivery.city_zone.ilike(term),
            )
        )

    total = int(db.scalar(select(func.count(Delivery.id)).where(*filters)) or 0)
    stmt = (
        select(Delivery)
        .where(*filters)
        .order_by(desc(Delivery.order_time), desc(Delivery.id))
        .limit(limit)
        .offset(offset)
    )
    items = list(db.scalars(stmt).all())
    return total, items


def compute_analytics_summary(db: Session) -> dict[str, Any]:
    """Compute live database statistics, traffic impact, and duration histogram."""
    total_deliveries = int(db.scalar(select(func.count(Delivery.id))) or 0)
    avg_actual_duration = db.scalar(select(func.avg(Delivery.delivery_duration)))

    total_predictions = int(db.scalar(select(func.count(Prediction.id))) or 0)
    avg_predicted_duration = db.scalar(select(func.avg(Prediction.predicted_duration)))
    min_predicted = db.scalar(select(func.min(Prediction.predicted_duration)))
    max_predicted = db.scalar(select(func.max(Prediction.predicted_duration)))

    traffic_rows = db.execute(
        select(
            Delivery.traffic_level,
            func.count(Delivery.id).label("count"),
            func.avg(Delivery.delivery_duration).label("avg_duration"),
            func.avg(Delivery.distance_km).label("avg_distance"),
        )
        .where(Delivery.traffic_level.is_not(None), Delivery.delivery_duration.is_not(None))
        .group_by(Delivery.traffic_level)
    ).all()

    order_map = {"Low": 0, "Medium": 1, "High": 2, "Severe": 3}
    traffic_impact = sorted(
        [
            {
                "traffic_level": row.traffic_level,
                "count": int(row.count),
                "avg_duration": round(float(row.avg_duration), 2),
                "avg_distance": round(float(row.avg_distance), 2),
            }
            for row in traffic_rows
        ],
        key=lambda item: order_map.get(item["traffic_level"], 99),
    )

    bucket_expr = case(
        (Delivery.delivery_duration < 20, "0-20 min"),
        (Delivery.delivery_duration < 30, "20-30 min"),
        (Delivery.delivery_duration < 40, "30-40 min"),
        (Delivery.delivery_duration < 50, "40-50 min"),
        (Delivery.delivery_duration < 65, "50-65 min"),
        else_="65+ min",
    ).label("bucket")

    dist_rows = db.execute(
        select(bucket_expr, func.count(Delivery.id).label("count"))
        .where(Delivery.delivery_duration.is_not(None))
        .group_by(bucket_expr)
    ).all()

    bucket_order = {
        "0-20 min": 0,
        "20-30 min": 1,
        "30-40 min": 2,
        "40-50 min": 3,
        "50-65 min": 4,
        "65+ min": 5,
    }
    duration_distribution = sorted(
        [{"bucket": row.bucket, "count": int(row.count)} for row in dist_rows],
        key=lambda item: bucket_order.get(item["bucket"], 99),
    )

    return {
        "database_stats": {
            "total_deliveries": total_deliveries,
            "avg_actual_duration": round(float(avg_actual_duration), 2) if avg_actual_duration is not None else None,
            "total_predictions": total_predictions,
            "avg_predicted_duration": round(float(avg_predicted_duration), 2) if avg_predicted_duration is not None else None,
            "min_predicted_duration": round(float(min_predicted), 2) if min_predicted is not None else None,
            "max_predicted_duration": round(float(max_predicted), 2) if max_predicted is not None else None,
        },
        "traffic_impact": traffic_impact,
        "duration_distribution": duration_distribution,
    }
