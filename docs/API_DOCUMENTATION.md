# FastAPI REST API Documentation

Interactive OpenAPI documentation is served at `http://127.0.0.1:8000/docs` (Swagger UI) and `http://127.0.0.1:8000/redoc`.

## Endpoints

### 1. `GET /health`
Checks application health, PostgreSQL connectivity (`SELECT 1`), and ML model availability.

### 2. `GET /version`
Returns application version, active Git `commit_sha`, `model_version`, `best_model`, and `is_synthetic_data`.

### 3. `POST /predict`
Validates pre-dispatch parameters via Pydantic (`city_zone`, `distance_km`, `traffic_level`, `weather_condition`, `preparation_time`, `courier_experience`, `rider_rating`, `active_orders`, `vehicle_type`, `order_complexity`), runs the Joblib ML pipeline, persists to `predictions`, and returns `201 Created` with `predicted_duration` in minutes. Invalid values return `422 Unprocessable Entity`.

### 4. `GET /predictions`
Retrieves historical predictions with `limit`, `offset`, `search`, `traffic_level`, `weather_condition`, `vehicle_type`, and `order_complexity` filters.

### 5. `GET /metrics`
Returns model comparison metrics (including Naive Baseline), festival-season shift evaluation, error analysis slices, feature importances, sampled actual-vs-predicted points, SQL-aggregated duration distribution, traffic impact, and live PostgreSQL counts.

### 6. `GET /deliveries`
Retrieves paginated delivery records from PostgreSQL with optional `traffic_level`, `weather_condition`, `vehicle_type`, `city_zone`, `split_tag`, and `search` filters.
