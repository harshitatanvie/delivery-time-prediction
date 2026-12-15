"""Initialize PostgreSQL schema, bulk-load 500k synthetic history rows, partitions, and materialized view."""

from __future__ import annotations

import argparse
import io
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


def _bulk_copy_postgres(db_url: str, df: pd.DataFrame, table_name: str) -> None:
    """Use psycopg2 COPY FROM STDIN for sub-5-second loading of 500,000+ rows."""
    import psycopg2

    dsn = db_url.replace("postgresql+psycopg2://", "postgresql://")
    cols = [
        "order_id",
        "restaurant_id",
        "courier_id",
        "order_time",
        "city_zone",
        "distance_km",
        "traffic_level",
        "weather_condition",
        "preparation_time",
        "courier_experience",
        "rider_rating",
        "active_orders",
        "vehicle_type",
        "order_complexity",
        "is_festival_peak",
        "delivery_duration",
        "split_tag",
    ]
    buf = io.StringIO()
    df[cols].to_csv(buf, index=False, header=False, na_rep="\\N")
    buf.seek(0)

    conn = psycopg2.connect(dsn)
    try:
        with conn.cursor() as cur:
            cur.copy_from(buf, table_name, sep=",", null="\\N", columns=cols)
        conn.commit()
    finally:
        conn.close()


def seed_database(
    database_url: str | None = None,
    seed_sample_predictions: int = 25,
    reset_deliveries: bool = False,
) -> dict[str, int]:
    settings = get_settings()
    db_url = database_url or settings.database_url
    schema_path = PROJECT_ROOT / "database" / "schema.sql"
    apply_schema_sql(db_url, schema_path)

    if db_url.startswith("postgresql") and reset_deliveries:
        engine = create_engine(db_url, future=True)
        with engine.begin() as conn:
            conn.execute(text("TRUNCATE TABLE predictions RESTART IDENTITY CASCADE"))
            conn.execute(text("TRUNCATE TABLE deliveries RESTART IDENTITY CASCADE"))
            conn.execute(text("TRUNCATE TABLE deliveries_partitioned RESTART IDENTITY CASCADE"))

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
            session.query(ModelVersion).update({ModelVersion.is_active: False})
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
            raw_csv = PROJECT_ROOT / "data" / "raw" / "deliveries_synthetic.csv"
            fest_csv = PROJECT_ROOT / "data" / "processed" / "test_festival_shift.csv"
            frames = []
            if raw_csv.exists():
                hist = pd.read_csv(raw_csv)
                n_hist = len(hist)
                # Label chronological modeling tail consistently with split tags
                hist["split_tag"] = "history"
                tail_start = max(0, n_hist - 60_000)
                tail_n = n_hist - tail_start
                tr_end = tail_start + int(tail_n * 0.70)
                va_end = tail_start + int(tail_n * 0.85)
                hist.loc[tail_start:tr_end - 1, "split_tag"] = "train"
                hist.loc[tr_end:va_end - 1, "split_tag"] = "val"
                hist.loc[va_end:, "split_tag"] = "test"
                frames.append(hist)

            if fest_csv.exists():
                fest = pd.read_csv(fest_csv)
                fest["split_tag"] = "festival_shift"
                frames.append(fest)

            if frames:
                all_df = pd.concat(frames, ignore_index=True)
                all_df["active_orders"] = all_df["active_orders"].fillna(0).astype(int)
                all_df["is_festival_peak"] = all_df["is_festival_peak"].fillna(False).astype(bool)

                if db_url.startswith("postgresql"):
                    _bulk_copy_postgres(db_url, all_df, "deliveries")
                    _bulk_copy_postgres(db_url, all_df, "deliveries_partitioned")
                    engine = create_engine(db_url, future=True)
                    with engine.begin() as conn:
                        conn.execute(text("REFRESH MATERIALIZED VIEW mv_live_zone_stats"))
                else:
                    records = all_df.head(5000).to_dict(orient="records")
                    for row in records:
                        row["order_time"] = pd.to_datetime(row["order_time"]).to_pydatetime()
                        for k in ["traffic_level", "weather_condition", "courier_experience", "rider_rating"]:
                            if pd.isna(row[k]):
                                row[k] = None
                    session.bulk_insert_mappings(Delivery, records)
                    session.commit()
                inserted_deliveries = len(all_df)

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
                    Delivery.rider_rating.is_not(None),
                )
                .order_by(Delivery.order_time.desc())
                .limit(seed_sample_predictions)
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
    parser.add_argument("--reset", action="store_true", help="Truncate and reload deliveries/predictions tables")
    args = parser.parse_args()

    result = seed_database(
        database_url=args.database_url,
        seed_sample_predictions=args.seed_predictions,
        reset_deliveries=args.reset,
    )
    print(
        f"Database initialized -> deliveries: {result['total_deliveries']:,} (+{result['inserted_deliveries']:,}), "
        f"predictions: {result['total_predictions']} (+{result['inserted_predictions']})"
    )


if __name__ == "__main__":
    main()
