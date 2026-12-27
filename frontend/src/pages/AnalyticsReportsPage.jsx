import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { analyticsApi, incidentsApi } from "../api/operations";

export default function AnalyticsReportsPage() {
  const [incidents, setIncidents] = useState([]);
  const [incidentId, setIncidentId] = useState("");
  const [summary, setSummary] = useState(null);
  const [auditLogs, setAuditLogs] = useState([]);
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
    analyticsApi.auditLogs().then(setAuditLogs).catch(() => {});
  }, []);

  useEffect(() => {
    if (!incidentId) return;
    analyticsApi
      .summary(incidentId)
      .then(setSummary)
      .catch((err) => setError(err.message));
  }, [incidentId]);

  const downloadSitrep = async () => {
    if (!incidentId) return;
    const data = await analyticsApi.sitrep(incidentId);
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `sitrep-${incidentId}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Response Analytics &amp; Reports</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Operational KPIs, fulfillment metrics, situation reports, and audit logs.
          </p>
        </div>
        <div className="flex items-center gap-2">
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
          <button
            type="button"
            onClick={downloadSitrep}
            disabled={!incidentId}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium disabled:opacity-50"
          >
            <Download className="w-4 h-4" />
            <span>Export SitRep (JSON)</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-md bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          {[
            { label: "Population Affected", value: summary.population_affected?.toLocaleString() },
            { label: "Total Demand", value: summary.total_demand?.toLocaleString() },
            { label: "Resources Available", value: summary.resources_available?.toLocaleString() },
            { label: "Resources Allocated", value: summary.resources_allocated?.toLocaleString() },
            { label: "Fulfillment", value: `${summary.demand_fulfillment_pct}%` },
            { label: "Unmet Critical", value: summary.unmet_critical_demand?.toLocaleString() },
            { label: "Est. Delivery Time", value: `${summary.estimated_delivery_time_min} min` },
            { label: "Transport Distance", value: `${summary.transportation_distance_km} km` },
            { label: "Vehicle Utilization", value: `${summary.vehicle_utilization_pct}%` },
            { label: "High-Risk Pop", value: summary.high_risk_population?.toLocaleString() },
          ].map((k) => (
            <div
              key={k.label}
              className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900"
            >
              <div className="text-[11px] text-slate-500">{k.label}</div>
              <div className="text-lg font-semibold mt-1">{k.value}</div>
            </div>
          ))}
        </div>
      )}

      <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        <h2 className="text-sm font-semibold mb-3">Recent Security &amp; Operations Audit Logs</h2>
        <div className="space-y-1.5 text-xs">
          {auditLogs.slice(0, 12).map((l) => (
            <div key={l.id} className="flex justify-between py-1.5 border-b border-slate-100 dark:border-slate-800">
              <span className="font-mono">{l.action}</span>
              <span className="text-slate-500">{l.resource_type}</span>
              <span className="text-slate-400">{new Date(l.created_at).toLocaleString()}</span>
            </div>
          ))}
          {auditLogs.length === 0 && <div className="text-slate-500">No audit logs visible for your role.</div>}
        </div>
      </div>
    </div>
  );
}
