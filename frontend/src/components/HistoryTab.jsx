import React, { useEffect, useState } from "react";
import { fetchPredictions } from "../api/client";
import { Search, RefreshCw } from "lucide-react";

export default function HistoryTab({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState("");
  const [traffic, setTraffic] = useState("");
  const [weather, setWeather] = useState("");
  const [vehicle, setVehicle] = useState("");

  const loadData = async () => {
    setLoading(true);
    try {
      const data = await fetchPredictions({
        limit: 50,
        offset: 0,
        search,
        traffic_level: traffic,
        weather_condition: weather,
        vehicle_type: vehicle,
      });
      setItems(data.items || []);
      setTotal(data.total || 0);
    } catch (err) {
      console.error("Failed to fetch predictions", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [traffic, weather, vehicle, refreshSignal]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    loadData();
  };

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="text-base font-semibold text-white">Prediction History</h3>
          <p className="text-xs text-slate-400">
            Showing {items.length} of {total} predictions persisted in PostgreSQL
          </p>
        </div>

        <button
          onClick={loadData}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700 transition cursor-pointer"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      <form onSubmit={handleSearchSubmit} className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <div className="relative lg:col-span-2">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search order ID, vehicle, weather..."
            className="w-full rounded-xl border border-slate-700 bg-slate-950 pl-9 pr-3 py-2 text-sm text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
          />
        </div>

        <select
          value={traffic}
          onChange={(e) => setTraffic(e.target.value)}
          className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
        >
          <option value="">All Traffic</option>
          <option value="Low">Low</option>
          <option value="Medium">Medium</option>
          <option value="High">High</option>
          <option value="Severe">Severe</option>
        </select>

        <select
          value={weather}
          onChange={(e) => setWeather(e.target.value)}
          className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
        >
          <option value="">All Weather</option>
          <option value="Clear">Clear</option>
          <option value="Cloudy">Cloudy</option>
          <option value="Rain">Rain</option>
          <option value="Fog">Fog</option>
          <option value="Storm">Storm</option>
        </select>

        <select
          value={vehicle}
          onChange={(e) => setVehicle(e.target.value)}
          className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
        >
          <option value="">All Vehicles</option>
          <option value="Bicycle">Bicycle</option>
          <option value="Scooter">Scooter</option>
          <option value="Motorcycle">Motorcycle</option>
          <option value="Car">Car</option>
        </select>
      </form>

      <div className="overflow-x-auto rounded-xl border border-slate-800">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-950/90 text-xs uppercase text-slate-400">
            <tr>
              <th className="px-4 py-3">ID</th>
              <th className="px-4 py-3">Order ID</th>
              <th className="px-4 py-3">Distance</th>
              <th className="px-4 py-3">Traffic</th>
              <th className="px-4 py-3">Weather</th>
              <th className="px-4 py-3">Vehicle</th>
              <th className="px-4 py-3">Prep</th>
              <th className="px-4 py-3">Predicted</th>
              <th className="px-4 py-3">Actual</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80">
            {items.length === 0 ? (
              <tr>
                <td colSpan={9} className="px-4 py-8 text-center text-slate-500">
                  {loading ? "Loading predictions..." : "No matching prediction records found."}
                </td>
              </tr>
            ) : (
              items.map((row) => (
                <tr key={row.id} className="hover:bg-slate-800/40 transition">
                  <td className="px-4 py-3 font-mono text-xs text-slate-400">#{row.id}</td>
                  <td className="px-4 py-3 font-medium text-slate-200">{row.order_id || "—"}</td>
                  <td className="px-4 py-3 text-slate-300">{row.distance_km} km</td>
                  <td className="px-4 py-3">
                    <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-xs text-slate-200">
                      {row.traffic_level}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-300">{row.weather_condition}</td>
                  <td className="px-4 py-3 text-slate-300">{row.vehicle_type}</td>
                  <td className="px-4 py-3 text-slate-300">{row.preparation_time}m</td>
                  <td className="px-4 py-3 font-semibold text-indigo-300">{row.predicted_duration} min</td>
                  <td className="px-4 py-3 text-emerald-300">
                    {row.actual_duration != null ? `${row.actual_duration} min` : "—"}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
