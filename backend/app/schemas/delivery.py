"""Pydantic request and response schemas with strict domain validation."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

TrafficLevel = Literal["Low", "Medium", "High", "Severe"]
WeatherCondition = Literal["Clear", "Cloudy", "Rain", "Storm", "Fog"]
VehicleType = Literal["Bicycle", "Scooter", "Motorcycle", "Car"]
OrderComplexity = Literal["Low", "Medium", "High"]
CityZone = Literal["Downtown", "Midtown", "Suburbs", "TechPark", "University"]


class PredictionRequest(BaseModel):
    order_id: str | None = Field(default=None, max_length=32, description="Optional external order ID")
    order_time: datetime | None = Field(default=None, description="Optional dispatch timestamp (ISO-8601)")
    city_zone: CityZone = Field(default="Midtown", description="City delivery zone")
    distance_km: float = Field(..., gt=0.0, le=100.0, description="Delivery distance in kilometers")
    traffic_level: TrafficLevel = Field(..., description="Observed traffic level at dispatch")
    weather_condition: WeatherCondition = Field(..., description="Observed weather condition at dispatch")
    preparation_time: float = Field(..., ge=0.0, le=180.0, description="Kitchen preparation time in minutes")
    courier_experience: float = Field(..., ge=0.0, le=50.0, description="Courier experience in years")
    rider_rating: float = Field(default=4.6, ge=1.0, le=5.0, description="Rider rating (1.0 - 5.0)")
    active_orders: int = Field(default=1, ge=0, le=10, description="Active orders currently held by rider")
    vehicle_type: VehicleType = Field(..., description="Courier vehicle type")
    order_complexity: OrderComplexity = Field(..., description="Order packaging/size complexity")


class PredictionResponse(BaseModel):
    id: int
    order_id: str | None
    predicted_duration: float
    unit: str = "minutes"
    model_version: str
    model_name: str
    created_at: datetime


class PredictionRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    delivery_id: int | None
    model_version_id: int
    order_id: str | None
    city_zone: str
    distance_km: float
    traffic_level: str
    weather_condition: str
    preparation_time: float
    courier_experience: float
    rider_rating: float
    active_orders: int
    vehicle_type: str
    order_complexity: str
    predicted_duration: float
    actual_duration: float | None
    created_at: datetime


class PredictionListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[PredictionRecordOut]


class DeliveryRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: str
    restaurant_id: str
    courier_id: str
    order_time: datetime
    city_zone: str
    distance_km: float
    traffic_level: str | None
    weather_condition: str | None
    preparation_time: float
    courier_experience: float | None
    rider_rating: float | None
    active_orders: int
    vehicle_type: str
    order_complexity: str
    is_festival_peak: bool
    delivery_duration: float | None
    split_tag: str


class DeliveryListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[DeliveryRecordOut]


class HealthResponse(BaseModel):
    status: str
    database: str
    model_loaded: bool
    timestamp: datetime


class VersionResponse(BaseModel):
    app_name: str
    app_version: str
    commit_sha: str
    model_version: str
    best_model: str
    is_synthetic_data: bool


class MetricsResponse(BaseModel):
    model_version: str
    naive_baseline: dict[str, Any] = {}
    best_model: dict[str, Any]
    festival_shift_evaluation: dict[str, Any] = {}
    error_analysis: dict[str, Any] = {}
    model_comparison: list[dict[str, Any]]
    feature_importances: list[dict[str, Any]]
    actual_vs_predicted_sample: list[dict[str, Any]]
    database_stats: dict[str, Any]
    traffic_impact: list[dict[str, Any]]
    duration_distribution: list[dict[str, Any]]
    is_synthetic_data: bool = True
