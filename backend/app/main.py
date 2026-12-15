"""FastAPI application entrypoint with lifespan model loading, auto-seed, and SPA serving."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.config import PROJECT_ROOT, get_settings
from backend.app.database.session import Base, get_engine, get_session_factory
from backend.app.models.db_models import Delivery, ModelVersion, Prediction
from backend.app.routes.api import router
from backend.app.services.prediction_service import ensure_active_model_version
from backend.ml.predict import DeliveryPredictor

logger = logging.getLogger(__name__)


def _seed_cloud_demo_rows(db_url: str, predictor: DeliveryPredictor, max_rows: int = 8000) -> None:
    """Populate an empty cloud PostgreSQL database from processed CSVs for immediate UI demos."""
    SessionLocal = get_session_factory(db_url)
    session = SessionLocal()
    try:
        model_row = ensure_active_model_version(session, predictor)
        if session.query(Delivery).count() > 0:
            return

        processed_dir = PROJECT_ROOT / "data" / "processed"
        frames = []
        for split_tag, fname in [("test", "test.csv"), ("val", "val.csv"), ("festival_shift", "test_festival_shift.csv")]:
            fpath = processed_dir / fname
            if fpath.exists():
                part = pd.read_csv(fpath)
                part["split_tag"] = split_tag
                frames.append(part)

        if not frames:
            return

        df = pd.concat(frames, ignore_index=True).tail(max_rows)
        records = []
        for row in df.to_dict(orient="records"):
            records.append(
                {
                    "order_id": str(row["order_id"]),
                    "restaurant_id": str(row["restaurant_id"]),
                    "courier_id": str(row["courier_id"]),
                    "order_time": pd.to_datetime(row["order_time"]).to_pydatetime(),
                    "city_zone": str(row.get("city_zone", "Midtown")),
                    "distance_km": float(row["distance_km"]),
                    "traffic_level": None if pd.isna(row["traffic_level"]) else str(row["traffic_level"]),
                    "weather_condition": None if pd.isna(row["weather_condition"]) else str(row["weather_condition"]),
                    "preparation_time": float(row["preparation_time"]),
                    "courier_experience": None if pd.isna(row["courier_experience"]) else float(row["courier_experience"]),
                    "rider_rating": None if pd.isna(row.get("rider_rating")) else float(row["rider_rating"]),
                    "active_orders": 0 if pd.isna(row.get("active_orders")) else int(row["active_orders"]),
                    "vehicle_type": str(row["vehicle_type"]),
                    "order_complexity": str(row["order_complexity"]),
                    "is_festival_peak": bool(row.get("is_festival_peak", False)),
                    "delivery_duration": float(row["delivery_duration"]),
                    "split_tag": str(row["split_tag"]),
                }
            )
        session.bulk_insert_mappings(Delivery, records)
        session.commit()

        if session.query(Prediction).count() == 0:
            sample_deliveries = (
                session.query(Delivery)
                .filter(
                    Delivery.traffic_level.is_not(None),
                    Delivery.weather_condition.is_not(None),
                    Delivery.courier_experience.is_not(None),
                    Delivery.rider_rating.is_not(None),
                )
                .order_by(Delivery.order_time.desc())
                .limit(20)
                .all()
            )
            for d in sample_deliveries:
                pred_val = predictor.predict_one(
                    {
                        "order_time": d.order_time.isoformat(),
                        "city_zone": d.city_zone,
                        "distance_km": d.distance_km,
                        "traffic_level": d.traffic_level,
                        "weather_condition": d.weather_condition,
                        "preparation_time": d.preparation_time,
                        "courier_experience": d.courier_experience,
                        "rider_rating": d.rider_rating,
                        "active_orders": d.active_orders,
                        "vehicle_type": d.vehicle_type,
                        "order_complexity": d.order_complexity,
                    }
                )
                session.add(
                    Prediction(
                        delivery_id=d.id,
                        model_version_id=model_row.id,
                        order_id=d.order_id,
                        city_zone=d.city_zone,
                        distance_km=d.distance_km,
                        traffic_level=d.traffic_level or "Medium",
                        weather_condition=d.weather_condition or "Clear",
                        preparation_time=d.preparation_time,
                        courier_experience=d.courier_experience or 2.0,
                        rider_rating=d.rider_rating or 4.5,
                        active_orders=d.active_orders,
                        vehicle_type=d.vehicle_type,
                        order_complexity=d.order_complexity,
                        predicted_duration=pred_val,
                        actual_duration=d.delivery_duration,
                    )
                )
            session.commit()
        logger.info("Auto-seeded %d delivery rows for cloud dashboard.", len(records))
    except Exception:
        logger.exception("Auto-seed skipped due to error.")
    finally:
        session.close()


def create_app(
    database_url: str | None = None,
    model_path: Path | None = None,
    metadata_path: Path | None = None,
    auto_seed: bool | None = None,
) -> FastAPI:
    settings = get_settings()
    resolved_db_url = database_url or settings.normalized_database_url
    should_auto_seed = (database_url is None and settings.auto_seed_on_empty_db) if auto_seed is None else auto_seed

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = get_engine(resolved_db_url)
        Base.metadata.create_all(bind=engine)

        resolved_model = Path(model_path or settings.model_path)
        resolved_meta = Path(metadata_path or settings.model_metadata_path)
        if resolved_model.exists():
            app.state.predictor = DeliveryPredictor(resolved_model, resolved_meta)
            logger.info("Loaded ML model %s from %s", app.state.predictor.best_model_name, resolved_model)
            if should_auto_seed:
                _seed_cloud_demo_rows(resolved_db_url, app.state.predictor)
        else:
            app.state.predictor = None
            logger.warning("ML model not found at %s", resolved_model)

        yield

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Classical ML delivery time prediction API backed by PostgreSQL. "
            "Trained on a reproducible synthetic dataset for Track B."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "path": request.url.path},
        )

    app.include_router(router)

    dist_dir = PROJECT_ROOT / "frontend" / "dist"
    assets_dir = dist_dir / "assets"
    if dist_dir.exists() and assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="frontend-assets")

        @app.get("/", include_in_schema=False)
        def serve_spa_root():
            return FileResponse(dist_dir / "index.html")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa_fallback(full_path: str):
            reserved = {"health", "version", "predict", "predictions", "metrics", "deliveries", "docs", "redoc", "openapi.json"}
            if full_path.split("/")[0] in reserved:
                raise HTTPException(status_code=404, detail="Not found")
            candidate = dist_dir / full_path
            if candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(dist_dir / "index.html")

    return app


app = create_app()
