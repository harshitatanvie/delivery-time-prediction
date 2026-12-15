"""Low-memory background seeder for cloud PostgreSQL deployments (505,000+ rows).

Uses chunked generation (50,000 rows per batch) + PostgreSQL COPY FROM STDIN into a
staging table with ON CONFLICT DO NOTHING so:
1. Web server binds $PORT and passes /health in < 1 second.
2. Peak memory stays well below 512 MB (Render Free Tier safe).
3. Idempotent across restarts or partial previous seeds (e.g., upgrading 8k -> 505k).
"""

from __future__ import annotations

import gc
import io
import logging
import threading

import pandas as pd
from sqlalchemy import text

from backend.app.config import PROJECT_ROOT
from backend.app.database.session import get_engine, get_session_factory
from backend.app.models.db_models import Delivery, Prediction
from backend.app.services.prediction_service import ensure_active_model_version
from backend.ml.predict import DeliveryPredictor
from data.generate_data import generate_synthetic_deliveries

logger = logging.getLogger(__name__)

TARGET_CLOUD_HISTORY_ROWS = 500_000
CHUNK_SIZE = 50_000
COPY_COLS = [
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


def _copy_chunk_idempotent(pg_conn, df: pd.DataFrame) -> None:
    buf = io.StringIO()
    df[COPY_COLS].to_csv(buf, index=False, header=False, na_rep="\\N")
    buf.seek(0)

    cols_sql = ", ".join(COPY_COLS)
    with pg_conn.cursor() as cur:
        cur.execute(
            f"CREATE TEMP TABLE IF NOT EXISTS tmp_deliveries_stage ON COMMIT DELETE ROWS AS SELECT {cols_sql} FROM deliveries WITH NO DATA;"
        )
        cur.copy_from(buf, "tmp_deliveries_stage", sep=",", null="\\N", columns=COPY_COLS)
        cur.execute(
            f"""
            INSERT INTO deliveries ({cols_sql}, created_at)
            SELECT {cols_sql}, NOW() FROM tmp_deliveries_stage
            ON CONFLICT (order_id) DO NOTHING;
            """
        )
    pg_conn.commit()


def seed_initial_predictions_fast(db_url: str, predictor: DeliveryPredictor) -> None:
    """Seed 20 initial sample predictions synchronously in <0.5s if predictions table is empty."""
    SessionLocal = get_session_factory(db_url)
    session = SessionLocal()
    try:
        model_row = ensure_active_model_version(session, predictor)
        if session.query(Prediction).count() > 0:
            return

        test_csv = PROJECT_ROOT / "data" / "processed" / "test.csv"
        if not test_csv.exists():
            return

        df = pd.read_csv(test_csv).dropna(
            subset=["traffic_level", "weather_condition", "courier_experience", "rider_rating"]
        ).tail(20)
        for row in df.to_dict(orient="records"):
            pred_val = predictor.predict_one(
                {
                    "order_time": str(row["order_time"]),
                    "city_zone": str(row.get("city_zone", "Midtown")),
                    "distance_km": float(row["distance_km"]),
                    "traffic_level": str(row["traffic_level"]),
                    "weather_condition": str(row["weather_condition"]),
                    "preparation_time": float(row["preparation_time"]),
                    "courier_experience": float(row["courier_experience"]),
                    "rider_rating": float(row["rider_rating"]),
                    "active_orders": int(row.get("active_orders", 1)),
                    "vehicle_type": str(row["vehicle_type"]),
                    "order_complexity": str(row["order_complexity"]),
                }
            )
            session.add(
                Prediction(
                    model_version_id=model_row.id,
                    order_id=str(row["order_id"]),
                    city_zone=str(row.get("city_zone", "Midtown")),
                    distance_km=float(row["distance_km"]),
                    traffic_level=str(row["traffic_level"]),
                    weather_condition=str(row["weather_condition"]),
                    preparation_time=float(row["preparation_time"]),
                    courier_experience=float(row["courier_experience"]),
                    rider_rating=float(row["rider_rating"]),
                    active_orders=int(row.get("active_orders", 1)),
                    vehicle_type=str(row["vehicle_type"]),
                    order_complexity=str(row["order_complexity"]),
                    predicted_duration=pred_val,
                    actual_duration=float(row["delivery_duration"]),
                )
            )
        session.commit()
    except Exception:
        logger.exception("Initial prediction seeding skipped due to error.")
    finally:
        session.close()


def _run_background_505k_seed(db_url: str) -> None:
    """Populate PostgreSQL deliveries up to 505,000 rows in low-memory 50k chunks."""
    try:
        engine = get_engine(db_url)
        with engine.connect() as conn:
            current_count = int(conn.execute(text("SELECT COUNT(*) FROM deliveries")).scalar() or 0)
        if current_count >= TARGET_CLOUD_HISTORY_ROWS:
            logger.info("Deliveries already has %d rows; skipping 505k background seed.", current_count)
            return

        if not db_url.startswith("postgresql"):
            return

        import psycopg2

        dsn = db_url.replace("postgresql+psycopg2://", "postgresql://")
        pg_conn = psycopg2.connect(dsn)
        try:
            total_chunks = TARGET_CLOUD_HISTORY_ROWS // CHUNK_SIZE
            for chunk_idx in range(total_chunks):
                offset = chunk_idx * CHUNK_SIZE
                chunk_df = generate_synthetic_deliveries(
                    n_records=CHUNK_SIZE,
                    seed=42 + chunk_idx,
                    inject_missing=True,
                    festival_shift=False,
                    start_date="2026-01-01",
                    span_days=180,
                    order_id_offset=offset,
                )
                chunk_df["split_tag"] = "test" if chunk_idx == total_chunks - 1 else ("val" if chunk_idx == total_chunks - 2 else "history")
                chunk_df["active_orders"] = chunk_df["active_orders"].fillna(0).astype(int)
                chunk_df["is_festival_peak"] = chunk_df["is_festival_peak"].fillna(False).astype(bool)

                _copy_chunk_idempotent(pg_conn, chunk_df)
                del chunk_df
                gc.collect()
                logger.info("Cloud seed progress: %d / %d history rows", offset + CHUNK_SIZE, TARGET_CLOUD_HISTORY_ROWS)

            # Also load 5,000 festival-season shift rows (total = 505,000)
            fest_df = generate_synthetic_deliveries(
                n_records=5_000,
                seed=819,
                inject_missing=True,
                festival_shift=True,
                start_date="2026-07-01",
                span_days=15,
                order_id_offset=0,
            )
            fest_df["split_tag"] = "festival_shift"
            fest_df["active_orders"] = fest_df["active_orders"].fillna(0).astype(int)
            fest_df["is_festival_peak"] = fest_df["is_festival_peak"].fillna(True).astype(bool)
            _copy_chunk_idempotent(pg_conn, fest_df)
            del fest_df
            gc.collect()
            with pg_conn.cursor() as cur:
                cur.execute("ANALYZE deliveries;")
            pg_conn.commit()
            logger.info("Completed 505,000-row cloud deliveries seed.")
        finally:
            pg_conn.close()
    except Exception:
        logger.exception("Background 505k cloud seed encountered an error.")


def start_cloud_seed(db_url: str, predictor: DeliveryPredictor) -> None:
    seed_initial_predictions_fast(db_url, predictor)
    if db_url.startswith("postgresql"):
        thread = threading.Thread(
            target=_run_background_505k_seed,
            args=(db_url,),
            name="cloud-505k-seeder",
            daemon=True,
        )
        thread.start()
