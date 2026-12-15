import axios from "axios";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? (import.meta.env.PROD ? "" : "http://127.0.0.1:8000");

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    "Content-Type": "application/json",
  },
});

export async function fetchHealth() {
  const { data } = await apiClient.get("/health");
  return data;
}

export async function fetchVersion() {
  const { data } = await apiClient.get("/version");
  return data;
}

export async function fetchMetrics() {
  const { data } = await apiClient.get("/metrics");
  return data;
}

export async function createPrediction(payload) {
  const { data } = await apiClient.post("/predict", payload);
  return data;
}

export async function fetchPredictions(params = {}) {
  const cleanParams = Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== "" && value !== null && value !== undefined)
  );
  const { data } = await apiClient.get("/predictions", { params: cleanParams });
  return data;
}

export async function fetchDeliveries(params = {}) {
  const cleanParams = Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== "" && value !== null && value !== undefined)
  );
  const { data } = await apiClient.get("/deliveries", { params: cleanParams });
  return data;
}
