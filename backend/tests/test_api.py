"""API integration and input validation tests."""

from __future__ import annotations


def test_health_and_version_endpoints(api_client) -> None:
    health_resp = api_client.get("/health")
    assert health_resp.status_code == 200
    health = health_resp.json()
    assert health["status"] == "ok"
    assert health["database"] == "connected"
    assert health["model_loaded"] is True

    ver_resp = api_client.get("/version")
    assert ver_resp.status_code == 200
    ver = ver_resp.json()
    assert ver["model_version"] == "v1.0.0"
    assert ver["is_synthetic_data"] is True


def test_predict_endpoint_persists_and_returns_eta(api_client) -> None:
    payload = {
        "order_id": "ORD-TEST-001",
        "distance_km": 4.5,
        "traffic_level": "High",
        "weather_condition": "Clear",
        "preparation_time": 15.0,
        "courier_experience": 3.5,
        "vehicle_type": "Scooter",
        "order_complexity": "Medium",
    }
    resp = api_client.post("/predict", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["predicted_duration"] > 5.0
    assert data["unit"] == "minutes"
    assert data["order_id"] == "ORD-TEST-001"

    hist_resp = api_client.get("/predictions", params={"search": "ORD-TEST-001"})
    assert hist_resp.status_code == 200
    hist = hist_resp.json()
    assert hist["total"] == 1
    assert hist["items"][0]["actual_duration"] == 31.4


def test_predict_invalid_inputs_return_422(api_client) -> None:
    bad_distance = {
        "distance_km": -3.0,
        "traffic_level": "Low",
        "weather_condition": "Clear",
        "preparation_time": 10.0,
        "courier_experience": 2.0,
        "vehicle_type": "Scooter",
        "order_complexity": "Low",
    }
    assert api_client.post("/predict", json=bad_distance).status_code == 422

    bad_enum = {
        "distance_km": 4.0,
        "traffic_level": "Apocalyptic",
        "weather_condition": "Clear",
        "preparation_time": 10.0,
        "courier_experience": 2.0,
        "vehicle_type": "Helicopter",
        "order_complexity": "Low",
    }
    assert api_client.post("/predict", json=bad_enum).status_code == 422


def test_metrics_and_deliveries_endpoints(api_client) -> None:
    metrics_resp = api_client.get("/metrics")
    assert metrics_resp.status_code == 200
    metrics = metrics_resp.json()
    assert "best_model" in metrics
    assert len(metrics["model_comparison"]) >= 3
    assert metrics["database_stats"]["total_deliveries"] == 1

    deliv_resp = api_client.get("/deliveries", params={"traffic_level": "High"})
    assert deliv_resp.status_code == 200
    deliveries = deliv_resp.json()
    assert deliveries["total"] == 1
    assert deliveries["items"][0]["order_id"] == "ORD-TEST-001"
