import React, { useEffect, useState } from "react";
import { fetchHealth, fetchMetrics, fetchVersion } from "./api/client";
import OverviewTab from "./components/OverviewTab";
import PredictTab from "./components/PredictTab";
import AnalyticsTab from "./components/AnalyticsTab";
import HistoryTab from "./components/HistoryTab";
import { LayoutDashboard, Calculator, BarChart3, History, Truck } from "lucide-react";

const TABS = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "predict", label: "Delivery Prediction", icon: Calculator },
  { id: "analytics", label: "Analytics", icon: BarChart3 },
  { id: "history", label: "Prediction History", icon: History },
];

export default function App() {
  const [activeTab, setActiveTab] = useState("overview");
  const [health, setHealth] = useState(null);
  const [version, setVersion] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [refreshSignal, setRefreshSignal] = useState(0);
  const [apiError, setApiError] = useState("");

  const loadDashboardData = async () => {
    try {
      const [h, v, m] = await Promise.all([fetchHealth(), fetchVersion(), fetchMetrics()]);
      setHealth(h);
      setVersion(v);
      setMetrics(m);
      setApiError("");
    } catch (err) {
      setApiError("Backend API is unreachable. Ensure FastAPI is running on port 8000.");
    }
  };

  useEffect(() => {
    loadDashboardData();
  }, [refreshSignal]);

  const handlePredicted = () => {
    setRefreshSignal((s) => s + 1);
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="sticky top-0 z-20 border-b border-slate-800/80 bg-slate-950/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 shadow-lg shadow-indigo-600/30">
              <Truck className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight text-white">
                AI Delivery Time Prediction
              </h1>
              <p className="text-xs text-slate-400">
                Track B • Classical ML Regression • FastAPI & PostgreSQL
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3 text-xs">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 font-medium ${
                health?.status === "ok"
                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                  : "border-rose-500/30 bg-rose-500/10 text-rose-300"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  health?.status === "ok" ? "bg-emerald-400" : "bg-rose-400"
                }`}
              />
              {health?.status === "ok" ? "API & DB Online" : "Connecting..."}
            </span>
            {version && (
              <span className="hidden sm:inline-block rounded-full border border-slate-700 bg-slate-900 px-3 py-1 text-slate-300">
                {version.best_model} ({version.model_version})
              </span>
            )}
          </div>
        </div>

        <nav className="mx-auto flex max-w-7xl gap-2 overflow-x-auto px-4 pb-3 sm:px-6">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-2 whitespace-nowrap rounded-xl px-4 py-2 text-sm font-medium transition cursor-pointer ${
                  active
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "text-slate-400 hover:bg-slate-900 hover:text-slate-200"
                }`}
              >
                <Icon className="h-4 w-4" />
                {tab.label}
              </button>
            );
          })}
        </nav>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {apiError && (
          <div className="mb-6 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
            {apiError}
          </div>
        )}

        {activeTab === "overview" && (
          <OverviewTab
            metrics={metrics}
            health={health}
            version={version}
            onNavigate={setActiveTab}
          />
        )}
        {activeTab === "predict" && <PredictTab onPredicted={handlePredicted} />}
        {activeTab === "analytics" && <AnalyticsTab metrics={metrics} />}
        {activeTab === "history" && <HistoryTab refreshSignal={refreshSignal} />}
      </main>
    </div>
  );
}
