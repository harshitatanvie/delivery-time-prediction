# Model Evaluation Report

## Pipeline Design
Every model is wrapped inside a unified scikit-learn `Pipeline` (`backend/ml/train.py` and `backend/ml/features.py`):
1. **`DeliveryFeatureEngineer`**: Stateless pre-dispatch feature engineering deriving `order_hour`, `day_of_week`, `is_weekend`, `is_rush_hour`, `est_base_travel_min`, `distance_x_prep`, and `is_long_bicycle`.
2. **`ColumnTransformer`**:
   - Numeric pipeline: `SimpleImputer(strategy="median")` + `StandardScaler()`
   - Categorical pipeline: `SimpleImputer(strategy="most_frequent")` + `OneHotEncoder(handle_unknown="ignore")`
3. **Regressor**: Classical ML regression estimator.

## Model Comparison (Synthetic Validation Split, `n = 3,750`)

| Model | Train MAE | Train RMSE | Train R² | Val MAE | Val RMSE | Val R² | Train Time |
|---|---:|---:|---:|---:|---:|---:|---:|
| Linear Regression | 2.9644 | 4.1152 | 0.9135 | 2.9877 | 4.1316 | 0.9147 | 0.195 s |
| Random Forest Regressor | 1.3557 | 1.9297 | 0.9810 | 2.3735 | 3.3542 | 0.9438 | 5.868 s |
| **Gradient Boosting Regressor** | **1.8730** | **2.3960** | **0.9707** | **2.0761** | **2.7678** | **0.9617** | **18.903 s** |

> **XGBoost Note**: `xgboost==3.1.3` is included in `requirements.txt` and `backend/ml/train.py` attempts to import `XGBRegressor` automatically. On the execution host, Windows Application Control policy (`[WinError 4551]`) blocked loading unsigned `xgboost.dll`, so `train.py` gracefully skipped XGBoost as specified ("XGBoost, if installed") without interrupting training.

## Selected Model & Isolated Test Evaluation (`n = 3,750`)
- **Winning Model**: `Gradient Boosting Regressor` (selected strictly by lowest Validation MAE)
- **Tuned Hyperparameters**: `n_estimators=250`, `learning_rate=0.05`, `max_depth=5`, `subsample=0.85`, `random_state=42`
- **Held-Out Test Metrics**:
  - **MAE**: `2.1213 minutes`
  - **RMSE**: `2.7824 minutes`
  - **R²**: `0.9602`
- **Serialized Artifact**: `models/best_model.joblib`
- **Metadata & Sample Diagnostics**: `models/model_metadata.json`

## Top Feature Importances
1. `distance_x_prep` (`0.6267`)
2. `est_base_travel_min` (`0.1427`)
3. `traffic_level_Severe` (`0.0423`)
4. `preparation_time` (`0.0340`)
5. `traffic_level_Low` (`0.0295`)
6. `vehicle_type_Motorcycle` (`0.0253`)
