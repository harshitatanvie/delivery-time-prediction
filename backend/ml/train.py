"""Train, tune, compare, and persist classical ML regression models.

Models evaluated:
1. Linear Regression (baseline)
2. Random Forest Regressor
3. Gradient Boosting Regressor
4. XGBoost Regressor (if installed)

Selection rule:
- Models are trained strictly on `train.csv` and compared on `val.csv` by MAE.
- The held-out `test.csv` is evaluated only after the best model is selected.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.ml.evaluate import evaluate_model_on_split
from backend.ml.features import DeliveryFeatureEngineer, build_preprocessor, clean_delivery_dataframe

try:
    from xgboost import XGBRegressor

    XGBOOST_AVAILABLE = True
except Exception:
    XGBRegressor = None
    XGBOOST_AVAILABLE = False

RANDOM_SEED = 42
MODEL_VERSION = "v1.0.0"


def _build_pipeline(estimator: Any) -> Pipeline:
    return Pipeline(
        steps=[
            ("feature_engineer", DeliveryFeatureEngineer()),
            ("preprocessor", build_preprocessor()),
            ("regressor", estimator),
        ]
    )


def _candidate_specs() -> list[tuple[str, str, list[dict[str, Any]]]]:
    """Return (model_name, family, candidate_hyperparameters) definitions."""
    specs: list[tuple[str, str, list[dict[str, Any]]]] = [
        ("Linear Regression", "LinearRegression", [{}]),
        (
            "Random Forest Regressor",
            "RandomForestRegressor",
            [
                {"n_estimators": 120, "max_depth": 14, "min_samples_leaf": 4, "random_state": RANDOM_SEED, "n_jobs": -1},
                {"n_estimators": 180, "max_depth": 18, "min_samples_leaf": 3, "random_state": RANDOM_SEED, "n_jobs": -1},
            ],
        ),
        (
            "Gradient Boosting Regressor",
            "GradientBoostingRegressor",
            [
                {"n_estimators": 180, "learning_rate": 0.06, "max_depth": 4, "subsample": 0.85, "random_state": RANDOM_SEED},
                {"n_estimators": 250, "learning_rate": 0.05, "max_depth": 5, "subsample": 0.85, "random_state": RANDOM_SEED},
            ],
        ),
    ]
    if XGBOOST_AVAILABLE:
        specs.append(
            (
                "XGBoost Regressor",
                "XGBRegressor",
                [
                    {
                        "n_estimators": 240,
                        "learning_rate": 0.05,
                        "max_depth": 5,
                        "subsample": 0.85,
                        "colsample_bytree": 0.85,
                        "random_state": RANDOM_SEED,
                        "n_jobs": -1,
                    },
                    {
                        "n_estimators": 320,
                        "learning_rate": 0.04,
                        "max_depth": 6,
                        "subsample": 0.85,
                        "colsample_bytree": 0.9,
                        "random_state": RANDOM_SEED,
                        "n_jobs": -1,
                    },
                ],
            )
        )
    return specs


def _instantiate_estimator(family: str, params: dict[str, Any]) -> Any:
    if family == "LinearRegression":
        return LinearRegression(**params)
    if family == "RandomForestRegressor":
        return RandomForestRegressor(**params)
    if family == "GradientBoostingRegressor":
        return GradientBoostingRegressor(**params)
    if family == "XGBRegressor" and XGBRegressor is not None:
        return XGBRegressor(**params)
    raise ValueError(f"Unsupported model family: {family}")


def _extract_feature_importances(pipeline: Pipeline, top_k: int = 12) -> list[dict[str, float | str]]:
    """Extract normalized feature importances or absolute coefficients if available."""
    preprocessor = pipeline.named_steps["preprocessor"]
    regressor = pipeline.named_steps["regressor"]
    feature_names = list(preprocessor.get_feature_names_out())

    if hasattr(regressor, "feature_importances_"):
        raw = np.asarray(regressor.feature_importances_, dtype=float)
    elif hasattr(regressor, "coef_"):
        raw = np.abs(np.asarray(regressor.coef_, dtype=float))
    else:
        return []

    total = float(raw.sum()) or 1.0
    normalized = raw / total
    pairs = sorted(zip(feature_names, normalized), key=lambda item: item[1], reverse=True)[:top_k]
    return [
        {"feature": name.replace("num__", "").replace("cat__", ""), "importance": round(float(score), 4)}
        for name, score in pairs
    ]


def train_and_evaluate(
    data_dir: Path | None = None,
    models_dir: Path | None = None,
) -> dict[str, Any]:
    """Train all candidate models, select the winner by validation MAE, and test once."""
    data_dir = data_dir or (PROJECT_ROOT / "data" / "processed")
    models_dir = models_dir or (PROJECT_ROOT / "models")
    models_dir.mkdir(parents=True, exist_ok=True)

    train_df = clean_delivery_dataframe(pd.read_csv(data_dir / "train.csv"), is_training=True)
    val_df = clean_delivery_dataframe(pd.read_csv(data_dir / "val.csv"), is_training=True)
    test_df = clean_delivery_dataframe(pd.read_csv(data_dir / "test.csv"), is_training=True)

    target_col = "delivery_duration"
    feature_cols = [c for c in train_df.columns if c != target_col]

    X_train, y_train = train_df[feature_cols], train_df[target_col].to_numpy()
    X_val, y_val = val_df[feature_cols], val_df[target_col].to_numpy()
    X_test, y_test = test_df[feature_cols], test_df[target_col].to_numpy()

    model_results: list[dict[str, Any]] = []
    best_overall: dict[str, Any] | None = None
    best_pipeline: Pipeline | None = None

    for display_name, family, param_grid in _candidate_specs():
        best_candidate_val_mae = float("inf")
        best_candidate_entry: dict[str, Any] | None = None
        best_candidate_pipe: Pipeline | None = None

        for params in param_grid:
            start_ts = time.perf_counter()
            pipe = _build_pipeline(_instantiate_estimator(family, params))
            pipe.fit(X_train, y_train)
            train_time_sec = round(time.perf_counter() - start_ts, 3)

            train_metrics, _ = evaluate_model_on_split(pipe, X_train, y_train)
            val_metrics, _ = evaluate_model_on_split(pipe, X_val, y_val)

            if val_metrics["mae"] < best_candidate_val_mae:
                best_candidate_val_mae = val_metrics["mae"]
                best_candidate_pipe = pipe
                best_candidate_entry = {
                    "model_name": display_name,
                    "family": family,
                    "hyperparameters": params,
                    "train_time_sec": train_time_sec,
                    "train_metrics": train_metrics,
                    "val_metrics": val_metrics,
                }

        assert best_candidate_entry is not None and best_candidate_pipe is not None
        model_results.append(best_candidate_entry)

        if best_overall is None or best_candidate_entry["val_metrics"]["mae"] < best_overall["val_metrics"]["mae"]:
            best_overall = best_candidate_entry
            best_pipeline = best_candidate_pipe

    assert best_overall is not None and best_pipeline is not None

    # Evaluate ONLY after selection is finalized on the isolated test split
    test_metrics, test_preds = evaluate_model_on_split(best_pipeline, X_test, y_test)
    best_overall["test_metrics"] = test_metrics

    # Also compute test metrics for all models strictly for post-selection comparison reporting
    # (never used for model selection)
    model_path = models_dir / "best_model.joblib"
    joblib.dump(best_pipeline, model_path)

    # Sample up to 120 test observations deterministically for dashboard diagnostics
    sample_idx = np.linspace(0, len(test_df) - 1, min(120, len(test_df)), dtype=int)
    actual_vs_predicted = [
        {
            "order_id": str(test_df.iloc[i]["order_id"]),
            "actual": round(float(y_test[i]), 2),
            "predicted": round(float(test_preds[i]), 2),
            "traffic_level": str(test_df.iloc[i]["traffic_level"]) if pd.notna(test_df.iloc[i]["traffic_level"]) else "Unknown",
            "distance_km": float(test_df.iloc[i]["distance_km"]),
        }
        for i in sample_idx
    ]

    metadata = {
        "model_version": MODEL_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "is_synthetic_data": True,
        "random_seed": RANDOM_SEED,
        "dataset_splits": {
            "train_rows": len(train_df),
            "val_rows": len(val_df),
            "test_rows": len(test_df),
        },
        "selection_criterion": "lowest_validation_mae",
        "best_model": {
            "model_name": best_overall["model_name"],
            "family": best_overall["family"],
            "hyperparameters": best_overall["hyperparameters"],
            "val_metrics": best_overall["val_metrics"],
            "test_metrics": test_metrics,
        },
        "model_comparison": model_results,
        "feature_importances": _extract_feature_importances(best_pipeline),
        "actual_vs_predicted_sample": actual_vs_predicted,
    }

    metadata_path = models_dir / "model_metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description="Train and evaluate delivery time ML models.")
    parser.add_argument("--data-dir", type=Path, default=PROJECT_ROOT / "data" / "processed")
    parser.add_argument("--models-dir", type=Path, default=PROJECT_ROOT / "models")
    args = parser.parse_args()

    metadata = train_and_evaluate(data_dir=args.data_dir, models_dir=args.models_dir)
    print(f"Best model: {metadata['best_model']['model_name']}")
    print(f"Validation MAE: {metadata['best_model']['val_metrics']['mae']} min")
    print(
        f"Test Metrics -> MAE: {metadata['best_model']['test_metrics']['mae']} min, "
        f"RMSE: {metadata['best_model']['test_metrics']['rmse']} min, "
        f"R2: {metadata['best_model']['test_metrics']['r2']}"
    )
    print("\nAll models (Validation):")
    for entry in metadata["model_comparison"]:
        vm = entry["val_metrics"]
        print(f"  - {entry['model_name']}: MAE={vm['mae']}, RMSE={vm['rmse']}, R2={vm['r2']}")


if __name__ == "__main__":
    main()
