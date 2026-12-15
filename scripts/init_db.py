"""Initialize PostgreSQL database schema, model version record, and synthetic deliveries."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, select, text

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.config import get_settings
from backend.app.database.session import Base, get_session_factory
from backend.app.models.db_models import Delivery, ModelVersion, Prediction
from backend.ml.predict import DeliveryPredictor


def apply_schema_sql(database_url: str, schema_path: Path) -> None:
    engine = create_engine(database_url, future=True)
    if database_url.startswith("postgresql"):
        sql = schema_path.read_text(encoding="utf-8")
        with engine.begin() as conn:
            for stmt in [s.strip() for s in sql.split(";") if s.strip()]:
                conn.execute(text(stmt))
    else:
        Base.metadata.create_all(bind=engine)


def seed_database(database_url: str | None = None, seed_sample_predictions: int = 25) -> dict[str, int]:
    settings = get_settings()
    db_url = database_url or settings.database_url
    schema_path = PROJECT_ROOT / "database" / "schema.sql"
    apply_schema_sql(db_url, schema_path)

    SessionLocal = get_session_factory(db_url)
    session = SessionLocal()

    inserted_deliveries = 0
    inserted_predictions = 0

    try:
        meta_path = Path(settings.model_metadata_path)
        model_path = Path(settings.model_path)
        if not meta_path.exists() or not model_path.exists():
            raise FileNotFoundError("Model artifacts missing. Run `python backend/ml/train.py` first.")

        metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        best = metadata["best_model"]
        test_metrics = best["test_metrics"]
        version = metadata["model_version"]

        model_row = session.scalar(select(ModelVersion).where(ModelVersion.version == version))
        if model_row is None:
            model_row = ModelVersion(
                version=version,
                model_name=best["model_name"],
                mae=float(test_metrics["mae"]),
                rmse=float(test_metrics["rmse"]),
                r2=float(test_metrics["r2"]),
                is_active=True,
                is_synthetic=True,
                metadata_json=metadata,
            )
            session.add(model_row)
            session.commit()
            session.refresh(model_row)

        existing_delivery_count = session.query(Delivery).count()
        if existing_delivery_count == 0:
            frames = []
            for split_tag in ["train", "val", "test"]:
                csv_path = PROJECT_ROOT / "data" / "processed" / f"{split_tag}.csv"
                if csv_path.exists():
                    part = pd.read_csv(csv_path)
                    part["split_tag"] = split_tag
                    frames.append(part)

            if frames:
                all_df = pd.concat(frames, ignore_index=True)
                records = []
                for row in all_df.to_dict(orient="records"):
                    records.append(
                        {
                            "order_id": str(row["order_id"]),
                            "restaurant_id": str(row["restaurant_id"]),
                            "courier_id": str(row["courier_id"]),
                            "order_time": pd.to_datetime(row["order_time"]).to_pydatetime(),
                            "distance_km": float(row["distance_km"]),
                            "traffic_level": None if pd.isna(row["traffic_level"]) else str(row["traffic_level"]),
                            "weather_condition": None if pd.isna(row["weather_condition"]) else str(row["weather_condition"]),
                            "preparation_time": float(row["preparation_time"]),
                            "courier_experience": None if pd.isna(row["courier_experience"]) else float(row["courier_experience"]),
                            "vehicle_type": str(row["vehicle_type"]),
                            "order_complexity": str(row["order_complexity"]),
                            "delivery_duration": float(row["delivery_duration"]),
                            "split_tag": str(row["split_tag"]),
                        }
                    )
                session.bulk_insert_mappings(Delivery, records)
                session.commit()
                inserted_deliveries = len(records)

        existing_pred_count = session.query(Prediction).count()
        if existing_pred_count == 0 and seed_sample_predictions > 0:
            predictor = DeliveryPredictor(model_path, meta_path)
            sample_deliveries = (
                session.query(Delivery)
                .filter(
                    Delivery.split_tag == "test",
                    Delivery.traffic_level.is_not(None),
                    Delivery.weather_condition.is_not(None),
                    Delivery.courier_experience.is_not(None),
                )
                .order_by(Delivery.order_time.desc())
                .limit(seed_sample_predictions)
                .all()
            )
            for d in sample_deliveries:
                pred_val = predictor.predict_one(
                    {
                        "order_time": d.order_time.isoformat(),
                        "distance_km": d.distance_km,
                        "traffic_level": d.traffic_level,
                        "weather_condition": d.weather_condition,
                        "preparation_time": d.preparation_time,
                        "courier_experience": d.courier_experience,
                        "vehicle_type": d.vehicle_type,
                        "order_complexity": d.order_complexity,
                    }
                )
                session.add(
                    Prediction(
                        delivery_id=d.id,
                        model_version_id=model_row.id,
                        order_id=d.order_id,
                        distance_km=d.distance_km,
                        traffic_level=d.traffic_level or "Medium",
                        weather_condition=d.weather_condition or "Clear",
                        preparation_time=d.preparation_time,
                        courier_experience=d.courier_experience or 2.0,
                        vehicle_type=d.vehicle_type,
                        order_complexity=d.order_complexity,
                        predicted_duration=pred_val,
                        actual_duration=d.delivery_duration,
                    )
                )
                inserted_predictions += 1
            session.commit()

        return {
            "total_deliveries": session.query(Delivery).count(),
            "inserted_deliveries": inserted_deliveries,
            "total_predictions": session.query(Prediction).count(),
            "inserted_predictions": inserted_predictions,
        }
    finally:
        session.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize and seed PostgreSQL database.")
    parser.add_argument("--database-url", type=str, default=None)
    parser.add_argument("--seed-predictions", type=int, default=25)
    args = parser.parse_args()

    result = seed_database(database_url=args.database_url, seed_sample_predictions=args.seed_predictions)
    print(f"Database initialized -> deliveries: {result['total_deliveries']} (+{result['inserted_deliveries']}), predictions: {result['total_predictions']} (+{result['inserted_predictions']})")


if __name__ == "__main__":
    main()
