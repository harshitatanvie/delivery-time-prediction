"""FastAPI routes for health, version, prediction, history, metrics, and deliveries."""

from __future__ import annotations

import os
import subprocess
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.config import Settings, get_settings
from backend.app.database.session import get_db
from backend.app.schemas.delivery import (
    DeliveryListResponse,
    HealthResponse,
    MetricsResponse,
    PredictionListResponse,
    PredictionRequest,
    PredictionResponse,
    VersionResponse,
)
from backend.app.services.prediction_service import (
    compute_analytics_summary,
    create_prediction,
    list_deliveries,
    list_predictions,
)
from backend.ml.predict import DeliveryPredictor

router = APIRouter()
PROJECT_ROOT = Path(__file__).resolve().parents[3]


@lru_cache
def _resolve_commit_sha() -> str:
    env_sha = os.getenv("GIT_COMMIT_SHA") or os.getenv("RENDER_GIT_COMMIT")
    if env_sha:
        return env_sha[:12]
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=PROJECT_ROOT,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out or "unknown"
    except Exception:
        return "unknown"


def get_predictor(request: Request) -> DeliveryPredictor:
    predictor = getattr(request.app.state, "predictor", None)
    if predictor is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Prediction model is not loaded. Run ML training first.",
        )
    return predictor


@router.get("/health", response_model=HealthResponse, tags=["System"])
def health_check(request: Request, db: Session = Depends(get_db)) -> HealthResponse:
    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "disconnected"

    predictor = getattr(request.app.state, "predictor", None)
    model_loaded = predictor is not None
    overall_status = "ok" if (db_status == "connected" and model_loaded) else "degraded"
    return HealthResponse(
        status=overall_status,
        database=db_status,
        model_loaded=model_loaded,
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/version", response_model=VersionResponse, tags=["System"])
def get_version(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> VersionResponse:
    predictor = getattr(request.app.state, "predictor", None)
    return VersionResponse(
        app_name=settings.app_name,
        app_version=settings.app_version,
        commit_sha=_resolve_commit_sha(),
        model_version=predictor.model_version if predictor else "unloaded",
        best_model=predictor.best_model_name if predictor else "unloaded",
        is_synthetic_data=bool(predictor.metadata.get("is_synthetic_data", True)) if predictor else True,
    )


@router.post("/predict", response_model=PredictionResponse, status_code=status.HTTP_201_CREATED, tags=["Predictions"])
def predict_delivery_time(
    payload: PredictionRequest,
    db: Session = Depends(get_db),
    predictor: DeliveryPredictor = Depends(get_predictor),
) -> PredictionResponse:
    record, model_row = create_prediction(db=db, predictor=predictor, payload=payload)
    return PredictionResponse(
        id=record.id,
        order_id=record.order_id,
        predicted_duration=record.predicted_duration,
        unit="minutes",
        model_version=model_row.version,
        model_name=model_row.model_name,
        created_at=record.created_at,
    )


@router.get("/predictions", response_model=PredictionListResponse, tags=["Predictions"])
def get_predictions(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    traffic_level: str | None = Query(default=None),
    weather_condition: str | None = Query(default=None),
    vehicle_type: str | None = Query(default=None),
    order_complexity: str | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> PredictionListResponse:
    total, items = list_predictions(
        db=db,
        limit=limit,
        offset=offset,
        traffic_level=traffic_level,
        weather_condition=weather_condition,
        vehicle_type=vehicle_type,
        order_complexity=order_complexity,
        search=search,
    )
    return PredictionListResponse(total=total, limit=limit, offset=offset, items=items)


@router.get("/metrics", response_model=MetricsResponse, tags=["Analytics"])
def get_metrics(
    db: Session = Depends(get_db),
    predictor: DeliveryPredictor = Depends(get_predictor),
) -> MetricsResponse:
    meta = predictor.metadata
    analytics = compute_analytics_summary(db)
    return MetricsResponse(
        model_version=predictor.model_version,
        naive_baseline=meta.get("naive_baseline", {}),
        best_model=meta.get("best_model", {}),
        festival_shift_evaluation=meta.get("festival_shift_evaluation", {}),
        error_analysis=meta.get("error_analysis", {}),
        model_comparison=meta.get("model_comparison", []),
        feature_importances=meta.get("feature_importances", []),
        actual_vs_predicted_sample=meta.get("actual_vs_predicted_sample", []),
        database_stats=analytics["database_stats"],
        traffic_impact=analytics["traffic_impact"],
        duration_distribution=analytics["duration_distribution"],
        is_synthetic_data=bool(meta.get("is_synthetic_data", True)),
    )


@router.get("/deliveries", response_model=DeliveryListResponse, tags=["Deliveries"])
def get_deliveries(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    traffic_level: str | None = Query(default=None),
    weather_condition: str | None = Query(default=None),
    vehicle_type: str | None = Query(default=None),
    city_zone: str | None = Query(default=None),
    split_tag: str | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> DeliveryListResponse:
    total, items = list_deliveries(
        db=db,
        limit=limit,
        offset=offset,
        traffic_level=traffic_level,
        weather_condition=weather_condition,
        vehicle_type=vehicle_type,
        city_zone=city_zone,
        split_tag=split_tag,
        search=search,
    )
    return DeliveryListResponse(total=total, limit=limit, offset=offset, items=items)
