import { useEffect, useState } from "react";
import { CheckCircle2, Play, Scale } from "lucide-react";
import { approvalsApi, incidentsApi, optimizationApi } from "../api/operations";

export default function LogisticsOptimizationPage() {
  const [incidents, setIncidents] = useState([]);
  const [incidentId, setIncidentId] = useState("");
  const [mode, setMode] = useState("ortools");
  const [plans, setPlans] = useState([]);
  const [comparison, setComparison] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    incidentsApi
      .list({ page: 1, page_size: 50 })
      .then((res) => {
        const items = res.items || [];
        setIncidents(items);
        if (items.length) setIncidentId(items[0].id);
      })
      .catch((err) => setError(err.message));
  }, []);

  const loadPlans = (incId) => {
    if (!incId) return;
    optimizationApi
      .listPlans(incId)
      .then(setPlans)
      .catch((err) => setError(err.message));
  };

  useEffect(() => {
    loadPlans(incidentId);
  }, [incidentId]);

  const handleOptimize = async () => {
    if (!incidentId) return;
    setLoading(true);
    setError(null);
    try {
      await optimizationApi.optimize(incidentId, { mode });
      loadPlans(incidentId);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleCompare = async () => {
    if (!incidentId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await optimizationApi.compare(incidentId);
      setComparison(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleApprove = async (planId) => {
    try {
      await approvalsApi.approve(planId, "Approved by Incident Commander");
      loadPlans(incidentId);
    } catch (err) {
      setError(err.message);
    }
  };

  const latestPlan = plans[0];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Logistics Optimization (OR-Tools)</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Multi-commodity allocation respecting inventory, fleet capacity, and flood road closures.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={incidentId}
            onChange={(e) => setIncidentId(e.target.value)}
            className="px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
          >
            <option value="">Select incident</option>
            {incidents.map((inc) => (
              <option key={inc.id} value={inc.id}>
                {inc.title}
              </option>
            ))}
          </select>
          <select
            value={mode}
            onChange={(e) => setMode(e.target.value)}
            className="px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
          >
            <option value="ortools">OR-Tools Dynamic</option>
            <option value="nearest">Nearest Warehouse</option>
            <option value="priority">Manual Priority</option>
            <option value="static">Static (Ignores Closures)</option>
          </select>
          <button
            type="button"
            onClick={handleOptimize}
            disabled={loading || !incidentId}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium disabled:opacity-50"
          >
            <Play className="w-4 h-4" />
            <span>Optimize</span>
          </button>
          <button
            type="button"
            onClick={handleCompare}
            disabled={loading || !incidentId}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md border border-slate-300 dark:border-slate-700 text-sm font-medium disabled:opacity-50"
          >
            <Scale className="w-4 h-4" />
            <span>Compare 4 Strategies</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-md bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {comparison.length > 0 && (
        <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-sm font-semibold">
            Strategy Benchmark Comparison
          </div>
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-2.5">Strategy</th>
                <th className="px-4 py-2.5">Fulfillment</th>
                <th className="px-4 py-2.5">Unmet Critical</th>
                <th className="px-4 py-2.5">Distance (km)</th>
                <th className="px-4 py-2.5">Runtime (ms)</th>
                <th className="px-4 py-2.5">Route Safety</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {comparison.map((c) => (
                <tr key={c.mode}>
                  <td className="px-4 py-2.5 font-semibold uppercase text-xs">{c.mode}</td>
                  <td className="px-4 py-2.5">{c.fulfillment_pct}%</td>
                  <td className="px-4 py-2.5">{c.unmet_critical_demand.toLocaleString()}</td>
                  <td className="px-4 py-2.5">{c.total_distance_km}</td>
                  <td className="px-4 py-2.5">{c.execution_time_ms}</td>
                  <td className="px-4 py-2.5 text-xs text-slate-500">{c.route_feasibility_note}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {latestPlan && (
        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-sm font-semibold">{latestPlan.plan_name}</div>
              <div className="text-xs text-slate-500">
                Status: <span className="uppercase font-semibold">{latestPlan.status}</span> • Fulfillment:{" "}
                {latestPlan.fulfillment_pct}% • Distance: {latestPlan.total_distance_km} km
              </div>
            </div>
            {latestPlan.status !== "approved" && (
              <button
                type="button"
                onClick={() => handleApprove(latestPlan.id)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium"
              >
                <CheckCircle2 className="w-4 h-4" />
                <span>Approve Plan</span>
              </button>
            )}
          </div>

          {!latestPlan.is_feasible && (
            <div className="p-3 rounded bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-xs text-amber-800 dark:text-amber-300">
              {latestPlan.infeasibility_reason}
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 dark:bg-slate-800/60 uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-2">Warehouse</th>
                  <th className="px-3 py-2">Destination Area</th>
                  <th className="px-3 py-2">Commodity</th>
                  <th className="px-3 py-2">Allocated Qty</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {latestPlan.allocations.map((a) => (
                  <tr key={a.id}>
                    <td className="px-3 py-2">{a.warehouse_name}</td>
                    <td className="px-3 py-2">{a.area_name}</td>
                    <td className="px-3 py-2">{a.commodity_name}</td>
                    <td className="px-3 py-2 font-semibold">{a.quantity_allocated.toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
