import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { agentsApi, incidentsApi, optimizationApi } from "../api/operations";

export default function CommandCenterPage() {
  const [incidents, setIncidents] = useState([]);
  const [plans, setPlans] = useState([]);
  const [runs, setRuns] = useState([]);

  useEffect(() => {
    Promise.all([
      incidentsApi.list({ page: 1, page_size: 10 }),
      optimizationApi.listPlans(),
      agentsApi.listRuns(),
    ])
      .then(([inc, pl, rn]) => {
        setIncidents(inc.items || []);
        setPlans(pl || []);
        setRuns(rn || []);
      })
      .catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Incident Command Center</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Unified operational overview across active incidents, OR-Tools response plans, and AI agent runs.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <div className="flex justify-between items-center mb-3">
            <h2 className="text-sm font-semibold">Active Incidents</h2>
            <Link to="/incidents" className="text-xs text-blue-600 dark:text-blue-400">
              Manage
            </Link>
          </div>
          <div className="space-y-2 text-xs">
            {incidents.map((i) => (
              <div key={i.id} className="p-2 rounded border border-slate-100 dark:border-slate-800">
                <div className="font-medium">{i.title}</div>
                <div className="text-slate-500 uppercase">
                  {i.disaster_type} • {i.severity}
                </div>
              </div>
            ))}
            {incidents.length === 0 && <div className="text-slate-500">No active incidents.</div>}
          </div>
        </div>

        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <div className="flex justify-between items-center mb-3">
            <h2 className="text-sm font-semibold">Response Plans</h2>
            <Link to="/optimization" className="text-xs text-blue-600 dark:text-blue-400">
              Optimize
            </Link>
          </div>
          <div className="space-y-2 text-xs">
            {plans.map((p) => (
              <div key={p.id} className="p-2 rounded border border-slate-100 dark:border-slate-800">
                <div className="font-medium">{p.plan_name}</div>
                <div className="text-slate-500">
                  {p.fulfillment_pct}% fulfilled • <span className="uppercase">{p.status}</span>
                </div>
              </div>
            ))}
            {plans.length === 0 && <div className="text-slate-500">No response plans yet.</div>}
          </div>
        </div>

        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <div className="flex justify-between items-center mb-3">
            <h2 className="text-sm font-semibold">AI Agent Runs</h2>
            <Link to="/agents" className="text-xs text-blue-600 dark:text-blue-400">
              Inspect
            </Link>
          </div>
          <div className="space-y-2 text-xs">
            {runs.map((r) => (
              <div key={r.id} className="p-2 rounded border border-slate-100 dark:border-slate-800">
                <div className="font-medium uppercase">{r.status}</div>
                <div className="text-slate-500">Node: {r.current_node}</div>
              </div>
            ))}
            {runs.length === 0 && <div className="text-slate-500">No agent runs yet.</div>}
          </div>
        </div>
      </div>
    </div>
  );
}
