# Model Evaluation & Error Analysis Report

## 1. Pipeline Architecture
Every candidate model runs inside a leak-free Scikit-learn `Pipeline` (`backend/ml/features.py` & `backend/ml/train.py`):
1. **`DeliveryFeatureEngineer`**: Pre-dispatch temporal (`order_hour`, `day_of_week`, `is_weekend`, `is_rush_hour`), distance band (`Short`, `Medium`, `Long`, `ExtraLong`), and interaction features (`est_base_travel_min`, `distance_x_prep`, `active_orders_penalty`, `is_long_bicycle`).
2. **`ColumnTransformer`**: Fit strictly on `train.csv` (`42,000` rows) — median imputation + `StandardScaler` for numeric features; mode imputation + `OneHotEncoder(handle_unknown="ignore")` for categorical features.
3. **Estimator**: Classical ML regressor compared against a Naive Baseline (`DummyRegressor(strategy="median")`).

## 2. Model Comparison (Validation `n=9,000` & Sealed Test `n=9,000`)

| Model | Val MAE (min) | Sealed Test MAE (min) | Sealed Test RMSE (min) | Sealed Test R² | Train Time |
|---|---:|---:|---:|---:|---:|
| Naive Baseline (Median) | 12.2635 | 12.4865 | 16.9366 | -0.0411 | 0.214 s |
| Linear Regression | 3.0845 | 3.1301 | 4.4979 | 0.9266 | 0.342 s |
| Random Forest Regressor | 2.5656 | 2.6658 | 3.7833 | 0.9480 | 6.256 s |
| **Gradient Boosting Regressor** | **2.0869** | **2.1366** | **2.8812** | **0.9699** | **42.382 s** |

- **Improvement over Naive Baseline**: Gradient Boosting reduces sealed test MAE from `12.4865` min to **`2.1366` min** (**82.9% error reduction**).
- **XGBoost Note**: `train.py` includes `XGBRegressor` when runnable; on this Windows host, Windows Application Control blocked loading unsigned `xgboost.dll` (`[WinError 4551]`), so `train.py` gracefully skipped XGBoost.
- **Committed Test Predictions**: [`predictions.csv`](../predictions.csv) (`9,000` rows: `order_id,predicted_delivery_duration`).

## 3. Festival-Season Distribution Shift Evaluation (`n=5,000`)
Evaluated on `data/processed/test_festival_shift.csv` (unseen demand surge, heavier congestion, longer prep times, higher `active_orders`):
- **Normal Sealed Test MAE**: `2.1366 min` (`R² = 0.9699`)
- **Festival Shift Test MAE**: **`3.9156 min`** (`RMSE = 5.0400 min`, `R² = 0.9395`, Naive Baseline MAE = `23.0219 min`)
- **Degradation & Bias**: `+1.7790 min` MAE increase with **`-3.0351 min` mean bias** (systematic under-prediction because festival-specific kitchen handoff friction is unseen in normal training months).

## 4. Honest Error Analysis (Where Predictions Go Wrong)
Measured directly on the `9,000`-row normal sealed test set:
- **Missing Telemetry (`traffic_level = Missing`)**: `MAE = 4.770 min`, `mean_bias = -2.148 min` (`n=127`). Mode imputation defaults missing traffic to `Medium`, under-predicting when orders actually occurred in `High`/`Severe` traffic.
- **Severe Weather (`Storm`)**: `MAE = 3.761 min`, `mean_bias = -0.433 min` (`n=410`). Storm travel variance is inherently noisier.
- **Severe Traffic (`Severe`)**: `MAE = 2.364 min`, `mean_bias = -0.395 min` (`n=1,300`) vs `Medium` (`2.008 min`).
- **City Zone (`Downtown`)**: `MAE = 2.246 min`, `mean_bias = -0.322 min` (`n=1,718`) vs `Suburbs` (`2.093 min`).
