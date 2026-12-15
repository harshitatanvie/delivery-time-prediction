"""Reusable inference pipeline for delivery time prediction."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.ml.features import clean_delivery_dataframe


class DeliveryPredictor:
    """Thread-safe wrapper around the serialized scikit-learn prediction pipeline."""

    def __init__(self, model_path: Path, metadata_path: Path | None = None) -> None:
        self.model_path = Path(model_path)
        self.metadata_path = Path(metadata_path) if metadata_path else self.model_path.parent / "model_metadata.json"
        self._pipeline = None
        self._metadata: dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        if not self.model_path.exists():
            raise FileNotFoundError(f"Model artifact not found at {self.model_path}")
        self._pipeline = joblib.load(self.model_path)
        if self.metadata_path.exists():
            self._metadata = json.loads(self.metadata_path.read_text(encoding="utf-8"))

    @property
    def model_version(self) -> str:
        return str(self._metadata.get("model_version", "v1.0.0"))

    @property
    def best_model_name(self) -> str:
        return str(self._metadata.get("best_model", {}).get("model_name", "Unknown"))

    @property
    def metadata(self) -> dict[str, Any]:
        return self._metadata

    def predict_one(self, payload: dict[str, Any]) -> float:
        """Predict delivery duration in minutes for a single order payload."""
        if self._pipeline is None:
            self.load()

        record = dict(payload)
        if not record.get("order_time"):
            record["order_time"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")

        df = pd.DataFrame([record])
        cleaned = clean_delivery_dataframe(df, is_training=False)
        prediction = float(self._pipeline.predict(cleaned)[0])
        # Guard against physically impossible sub-prep or negative durations
        return round(max(5.0, prediction), 2)
