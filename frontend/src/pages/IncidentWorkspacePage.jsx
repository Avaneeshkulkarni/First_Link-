import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { CheckCircle2, Play, RotateCw, XCircle } from "lucide-react";
import { incidentsApi } from "../api/operations";

const STAGE_LABELS = {
  detection: "1. Disaster Detection",
  impact_assessment: "2. Spatial Impact Assessment",
  demand_forecasting: "3. Demand Forecasting",
  logistics_optimization: "4. OR-Tools Optimization",
  agent_orchestration: "5. LangGraph 8-Agent Analysis",
  human_approval: "6. Commander Approval",
};

export default function IncidentWorkspacePage() {
  const { incidentId } = useParams();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const load = () => {
    setLoading(true);
    incidentsApi
      .getWorkspace(incidentId)
      .then(setData)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    const timer = setInterval(load, 8000);
    return () => clearInterval(timer);
  }, [incidentId]);

  const handleOrchestrate = async (retryStage = null) => {
    setBusy(true);
    setError(null);
    try {
      await incidentsApi.orchestrate(incidentId, retryStage ? { retry_from_stage: retryStage } : {});
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleDecide = async (decision) => {
    setBusy(true);
    setError(null);
    try {
      await incidentsApi.decideWorkflow(incidentId, decision, `Commander ${decision} from Workspace`);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  if (loading && !data) return <div className="text-sm text-slate-500">Loading Incident Workspace...</div>;
  if (!data) return <div className="text-sm text-red-500">{error || "Incident not found"}</div>;

  const { incident, workflow, impact_assessments, demand_forecasts, inventory_summary, response_plan, agent_run, approval, timeline } = data;
  const stages = workflow?.stages || {};

  return (
    <div className="space-y-6">
      {/* 1. Incident Overview */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-semibold">{incident.title}</h1>
            {incident.is_demo && (
              <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300 text-xs font-semibold uppercase">
                Simulated
              </span>
            )}
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {incident.region_name} • {incident.disaster_type.toUpperCase()} • Severity: {incident.severity.toUpperCase()} • Status: {incident.status.toUpperCase()}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => handleOrchestrate()}
            disabled={busy}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium disabled:opacity-50"
          >
            <Play className="w-4 h-4" />
            <span>{workflow ? "Re-Check / Continue Pipeline" : "Run Automated Pipeline"}</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-md bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {/* Pipeline Stage Tracker */}
      <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-3">
        <div className="flex justify-between items-center">
          <h2 className="text-sm font-semibold">Automated Response Pipeline Status</h2>
          <span className="text-xs uppercase font-semibold text-blue-600 dark:text-blue-400">
            {workflow?.status || "not_started"}
          </span>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-6 gap-2 text-xs">
          {Object.entries(STAGE_LABELS).map(([key, label]) => {
            const st = stages[key]?.status || "pending";
            const err = stages[key]?.error;
            return (
              <div key={key} className="p-2.5 rounded border border-slate-200 dark:border-slate-800 space-y-1">
                <div className="font-semibold">{label}</div>
                <div className="uppercase text-[10px] text-slate-500">{st}</div>
                {(st === "failed" || st === "blocked_missing_data") && (
                  <button
                    type="button"
                    onClick={() => handleOrchestrate(key)}
                    className="inline-flex items-center gap-1 text-[10px] text-blue-600 hover:underline"
                  >
                    <RotateCw className="w-3 h-3" /> Retry
                  </button>
                )}
                {err && <div className="text-[10px] text-red-500 truncate" title={err}>{err}</div>}
              </div>
            );
          })}
        </div>
      </div>

      {/* 8 & 9. Proposed Response Plan & Commander Approval */}
      {response_plan && (
        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-3">
          <div className="flex flex-wrap justify-between items-center gap-3">
            <div>
              <h2 className="text-sm font-semibold">Proposed Response Plan: {response_plan.plan_name}</h2>
              <div className="text-xs text-slate-500">
                Fulfillment: {response_plan.fulfillment_pct}% • Unmet Critical: {response_plan.unmet_critical_demand} • Distance: {response_plan.total_distance_km} km • Approval: <strong className="uppercase">{approval?.decision || response_plan.status}</strong>
              </div>
            </div>
            {workflow?.status === "awaiting_approval" && (
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => handleDecide("approved")}
                  disabled={busy}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium"
                >
                  <CheckCircle2 className="w-4 h-4" /> Approve Plan
                </button>
                <button
                  type="button"
                  onClick={() => handleDecide("rejected")}
                  disabled={busy}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-red-600 hover:bg-red-700 text-white text-xs font-medium"
                >
                  <XCircle className="w-4 h-4" /> Reject
                </button>
              </div>
            )}
          </div>
          {!response_plan.is_feasible && (
            <div className="p-2.5 rounded bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 text-xs text-amber-800 dark:text-amber-300">
              {response_plan.infeasibility_reason}
            </div>
          )}
        </div>
      )}

      {/* 7. AI Agent Analysis */}
      {agent_run && (
        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-2 text-xs">
          <div className="flex justify-between items-center">
            <h2 className="text-sm font-semibold">LangGraph 8-Agent Analysis</h2>
            <Link to="/agents" className="text-blue-600">Open Agents Page</Link>
          </div>
          {agent_run.final_brief && (
            <div className="p-2.5 rounded bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800">
              <strong>Executive Brief:</strong> {agent_run.final_brief}
            </div>
          )}
          <div className="text-slate-500">
            Executed nodes ({agent_run.events.length}): {agent_run.events.map((e) => e.node_name).join(" → ")}
          </div>
        </div>
      )}

      {/* 3, 4, 5. Impact, Demand & Inventory */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 text-xs">
        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <div className="flex justify-between mb-2">
            <h3 className="text-sm font-semibold">Impact Assessment</h3>
            <Link to="/impact" className="text-blue-600">Details</Link>
          </div>
          {impact_assessments.map((a) => (
            <div key={a.id} className="py-1 border-b border-slate-100 dark:border-slate-800">
              <strong>{a.area_name}</strong>: {a.affected_population.toLocaleString()} affected ({a.data_quality_flag})
            </div>
          ))}
          {impact_assessments.length === 0 && <div className="text-slate-500">Pending impact assessment.</div>}
        </div>

        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <div className="flex justify-between mb-2">
            <h3 className="text-sm font-semibold">Demand Forecasts</h3>
            <Link to="/demand" className="text-blue-600">Details</Link>
          </div>
          {demand_forecasts.slice(0, 6).map((f) => (
            <div key={f.id} className="py-1 border-b border-slate-100 dark:border-slate-800 flex justify-between">
              <span>{f.commodity_name}</span>
              <strong>{f.quantity_required.toLocaleString()} {f.unit}</strong>
            </div>
          ))}
          {demand_forecasts.length === 0 && <div className="text-slate-500">Pending demand forecast.</div>}
        </div>

        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <div className="flex justify-between mb-2">
            <h3 className="text-sm font-semibold">Warehouse Inventory</h3>
            <Link to="/inventory" className="text-blue-600">Manage</Link>
          </div>
          {inventory_summary.slice(0, 6).map((i, idx) => (
            <div key={idx} className="py-1 border-b border-slate-100 dark:border-slate-800 flex justify-between">
              <span>{i.warehouse_name} ({i.commodity_name})</span>
              <strong>{i.quantity_available} avail</strong>
            </div>
          ))}
          {inventory_summary.length === 0 && <div className="text-slate-500">No warehouse stock registered.</div>}
        </div>
      </div>

      {/* 10. Activity Timeline */}
      <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs">
        <h2 className="text-sm font-semibold mb-2">Incident Activity Timeline</h2>
        {timeline.map((t, idx) => (
          <div key={idx} className="py-1 text-slate-600 dark:text-slate-300">
            <span className="text-slate-400 mr-2">{new Date(t.timestamp).toLocaleString()}</span>
            {t.event}
          </div>
        ))}
      </div>
    </div>
  );
}
