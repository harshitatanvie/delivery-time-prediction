"""Model evaluation utilities for delivery time regression."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error


def compute_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Compute MAE, RMSE, and R2 score rounded consistently."""
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(root_mean_squared_error(y_true, y_pred))
    r2 = float(r2_score(y_true, y_pred))
    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "r2": round(r2, 4),
    }


def evaluate_model_on_split(model, X, y) -> tuple[dict[str, float], np.ndarray]:
    """Run predictions on a split and return metrics alongside predictions."""
    preds = model.predict(X)
    metrics = compute_regression_metrics(np.asarray(y, dtype=float), np.asarray(preds, dtype=float))
    return metrics, np.asarray(preds, dtype=float)
