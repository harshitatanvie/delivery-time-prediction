"""SQLAlchemy ORM models matching database/schema.sql."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.session import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    mae: Mapped[float] = mapped_column(Float, nullable=False)
    rmse: Mapped[float] = mapped_column(Float, nullable=False)
    r2: Mapped[float] = mapped_column(Float, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    predictions: Mapped[list["Prediction"]] = relationship(back_populates="model_version")


class Delivery(Base):
    __tablename__ = "deliveries"
    __table_args__ = (
        Index("idx_deliveries_order_time", "order_time"),
        Index("idx_deliveries_traffic_weather", "traffic_level", "weather_condition"),
        Index("idx_deliveries_restaurant_time", "restaurant_id", "order_time"),
        Index("idx_deliveries_split_tag", "split_tag"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    restaurant_id: Mapped[str] = mapped_column(String(32), nullable=False)
    courier_id: Mapped[str] = mapped_column(String(32), nullable=False)
    order_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    traffic_level: Mapped[str | None] = mapped_column(String(20), nullable=True)
    weather_condition: Mapped[str | None] = mapped_column(String(20), nullable=True)
    preparation_time: Mapped[float] = mapped_column(Float, nullable=False)
    courier_experience: Mapped[float | None] = mapped_column(Float, nullable=True)
    vehicle_type: Mapped[str] = mapped_column(String(20), nullable=False)
    order_complexity: Mapped[str] = mapped_column(String(20), nullable=False)
    delivery_duration: Mapped[float | None] = mapped_column(Float, nullable=True)
    split_tag: Mapped[str] = mapped_column(String(16), default="live", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)

    predictions: Mapped[list["Prediction"]] = relationship(back_populates="delivery")


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        Index("idx_predictions_created_at", "created_at"),
        Index("idx_predictions_model_version", "model_version_id"),
        Index("idx_predictions_traffic_vehicle", "traffic_level", "vehicle_type"),
        Index("idx_predictions_delivery_id", "delivery_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    delivery_id: Mapped[int | None] = mapped_column(ForeignKey("deliveries.id", ondelete="SET NULL"), nullable=True)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id", ondelete="RESTRICT"), nullable=False)
    order_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    traffic_level: Mapped[str] = mapped_column(String(20), nullable=False)
    weather_condition: Mapped[str] = mapped_column(String(20), nullable=False)
    preparation_time: Mapped[float] = mapped_column(Float, nullable=False)
    courier_experience: Mapped[float] = mapped_column(Float, nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(20), nullable=False)
    order_complexity: Mapped[str] = mapped_column(String(20), nullable=False)
    predicted_duration: Mapped[float] = mapped_column(Float, nullable=False)
    actual_duration: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)

    delivery: Mapped["Delivery | None"] = relationship(back_populates="predictions")
    model_version: Mapped["ModelVersion"] = relationship(back_populates="predictions")
