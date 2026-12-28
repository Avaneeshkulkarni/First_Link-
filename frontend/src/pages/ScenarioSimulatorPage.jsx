import { useEffect, useState } from "react";
import { FlaskConical, RotateCcw } from "lucide-react";
import { incidentsApi, monitoringApi, scenariosApi } from "../api/operations";

export default function ScenarioSimulatorPage() {
  const [incidents, setIncidents] = useState([]);
  const [incidentId, setIncidentId] = useState("");
  const [scenarios, setScenarios] = useState([]);
  const [lifecycleType, setLifecycleType] = useState("increasing_rainfall");
  const [lifecycleResult, setLifecycleResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [form, setForm] = useState({
    name: "30% Warehouse Loss + Miraj Link Closure",
    closed_road_names: "Miraj-Shirol Link Road",
    warehouse_stock_loss_pct: 30,
    unavailable_vehicle_count: 1,
    demand_multiplier: 1.2,
    shelter_full_extra_tents: 200,
  });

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

  const loadScenarios = (incId) => {
    if (!incId) return;
    scenariosApi
      .list(incId)
      .then(setScenarios)
      .catch((err) => setError(err.message));
  };

  useEffect(() => {
    loadScenarios(incidentId);
  }, [incidentId]);

  const handleSimulate = async (e) => {
    e.preventDefault();
    if (!incidentId) return;
    setLoading(true);
    setError(null);
    try {
      await scenariosApi.simulate(incidentId, {
        name: form.name,
        closed_road_names: form.closed_road_names
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        warehouse_stock_loss_pct: Number(form.warehouse_stock_loss_pct),
        unavailable_vehicle_count: Number(form.unavailable_vehicle_count),
        demand_multiplier: Number(form.demand_multiplier),
        shelter_full_extra_tents: Number(form.shelter_full_extra_tents),
      });
      loadScenarios(incidentId);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleLifecycleSim = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await monitoringApi.simulateLifecycle({ scenario_type: lifecycleType });
      setLifecycleResult(res);
      const incRes = await incidentsApi.list({ page: 1, page_size: 50 });
      setIncidents(incRes.items || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleResetSim = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await monitoringApi.resetSimulation();
      setLifecycleResult(res);
      const incRes = await incidentsApi.list({ page: 1, page_size: 50 });
      setIncidents(incRes.items || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Scenario Simulator (Isolated What-If)</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Test hypothetical disruptions without modifying live inventory, fleet, or incident records.
          </p>
        </div>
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
      </div>

      {error && (
        <div className="p-3 rounded-md bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      <div className="p-4 rounded-lg border border-amber-300 dark:border-amber-800 bg-amber-50/40 dark:bg-amber-950/20 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-xs font-bold uppercase text-amber-700 dark:text-amber-400">
              Isolated Disaster Lifecycle Simulator (SIMULATED DATA)
            </div>
            <div className="text-xs text-slate-600 dark:text-slate-300">
              Inject controlled environmental observations (NORMAL → WARNING → ACTIVE_INCIDENT → RECOVERY) without affecting real data.
            </div>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={lifecycleType}
              onChange={(e) => setLifecycleType(e.target.value)}
              className="px-3 py-1.5 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
            >
              <option value="normal">Normal Conditions</option>
              <option value="increasing_rainfall">Increasing Rainfall (WARNING)</option>
              <option value="rising_river">Rising River Levels (WARNING)</option>
              <option value="flood">Flood Scenario (ACTIVE_INCIDENT)</option>
              <option value="cyclone">Cyclone Scenario (ACTIVE_INCIDENT)</option>
              <option value="landslide">Landslide Scenario (ACTIVE_INCIDENT)</option>
              <option value="multi_location">Multi-Location Flood</option>
              <option value="recovery">Post-Disaster Recovery (RECOVERY)</option>
            </select>
            <button
              type="button"
              onClick={handleLifecycleSim}
              disabled={loading}
              className="px-3.5 py-1.5 rounded-md bg-amber-600 hover:bg-amber-700 text-white text-sm font-medium disabled:opacity-50"
            >
              Trigger Simulation
            </button>
            <button
              type="button"
              onClick={handleResetSim}
              disabled={loading}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-md border border-slate-300 dark:border-slate-700 text-sm"
            >
              <RotateCcw className="w-3.5 h-3.5" /> Reset Sim
            </button>
          </div>
        </div>
        {lifecycleResult && (
          <pre className="text-[11px] p-2 rounded bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 overflow-x-auto">
            {JSON.stringify(lifecycleResult, null, 2)}
          </pre>
        )}
      </div>

      <form
        onSubmit={handleSimulate}
        className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 grid grid-cols-1 md:grid-cols-3 gap-4"
      >
        <div>
          <label className="block text-xs font-medium mb-1">Scenario Name</label>
          <input
            type="text"
            required
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Closed Roads/Bridges (comma-separated)</label>
          <input
            type="text"
            value={form.closed_road_names}
            onChange={(e) => setForm({ ...form, closed_road_names: e.target.value })}
            className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Warehouse Stock Loss (%)</label>
          <input
            type="number"
            min="0"
            max="100"
            value={form.warehouse_stock_loss_pct}
            onChange={(e) => setForm({ ...form, warehouse_stock_loss_pct: e.target.value })}
            className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Unavailable Vehicles</label>
          <input
            type="number"
            min="0"
            value={form.unavailable_vehicle_count}
            onChange={(e) => setForm({ ...form, unavailable_vehicle_count: e.target.value })}
            className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Severity Demand Multiplier</label>
          <input
            type="number"
            step="0.1"
            min="0.5"
            max="5"
            value={form.demand_multiplier}
            onChange={(e) => setForm({ ...form, demand_multiplier: e.target.value })}
            className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Shelter Full Extra Tents</label>
          <input
            type="number"
            min="0"
            value={form.shelter_full_extra_tents}
            onChange={(e) => setForm({ ...form, shelter_full_extra_tents: e.target.value })}
            className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
          />
        </div>
        <div className="md:col-span-3 flex justify-end">
          <button
            type="submit"
            disabled={loading || !incidentId}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium disabled:opacity-50"
          >
            <FlaskConical className="w-4 h-4" />
            <span>{loading ? "Simulating..." : "Run Isolated Simulation"}</span>
          </button>
        </div>
      </form>

      <div className="space-y-3">
        {scenarios.map((s) => {
          const m = s.comparison_metrics_json || {};
          return (
            <div
              key={s.id}
              className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-2"
            >
              <div className="font-semibold text-sm">{s.name}</div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                <div className="p-2.5 rounded bg-slate-50 dark:bg-slate-800/60">
                  Fulfillment: {m.baseline_fulfillment_pct}% → <strong>{m.simulated_fulfillment_pct}%</strong> (Δ{" "}
                  {m.fulfillment_delta_pct}%)
                </div>
                <div className="p-2.5 rounded bg-slate-50 dark:bg-slate-800/60">
                  Unmet Critical: {m.baseline_unmet_critical?.toLocaleString()} →{" "}
                  <strong>{m.simulated_unmet_critical?.toLocaleString()}</strong>
                </div>
                <div className="p-2.5 rounded bg-slate-50 dark:bg-slate-800/60">
                  Distance: {m.baseline_distance_km} km → <strong>{m.simulated_distance_km} km</strong> (Δ{" "}
                  {m.distance_delta_km} km)
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
