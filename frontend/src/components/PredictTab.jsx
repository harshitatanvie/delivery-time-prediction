import React, { useState } from "react";
import { createPrediction } from "../api/client";
import { Clock, Send, Sparkles, CheckCircle2, AlertCircle } from "lucide-react";

const PRESETS = [
  {
    label: "Lunch Rush Scooter",
    values: {
      order_id: "DEMO-LUNCH-01",
      city_zone: "Downtown",
      distance_km: 4.5,
      traffic_level: "High",
      weather_condition: "Clear",
      preparation_time: 18,
      courier_experience: 4.0,
      rider_rating: 4.7,
      active_orders: 2,
      vehicle_type: "Scooter",
      order_complexity: "Medium",
    },
  },
  {
    label: "Festival Storm Car",
    values: {
      order_id: "DEMO-FEST-02",
      city_zone: "Downtown",
      distance_km: 12.8,
      traffic_level: "Severe",
      weather_condition: "Storm",
      preparation_time: 30,
      courier_experience: 2.0,
      rider_rating: 4.1,
      active_orders: 4,
      vehicle_type: "Car",
      order_complexity: "High",
    },
  },
  {
    label: "Clear Short Bicycle",
    values: {
      order_id: "DEMO-BIKE-03",
      city_zone: "University",
      distance_km: 1.9,
      traffic_level: "Low",
      weather_condition: "Clear",
      preparation_time: 9,
      courier_experience: 6.5,
      rider_rating: 4.9,
      active_orders: 0,
      vehicle_type: "Bicycle",
      order_complexity: "Low",
    },
  },
];

export default function PredictTab({ onPredicted }) {
  const [form, setForm] = useState({
    order_id: "",
    city_zone: "Midtown",
    distance_km: "5.2",
    traffic_level: "Medium",
    weather_condition: "Clear",
    preparation_time: "15",
    courier_experience: "3.5",
    rider_rating: "4.6",
    active_orders: "1",
    vehicle_type: "Scooter",
    order_complexity: "Medium",
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const applyPreset = (preset) => {
    setForm({
      order_id: preset.values.order_id,
      city_zone: preset.values.city_zone,
      distance_km: String(preset.values.distance_km),
      traffic_level: preset.values.traffic_level,
      weather_condition: preset.values.weather_condition,
      preparation_time: String(preset.values.preparation_time),
      courier_experience: String(preset.values.courier_experience),
      rider_rating: String(preset.values.rider_rating),
      active_orders: String(preset.values.active_orders),
      vehicle_type: preset.values.vehicle_type,
      order_complexity: preset.values.order_complexity,
    });
    setError("");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const payload = {
        order_id: form.order_id.trim() || null,
        city_zone: form.city_zone,
        distance_km: parseFloat(form.distance_km),
        traffic_level: form.traffic_level,
        weather_condition: form.weather_condition,
        preparation_time: parseFloat(form.preparation_time),
        courier_experience: parseFloat(form.courier_experience),
        rider_rating: parseFloat(form.rider_rating),
        active_orders: parseInt(form.active_orders, 10),
        vehicle_type: form.vehicle_type,
        order_complexity: form.order_complexity,
      };
      const data = await createPrediction(payload);
      setResult(data);
      if (onPredicted) onPredicted();
    } catch (err) {
      const detail = err?.response?.data?.detail;
      if (Array.isArray(detail)) {
        setError(detail.map((d) => `${d.loc?.slice(-1)[0]}: ${d.msg}`).join("; "));
      } else {
        setError(detail || err.message || "Prediction request failed");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
      <div className="lg:col-span-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-white">Estimate Delivery Duration</h2>
            <p className="text-xs text-slate-400">
              Enter pre-dispatch order, zone, and rider parameters to compute an ETA and persist to PostgreSQL.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {PRESETS.map((preset) => (
              <button
                key={preset.label}
                type="button"
                onClick={() => applyPreset(preset)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800/80 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:border-indigo-500/60 hover:text-white transition cursor-pointer"
              >
                <Sparkles className="h-3 w-3 text-indigo-400" />
                {preset.label}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Order ID (optional)</label>
              <input
                type="text"
                name="order_id"
                value={form.order_id}
                onChange={handleChange}
                placeholder="e.g. ORD-DEMO-101"
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">City Zone</label>
              <select
                name="city_zone"
                value={form.city_zone}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
              >
                <option value="Downtown">Downtown</option>
                <option value="Midtown">Midtown</option>
                <option value="Suburbs">Suburbs</option>
                <option value="TechPark">TechPark</option>
                <option value="University">University</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Distance (km)</label>
              <input
                type="number"
                step="0.1"
                min="0.1"
                max="100"
                required
                name="distance_km"
                value={form.distance_km}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Traffic Level</label>
              <select
                name="traffic_level"
                value={form.traffic_level}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
              >
                <option value="Low">Low</option>
                <option value="Medium">Medium</option>
                <option value="High">High</option>
                <option value="Severe">Severe</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Weather Condition</label>
              <select
                name="weather_condition"
                value={form.weather_condition}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
              >
                <option value="Clear">Clear</option>
                <option value="Cloudy">Cloudy</option>
                <option value="Rain">Rain</option>
                <option value="Fog">Fog</option>
                <option value="Storm">Storm</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Preparation Time (min)</label>
              <input
                type="number"
                step="0.5"
                min="0"
                max="180"
                required
                name="preparation_time"
                value={form.preparation_time}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Rider Experience (yrs)</label>
              <input
                type="number"
                step="0.1"
                min="0"
                max="50"
                required
                name="courier_experience"
                value={form.courier_experience}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Rider Rating (1–5)</label>
              <input
                type="number"
                step="0.1"
                min="1"
                max="5"
                required
                name="rider_rating"
                value={form.rider_rating}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Rider Active Orders</label>
              <input
                type="number"
                step="1"
                min="0"
                max="10"
                required
                name="active_orders"
                value={form.active_orders}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Vehicle Type</label>
              <select
                name="vehicle_type"
                value={form.vehicle_type}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
              >
                <option value="Bicycle">Bicycle</option>
                <option value="Scooter">Scooter</option>
                <option value="Motorcycle">Motorcycle</option>
                <option value="Car">Car</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Order Complexity</label>
              <select
                name="order_complexity"
                value={form.order_complexity}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
              >
                <option value="Low">Low</option>
                <option value="Medium">Medium</option>
                <option value="High">High</option>
              </select>
            </div>
          </div>

          {error && (
            <div className="flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
              <AlertCircle className="h-4 w-4 shrink-0 text-rose-400" />
              <span>{error}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-600/20 transition hover:bg-indigo-500 disabled:opacity-60 cursor-pointer"
          >
            <Send className="h-4 w-4" />
            {loading ? "Computing Prediction..." : "Predict Delivery Time"}
          </button>
        </form>
      </div>

      <div className="lg:col-span-2 rounded-2xl border border-slate-800 bg-slate-900/70 p-6 flex flex-col justify-between">
        <div>
          <h3 className="text-base font-semibold text-white flex items-center gap-2">
            <Clock className="h-4 w-4 text-indigo-400" />
            Prediction Result
          </h3>
          <p className="mt-1 text-xs text-slate-400">Real-time classical ML regression inference</p>

          {result ? (
            <div className="mt-6 space-y-5">
              <div className="rounded-2xl border border-indigo-500/30 bg-gradient-to-br from-indigo-500/15 to-sky-500/10 p-6 text-center">
                <p className="text-xs font-medium uppercase tracking-widest text-indigo-300">
                  Estimated Delivery Time
                </p>
                <p className="mt-2 text-5xl font-extrabold text-white">
                  {result.predicted_duration}
                  <span className="ml-2 text-xl font-medium text-indigo-300">min</span>
                </p>
                <div className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 px-3 py-1 text-xs font-medium text-emerald-300">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Saved to PostgreSQL (#{result.id})
                </div>
              </div>

              <dl className="space-y-2.5 text-sm">
                <div className="flex justify-between border-b border-slate-800 pb-2">
                  <dt className="text-slate-400">Model</dt>
                  <dd className="font-medium text-white">{result.model_name}</dd>
                </div>
                <div className="flex justify-between border-b border-slate-800 pb-2">
                  <dt className="text-slate-400">Model Version</dt>
                  <dd className="font-medium text-indigo-300">{result.model_version}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-400">Order Reference</dt>
                  <dd className="font-medium text-slate-200">{result.order_id || "Ad-hoc estimate"}</dd>
                </div>
              </dl>
            </div>
          ) : (
            <div className="mt-10 rounded-2xl border border-dashed border-slate-700 bg-slate-950/50 p-8 text-center">
              <Clock className="mx-auto h-10 w-10 text-slate-600" />
              <p className="mt-3 text-sm font-medium text-slate-300">No prediction yet</p>
              <p className="mt-1 text-xs text-slate-500">
                Choose a preset or enter delivery parameters and click &ldquo;Predict Delivery Time&rdquo;.
              </p>
            </div>
          )}
        </div>

        <div className="mt-6 rounded-xl border border-slate-800 bg-slate-950/70 p-3 text-xs text-slate-400">
          Every prediction is stored in <code className="text-slate-300">predictions</code> with its active{" "}
          <code className="text-slate-300">model_version_id</code> for full auditability.
        </div>
      </div>
    </div>
  );
}
