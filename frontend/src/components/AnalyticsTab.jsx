import React from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  ScatterChart,
  Scatter,
  ReferenceLine,
} from "recharts";

export default function AnalyticsTab({ metrics }) {
  const comparison = (metrics?.model_comparison || []).map((m) => ({
    name: m.model_name.replace(" Regressor", ""),
    MAE: m.val_metrics?.mae,
    RMSE: m.val_metrics?.rmse,
    R2: m.val_metrics?.r2,
  }));

  const actualVsPred = metrics?.actual_vs_predicted_sample || [];
  const distribution = metrics?.duration_distribution || [];
  const trafficImpact = metrics?.traffic_impact || [];

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
        <h3 className="text-base font-semibold text-white">Model Comparison (Validation Split)</h3>
        <p className="mb-4 text-xs text-slate-400">Lower MAE / RMSE indicates higher prediction accuracy</p>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={comparison} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="name" stroke="#94a3b8" tick={{ fontSize: 11 }} />
              <YAxis stroke="#94a3b8" tick={{ fontSize: 11 }} unit="m" />
              <Tooltip
                contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", borderRadius: "10px" }}
              />
              <Legend />
              <Bar dataKey="MAE" fill="#6366f1" radius={[6, 6, 0, 0]} />
              <Bar dataKey="RMSE" fill="#38bdf8" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
        <h3 className="text-base font-semibold text-white">Actual vs Predicted Delivery Time (Test Sample)</h3>
        <p className="mb-4 text-xs text-slate-400">Points closer to the dashed diagonal represent lower error</p>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis
                type="number"
                dataKey="actual"
                name="Actual"
                unit="m"
                stroke="#94a3b8"
                tick={{ fontSize: 11 }}
              />
              <YAxis
                type="number"
                dataKey="predicted"
                name="Predicted"
                unit="m"
                stroke="#94a3b8"
                tick={{ fontSize: 11 }}
              />
              <Tooltip
                cursor={{ strokeDasharray: "3 3" }}
                contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", borderRadius: "10px" }}
              />
              <ReferenceLine
                segment={[
                  { x: 10, y: 10 },
                  { x: 100, y: 100 },
                ]}
                stroke="#10b981"
                strokeDasharray="4 4"
              />
              <Scatter name="Test Orders" data={actualVsPred} fill="#818cf8" />
            </ScatterChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
        <h3 className="text-base font-semibold text-white">Delivery Duration Distribution</h3>
        <p className="mb-4 text-xs text-slate-400">SQL-aggregated histogram across stored delivery records</p>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={distribution} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="bucket" stroke="#94a3b8" tick={{ fontSize: 11 }} />
              <YAxis stroke="#94a3b8" tick={{ fontSize: 11 }} />
              <Tooltip
                contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", borderRadius: "10px" }}
              />
              <Bar dataKey="count" name="Orders" fill="#10b981" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
        <h3 className="text-base font-semibold text-white">Traffic Impact Analysis</h3>
        <p className="mb-4 text-xs text-slate-400">Average delivery duration (minutes) grouped by traffic severity</p>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={trafficImpact} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="traffic_level" stroke="#94a3b8" tick={{ fontSize: 11 }} />
              <YAxis stroke="#94a3b8" tick={{ fontSize: 11 }} unit="m" />
              <Tooltip
                contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", borderRadius: "10px" }}
              />
              <Legend />
              <Bar dataKey="avg_duration" name="Avg Duration (min)" fill="#f59e0b" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
