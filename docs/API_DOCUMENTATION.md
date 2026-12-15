# FastAPI REST API Documentation

Interactive OpenAPI documentation is automatically served at `http://127.0.0.1:8000/docs` (Swagger UI) and `http://127.0.0.1:8000/redoc`.

## Endpoints

### 1. `GET /health`
Checks application health, PostgreSQL connectivity (`SELECT 1`), and ML model availability.

**Response (`200 OK`)**
```json
{
  "status": "ok",
  "database": "connected",
  "model_loaded": true,
  "timestamp": "2026-12-15T03:49:37.572969Z"
}
```

### 2. `GET /version`
Returns application version, active ML model name/version, and synthetic dataset flag.

**Response (`200 OK`)**
```json
{
  "app_name": "Delivery Time Prediction API",
  "app_version": "1.0.0",
  "model_version": "v1.0.0",
  "best_model": "Gradient Boosting Regressor",
  "is_synthetic_data": true
}
```

### 3. `POST /predict`
Validates pre-dispatch order parameters, runs the Joblib ML regression pipeline, persists the prediction to PostgreSQL `predictions`, and returns the estimated duration in minutes.

**Request Body**
```json
{
  "order_id": "ORD-E2E-001",
  "distance_km": 6.4,
  "traffic_level": "High",
  "weather_condition": "Rain",
  "preparation_time": 20.0,
  "courier_experience": 3.0,
  "vehicle_type": "Scooter",
  "order_complexity": "Medium"
}
```

**Response (`201 Created`)**
```json
{
  "id": 26,
  "order_id": "ORD-E2E-001",
  "predicted_duration": 50.49,
  "unit": "minutes",
  "model_version": "v1.0.0",
  "model_name": "Gradient Boosting Regressor",
  "created_at": "2026-12-15T09:19:38.169510+05:30"
}
```

**Validation Errors (`422 Unprocessable Entity`)**
Returned when `distance_km <= 0`, `preparation_time < 0`, or enum values (`traffic_level`, `weather_condition`, `vehicle_type`, `order_complexity`) fall outside allowed values.

### 4. `GET /predictions`
Retrieves historical predictions with pagination, search, and attribute filtering.
- Query params: `limit` (1–200), `offset`, `traffic_level`, `weather_condition`, `vehicle_type`, `order_complexity`, `search`.

### 5. `GET /metrics`
Returns ML model evaluation results, feature importances, sampled test actual-vs-predicted pairs, SQL-aggregated duration distribution buckets, traffic impact analysis, and live database counts.

### 6. `GET /deliveries`
Retrieves paginated delivery records from PostgreSQL with optional filters (`traffic_level`, `weather_condition`, `vehicle_type`, `split_tag`, `search`, `limit`, `offset`).
