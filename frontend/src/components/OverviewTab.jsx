import React from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import { Package, Clock, Award, Activity, Database, Sparkles } from "lucide-react";

function StatCard({ title, value, subtitle, icon: Icon, accent = "indigo" }) {
  const accentStyles = {
    indigo: "bg-indigo-500/10 text-indigo-400 border-indigo-500/20",
    emerald: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20",
    amber: "bg-amber-500/10 text-amber-400 border-amber-500/20",
    sky: "bg-sky-500/10 text-sky-400 border-sky-500/20",
  }[accent];

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5 shadow-sm transition hover:border-slate-700">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{title}</p>
          <p className="mt-2 text-3xl font-bold text-white">{value}</p>
          {subtitle && <p className="mt-1 text-xs text-slate-400">{subtitle}</p>}
        </div>
        <div className={`rounded-xl border p-2.5 ${accentStyles}`}>
          <Icon className="h-5 w-5" />
        </div>
      </div>
    </div>
  );
}

export default function OverviewTab({ metrics, health, version, onNavigate }) {
  const stats = metrics?.database_stats || {};
  const best = metrics?.best_model || {};
  const testMetrics = best?.test_metrics || {};
  const valMetrics = best?.val_metrics || {};
  const importances = (metrics?.feature_importances || []).slice(0, 8);

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-200 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-amber-400 shrink-0" />
          <span>
            <strong>Synthetic Dataset Notice:</strong> All training records and baseline evaluations are generated via{" "}
            <code className="rounded bg-slate-900/70 px-1.5 py-0.5 text-amber-300">data/generate_data.py</code> (seed=42) and do not represent real customer orders.
          </span>
        </div>
        <button
          onClick={() => onNavigate("predict")}
          className="rounded-lg bg-amber-400/20 px-3 py-1 font-semibold text-amber-200 hover:bg-amber-400/30 transition cursor-pointer"
        >
          Try Live Prediction →
        </button>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="Total Deliveries"
          value={stats.total_deliveries != null ? stats.total_deliveries.toLocaleString() : "—"}
          subtitle={`Avg actual: ${stats.avg_actual_duration ?? "—"} min`}
          icon={Package}
          accent="sky"
        />
        <StatCard
          title="Avg Predicted Time"
          value={stats.avg_predicted_duration != null ? `${stats.avg_predicted_duration} min` : "—"}
          subtitle={`Across ${stats.total_predictions ?? 0} logged predictions`}
          icon={Clock}
          accent="indigo"
        />
        <StatCard
          title="Test Model MAE"
          value={testMetrics.mae != null ? `${testMetrics.mae} min` : "—"}
          subtitle={`Val MAE: ${valMetrics.mae ?? "—"} min | R²: ${testMetrics.r2 ?? "—"}`}
          icon={Award}
          accent="emerald"
        />
        <StatCard
          title="Prediction Range"
          value={
            stats.min_predicted_duration != null && stats.max_predicted_duration != null
              ? `${stats.min_predicted_duration}–${stats.max_predicted_duration}m`
              : "—"
          }
          subtitle={`Best: ${best.model_name || version?.best_model || "—"}`}
          icon={Activity}
          accent="amber"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-base font-semibold text-white">Top Model Feature Importances</h3>
              <p className="text-xs text-slate-400">
                Normalized contribution from {best.model_name || "trained regressor"}
              </p>
            </div>
            <span className="rounded-full bg-slate-800 px-3 py-1 text-xs font-medium text-slate-300">
              {version?.model_version || "v1.0.0"}
            </span>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={importances} layout="vertical" margin={{ top: 5, right: 20, left: 40, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis type="number" stroke="#94a3b8" tick={{ fontSize: 11 }} />
                <YAxis
                  dataKey="feature"
                  type="category"
                  width={135}
                  stroke="#94a3b8"
                  tick={{ fontSize: 11 }}
                />
                <Tooltip
                  contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", borderRadius: "10px" }}
                  formatter={(v) => [`${(Number(v) * 100).toFixed(1)}%`, "Importance"]}
                />
                <Bar dataKey="importance" fill="#6366f1" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 flex flex-col justify-between">
          <div>
            <h3 className="text-base font-semibold text-white flex items-center gap-2">
              <Database className="h-4 w-4 text-emerald-400" />
              System & Model Health
            </h3>
            <p className="mt-1 text-xs text-slate-400">Live runtime telemetry from FastAPI + PostgreSQL</p>

            <dl className="mt-5 space-y-3 text-sm">
              <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                <dt className="text-slate-400">API Status</dt>
                <dd className="font-medium text-emerald-400">{health?.status?.toUpperCase() || "UNKNOWN"}</dd>
              </div>
              <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                <dt className="text-slate-400">PostgreSQL</dt>
                <dd className="font-medium text-emerald-400">{health?.database || "—"}</dd>
              </div>
              <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                <dt className="text-slate-400">ML Pipeline</dt>
                <dd className="font-medium text-slate-200">{health?.model_loaded ? "Loaded" : "Not Loaded"}</dd>
              </div>
              <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                <dt className="text-slate-400">Selected Model</dt>
                <dd className="font-medium text-indigo-300">{best.model_name || "—"}</dd>
              </div>
              <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                <dt className="text-slate-400">Test RMSE</dt>
                <dd className="font-medium text-slate-200">{testMetrics.rmse ?? "—"} min</dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-slate-400">Test R²</dt>
                <dd className="font-medium text-slate-200">{testMetrics.r2 ?? "—"}</dd>
              </div>
            </dl>
          </div>

          <div className="mt-6 rounded-xl bg-slate-950/70 p-3 text-xs text-slate-400 border border-slate-800">
            Zero data leakage: chronological 70/15/15 split; test set held out during training and tuning.
          </div>
        </div>
      </div>
    </div>
  );
}
