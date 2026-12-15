"""Shared pytest fixtures for isolated API and database integration tests."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.database.session import Base, get_db, get_engine, get_session_factory
from backend.app.main import create_app
from backend.app.models.db_models import Delivery, ModelVersion
from backend.ml.predict import DeliveryPredictor

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def test_db_session(tmp_path: Path):
    db_file = tmp_path / "test_delivery.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = get_engine(db_url)
    Base.metadata.create_all(bind=engine)
    SessionLocal = get_session_factory(db_url)
    session = SessionLocal()
    try:
        mv = ModelVersion(
            version="v1.1.0",
            model_name="Gradient Boosting Regressor",
            mae=2.1366,
            rmse=2.8812,
            r2=0.9699,
            is_active=True,
            is_synthetic=True,
        )
        session.add(mv)
        session.add(
            Delivery(
                order_id="ORD-TEST-001",
                restaurant_id="REST-001",
                courier_id="COUR-001",
                order_time=datetime(2026, 4, 1, 12, 30, 0),
                city_zone="Downtown",
                distance_km=4.5,
                traffic_level="High",
                weather_condition="Clear",
                preparation_time=15.0,
                courier_experience=3.5,
                rider_rating=4.7,
                active_orders=2,
                vehicle_type="Scooter",
                order_complexity="Medium",
                is_festival_peak=False,
                delivery_duration=35.4,
                split_tag="test",
            )
        )
        session.commit()
        yield session, db_url
    finally:
        session.close()


@pytest.fixture()
def api_client(test_db_session):
    session, db_url = test_db_session
    model_path = PROJECT_ROOT / "models" / "best_model.joblib"
    meta_path = PROJECT_ROOT / "models" / "model_metadata.json"

    app = create_app(database_url=db_url, model_path=model_path, metadata_path=meta_path)
    app.state.predictor = DeliveryPredictor(model_path, meta_path)

    SessionLocal = get_session_factory(db_url)

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
