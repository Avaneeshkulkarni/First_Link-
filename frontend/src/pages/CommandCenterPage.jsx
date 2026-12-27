import { useEffect, useState } from "react";
import { AlertTriangle, Bell, Database, Radio, RefreshCw } from "lucide-react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { analyticsApi, geospatialApi, incidentsApi } from "../api/operations";

export default function CommandCenterPage() {
  const [incidents, setIncidents] = useState([]);
  const [incidentId, setIncidentId] = useState("");
  const [summary, setSummary] = useState(null);
  const [observations, setObservations] = useState([]);
  const [sources, setSources] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [wsConnected, setWsConnected] = useState(false);
  const [ingesting, setIngesting] = useState(false);
  const [error, setError] = useState(null);

  const loadIncidentContext = async (incId) => {
    if (!incId) return;
    try {
      const [sum, obs, src, al] = await Promise.all([
        analyticsApi.summary(incId),
        geospatialApi.listObservations(incId),
        geospatialApi.listDataSources(),
        geospatialApi.listAlerts(incId),
      ]);
      setSummary(sum);
      setObservations(obs || []);
      setSources(src || []);
      setAlerts(al || []);
    } catch (err) {
      setError(err.message);
    }
  };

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

  useEffect(() => {
    if (!incidentId) return;
    loadIncidentContext(incidentId);

    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${proto}//${window.location.host}/api/v1/ws/incidents/${incidentId}`;
    let ws;
    try {
      ws = new WebSocket(wsUrl);
      ws.onopen = () => setWsConnected(true);
      ws.onclose = () => setWsConnected(false);
      ws.onmessage = () => loadIncidentContext(incidentId);
    } catch {
      setWsConnected(false);
    }
    return () => {
      if (ws) ws.close();
    };
  }, [incidentId]);

  const handleIngestLive = async () => {
    if (!incidentId) return;
    setIngesting(true);
    setError(null);
    try {
      await geospatialApi.ingestIncident(incidentId);
      await loadIncidentContext(incidentId);
    } catch (err) {
      setError(err.message);
    } finally {
      setIngesting(false);
    }
  };

  const handleAck = async (alertId) => {
    await geospatialApi.acknowledgeAlert(alertId);
    loadIncidentContext(incidentId);
  };

  const selectedIncident = incidents.find((i) => i.id === incidentId);
  const rainSeries = observations
    .filter((o) => o.metric_name.includes("precipitation") || o.metric_name.includes("rainfall"))
    .slice(0, 20)
    .reverse()
    .map((o) => ({
      time: new Date(o.observed_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      value: o.metric_value,
      origin: o.data_origin,
    }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-semibold">Multi-Incident Command Center</h1>
            <span
              className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium ${
                wsConnected
                  ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                  : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
              }`}
            >
              <Radio className="w-3 h-3" /> {wsConnected ? "Live WS" : "Polling"}
            </span>
          </div>
          {selectedIncident?.is_demo && (
            <div className="text-xs text-amber-600 dark:text-amber-400 font-medium mt-0.5">
              SIMULATED DEMO SCENARIO — Synthetic observations are clearly isolated from live feeds.
            </div>
          )}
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
                {inc.title} {inc.is_demo ? "[DEMO]" : ""}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={handleIngestLive}
            disabled={ingesting || !incidentId}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${ingesting ? "animate-spin" : ""}`} />
            <span>{ingesting ? "Syncing..." : "Ingest Live Data"}</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-md bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
            <div className="text-xs text-slate-500">Affected Population</div>
            <div className="text-2xl font-semibold mt-1">{summary.population_affected?.toLocaleString()}</div>
          </div>
          <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
            <div className="text-xs text-slate-500">Resources Available</div>
            <div className="text-2xl font-semibold mt-1">{summary.resources_available?.toLocaleString()}</div>
          </div>
          <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
            <div className="text-xs text-slate-500">Demand Fulfillment</div>
            <div className="text-2xl font-semibold mt-1">{summary.demand_fulfillment_pct}%</div>
          </div>
          <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
            <div className="text-xs text-slate-500">Active Alerts</div>
            <div className="text-2xl font-semibold mt-1">
              {alerts.filter((a) => !a.is_acknowledged).length}
            </div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <h2 className="text-sm font-semibold mb-3">Rainfall &amp; Precipitation Time Series</h2>
          {rainSeries.length > 0 ? (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={rainSeries}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                  <XAxis dataKey="time" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="value" name="mm/h" stroke="#2563eb" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="text-xs text-slate-500 py-8 text-center">
              No rainfall observations yet. Click &quot;Ingest Live Data&quot; to fetch Open-Meteo &amp; configured feeds.
            </div>
          )}
        </div>

        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <h2 className="text-sm font-semibold mb-3 inline-flex items-center gap-1.5">
            <Bell className="w-4 h-4" /> Threshold Alerts
          </h2>
          <div className="space-y-2 max-h-56 overflow-y-auto text-xs">
            {alerts.map((a) => (
              <div
                key={a.id}
                className="p-2.5 rounded border border-slate-100 dark:border-slate-800 flex items-center justify-between gap-2"
              >
                <div>
                  <span className="font-semibold uppercase text-red-600 dark:text-red-400 mr-1.5">
                    [{a.severity}]
                  </span>
                  <span>{a.message}</span>
                </div>
                {!a.is_acknowledged && (
                  <button
                    type="button"
                    onClick={() => handleAck(a.id)}
                    className="px-2 py-1 rounded bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 text-[11px]"
                  >
                    Acknowledge
                  </button>
                )}
              </div>
            ))}
            {alerts.length === 0 && <div className="text-slate-500">No threshold alerts triggered.</div>}
          </div>
        </div>
      </div>

      <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        <h2 className="text-sm font-semibold mb-3 inline-flex items-center gap-1.5">
          <Database className="w-4 h-4" /> External Data-Source Health &amp; Freshness
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          {sources.map((s) => (
            <div key={s.id} className="p-3 rounded border border-slate-100 dark:border-slate-800 space-y-1">
              <div className="flex justify-between items-center">
                <span className="font-semibold">{s.name}</span>
                <span
                  className={`px-1.5 py-0.5 rounded uppercase text-[10px] font-semibold ${
                    s.connector_status === "active"
                      ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                      : "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                  }`}
                >
                  {s.connector_status}
                </span>
              </div>
              <div className="text-slate-500">
                Freshness: {s.freshness_status} • Every {s.refresh_interval_minutes}m
              </div>
              <div className="text-slate-400">
                Last sync: {s.last_synced_at ? new Date(s.last_synced_at).toLocaleString() : "Never"}
              </div>
              {s.last_error && (
                <div className="text-[11px] text-amber-600 dark:text-amber-400 truncate" title={s.last_error}>
                  <AlertTriangle className="w-3 h-3 inline mr-1" />
                  {s.last_error}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
