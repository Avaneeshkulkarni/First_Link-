import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Activity, AlertTriangle, Database, Globe, RefreshCw, ShieldAlert } from "lucide-react";
import { monitoringApi, warehousesApi } from "../api/operations";
import { useAuthStore } from "../store/authStore";

const STATE_COLORS = {
  NORMAL: "#10b981",
  WARNING: "#f59e0b",
  ACTIVE_INCIDENT: "#ef4444",
  RECOVERY: "#3b82f6",
  UNKNOWN: "#64748b",
};

const STALE_THRESHOLD_MS = 2 * 60 * 60 * 1000;

function formatAge(isoString) {
  if (!isoString) return "No data";
  const ts = new Date(isoString).getTime();
  if (Number.isNaN(ts)) return "No data";
  const diffMs = Math.max(0, Date.now() - ts);
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return "Just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 48) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

function getDataStatusBadge(isSimulated, timestamp) {
  if (isSimulated) {
    return {
      label: "SIMULATED",
      className: "bg-amber-100 dark:bg-amber-950 text-amber-800 dark:text-amber-300",
    };
  }
  if (!timestamp) {
    return {
      label: "STALE",
      className: "bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300",
    };
  }
  const ts = new Date(timestamp).getTime();
  if (Number.isNaN(ts) || Date.now() - ts > STALE_THRESHOLD_MS) {
    return {
      label: "STALE",
      className: "bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300",
    };
  }
  return {
    label: "LIVE",
    className: "bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300",
  };
}

export default function DashboardPage() {
  const { user } = useAuthStore();
  const [overview, setOverview] = useState(null);
  const [warehouses, setWarehouses] = useState([]);
  const [includeSimulated, setIncludeSimulated] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState(null);

  const mapContainerRef = useRef(null);
  const mapRef = useRef(null);
  const layerGroupRef = useRef(null);

  const loadData = async (simFlag = includeSimulated) => {
    try {
      const [ov, wh] = await Promise.all([
        monitoringApi.overview(simFlag),
        warehousesApi.list({ page: 1, page_size: 50 }),
      ]);
      setOverview(ov);
      setWarehouses(wh.items || []);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadData(includeSimulated);
    const intervalId = setInterval(() => {
      loadData(includeSimulated);
    }, 60000);
    return () => clearInterval(intervalId);
  }, [includeSimulated]);

  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;
    const map = L.map(mapContainerRef.current).setView([20.5937, 78.9629], 5);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(map);
    layerGroupRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = layerGroupRef.current;
    if (!group || !overview) return;
    group.clearLayers();
    const bounds = L.latLngBounds([]);

    (overview.regions || []).forEach((r) => {
      const color = STATE_COLORS[r.disaster_state] || "#64748b";
      const rain = r.metrics?.precipitation_1h_mm?.value ?? "—";
      const q = r.metrics?.river_discharge_m3s?.value ?? "—";
      const marker = L.circleMarker([r.center_lat, r.center_lon], {
        radius: 10,
        color: "#0f172a",
        fillColor: color,
        fillOpacity: 0.85,
        weight: 2,
      }).bindPopup(
        `<strong>${r.name}</strong> ${r.is_simulated ? "[SIMULATED]" : ""}<br/>State: ${r.disaster_state}<br/>Rain (1h): ${rain} mm/h<br/>River Q: ${q} m³/s`
      );
      marker.addTo(group);
      bounds.extend([r.center_lat, r.center_lon]);
    });

    warehouses.forEach((w) => {
      const m = L.circleMarker([w.lat, w.lon], {
        radius: 6,
        color: "#0f172a",
        fillColor: "#8b5cf6",
        fillOpacity: 0.9,
        weight: 2,
      }).bindPopup(`<strong>Warehouse: ${w.name}</strong><br/>Status: ${w.status}`);
      m.addTo(group);
      bounds.extend([w.lat, w.lon]);
    });

    if (bounds.isValid() && mapRef.current) {
      mapRef.current.fitBounds(bounds, { padding: [30, 30], maxZoom: 8 });
    }
  }, [overview, warehouses]);

  const handleSeedAndSync = async () => {
    setSyncing(true);
    setError(null);
    try {
      await monitoringApi.seedDefaults();
      await monitoringApi.syncAll();
      await loadData(includeSimulated);
    } catch (err) {
      setError(err.message);
    } finally {
      setSyncing(false);
    }
  };

  const kpis = overview?.kpis || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Continuous Monitoring Command Center</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {user?.organization?.name} • Live environmental &amp; multi-hazard risk intelligence
          </p>
        </div>
        <div className="flex items-center gap-3">
          <label className="inline-flex items-center gap-1.5 text-xs cursor-pointer">
            <input
              type="checkbox"
              checked={includeSimulated}
              onChange={(e) => setIncludeSimulated(e.target.checked)}
            />
            <span>Show Simulated Regions</span>
          </label>
          <button
            type="button"
            onClick={handleSeedAndSync}
            disabled={syncing}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${syncing ? "animate-spin" : ""}`} />
            <span>{syncing ? "Syncing Feeds..." : "Sync Live Monitoring"}</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-md bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {/* A. Live Monitoring Overview */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        {[
          { label: "Monitored Regions", value: kpis.monitored_regions ?? 0 },
          { label: "Elevated Risk Regions", value: kpis.elevated_risk_regions ?? 0 },
          { label: "Active Alerts", value: kpis.active_alerts ?? 0 },
          { label: "Healthy Feeds", value: `${kpis.healthy_feeds ?? 0} / ${kpis.total_feeds ?? 0}` },
          {
            label: "Last Sync",
            value: kpis.last_successful_sync
              ? `${new Date(kpis.last_successful_sync).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} (${formatAge(kpis.last_successful_sync)})`
              : "Never (Unknown)",
          },
        ].map((c) => (
          <div
            key={c.label}
            className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900"
          >
            <div className="text-xs text-slate-500">{c.label}</div>
            <div className="text-xl font-semibold mt-1">{c.value}</div>
          </div>
        ))}
      </div>

      {/* B. Interactive Monitoring GIS Map & D. Developing Threats */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <div className="flex items-center justify-between mb-2">
            <h2 className="text-sm font-semibold inline-flex items-center gap-1.5">
              <Globe className="w-4 h-4" /> Monitored Regions &amp; Warehouses
            </h2>
            <span className="text-[11px] text-slate-400">Green=Normal • Amber=Warning • Red=Incident • Grey=Unknown • Purple=Depot</span>
          </div>
          <div ref={mapContainerRef} className="w-full h-72 rounded border border-slate-200 dark:border-slate-800 z-0" />
        </div>

        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <h2 className="text-sm font-semibold mb-3 inline-flex items-center gap-1.5">
            <AlertTriangle className="w-4 h-4 text-amber-500" /> Developing Threats
          </h2>
          <div className="space-y-2.5 max-h-72 overflow-y-auto text-xs">
            {(overview?.developing_threats || []).map((t, idx) => (
              <div key={idx} className="p-2.5 rounded border border-amber-200 dark:border-amber-900/60 bg-amber-50/50 dark:bg-amber-950/20">
                <div className="flex justify-between font-semibold">
                  <span>
                    {t.region_name} — {t.hazard_type.replace("_", " ").toUpperCase()}
                  </span>
                  <span>{t.risk_score}/100</span>
                </div>
                <div className="text-slate-600 dark:text-slate-300 mt-1">
                  {t.contributing_factors?.join(" • ")}
                </div>
                {t.is_simulated && (
                  <span className="inline-block mt-1 px-1.5 py-0.5 rounded bg-amber-200 dark:bg-amber-900 text-[10px] font-semibold">
                    SIMULATED DATA
                  </span>
                )}
              </div>
            ))}
            {(overview?.developing_threats || []).length === 0 && (
              <div className="text-slate-500 py-6 text-center">
                {(overview?.regions || []).length === 0 || (overview?.regions || []).every((r) => r.disaster_state === "UNKNOWN")
                  ? "Unknown — No fresh observations ingested yet. Click \"Sync Live Monitoring\" to fetch data."
                  : "No deteriorating threats detected among monitored regions with fresh data."}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* C. Regional Risk Intelligence */}
      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-sm font-semibold inline-flex items-center gap-1.5">
          <Activity className="w-4 h-4" /> Regional Multi-Hazard Risk Intelligence
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/60 uppercase text-slate-500">
              <tr>
                <th className="px-4 py-2.5">Region</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">Hazard</th>
                <th className="px-4 py-2.5">Risk</th>
                <th className="px-4 py-2.5">Trend</th>
                <th className="px-4 py-2.5">Classification</th>
                <th className="px-4 py-2.5">Data Age</th>
                <th className="px-4 py-2.5">Contributing Factors</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {(overview?.regional_risks || []).slice(0, 18).map((r, idx) => {
                const badge = getDataStatusBadge(r.is_simulated, r.assessed_at);
                return (
                  <tr key={idx}>
                    <td className="px-4 py-2.5 font-medium">{r.region_name}</td>
                    <td className="px-4 py-2.5">
                      <span className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${badge.className}`}>
                        {badge.label}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 uppercase">{r.hazard_type.replace("_", " ")}</td>
                    <td className="px-4 py-2.5 font-semibold uppercase">
                      {r.risk_level} ({r.risk_score})
                    </td>
                    <td className="px-4 py-2.5 uppercase">{r.trend}</td>
                    <td className="px-4 py-2.5 uppercase text-slate-500">{r.classification}</td>
                    <td className="px-4 py-2.5 text-slate-500">{formatAge(r.assessed_at)}</td>
                    <td className="px-4 py-2.5 text-slate-500">{r.contributing_factors?.join(", ")}</td>
                  </tr>
                );
              })}
              {(overview?.regional_risks || []).length === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-6 text-center text-slate-500">
                    Unknown — No fresh observations ingested yet. Click &quot;Sync Live Monitoring&quot; to seed monitored Indian regions and ingest Open-Meteo &amp; GloFAS data.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* F. Data & System Health */}
      <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        <h2 className="text-sm font-semibold mb-3 inline-flex items-center gap-1.5">
          <Database className="w-4 h-4" /> Data Feed &amp; System Health
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs">
          {(overview?.data_sources || []).map((s) => (
            <div key={s.id} className="p-3 rounded border border-slate-100 dark:border-slate-800">
              <div className="flex justify-between font-semibold">
                <span>{s.name}</span>
                <span className="uppercase text-[10px]">{s.connector_status}</span>
              </div>
              <div className="text-slate-500 mt-1">Freshness: {s.freshness_status}</div>
              <div className="text-slate-400">
                {s.last_synced_at ? new Date(s.last_synced_at).toLocaleTimeString() : "Not synced"}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
