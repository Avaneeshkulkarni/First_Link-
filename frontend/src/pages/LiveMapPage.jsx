import { useEffect, useState } from "react";
import { Database, Layers, RefreshCw } from "lucide-react";
import { geospatialApi, incidentsApi } from "../api/operations";
import DisasterMap from "../components/map/DisasterMap";

export default function LiveMapPage() {
  const [incidents, setIncidents] = useState([]);
  const [selectedIncidentId, setSelectedIncidentId] = useState("");
  const [layers, setLayers] = useState(null);
  const [roads, setRoads] = useState([]);
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [visibleLayers, setVisibleLayers] = useState({
    areas: true,
    observed_flood: true,
    predicted_flood: true,
    roads: true,
    warehouses: true,
    shelters: true,
  });

  const loadIncidents = async () => {
    const res = await incidentsApi.list({ page: 1, page_size: 50 });
    const items = res.items || [];
    setIncidents(items);
    if (items.length && !selectedIncidentId) {
      setSelectedIncidentId(items[0].id);
    }
  };

  const loadMapData = async (incId) => {
    if (!incId) return;
    setLoading(true);
    setError(null);
    try {
      const [layerData, roadData, srcData] = await Promise.all([
        geospatialApi.getIncidentLayers(incId),
        geospatialApi.getRoadAccessibility(incId),
        geospatialApi.listDataSources(),
      ]);
      setLayers(layerData);
      setRoads(roadData);
      setSources(srcData);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadIncidents().catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    if (selectedIncidentId) {
      loadMapData(selectedIncidentId);
    }
  }, [selectedIncidentId]);

  const handleSeedMaharashtra = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await geospatialApi.seedMaharashtra();
      await loadIncidents();
      setSelectedIncidentId(res.incident_id);
      await loadMapData(res.incident_id);
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  };

  const toggleLayer = (key) => {
    setVisibleLayers((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Live GIS Map & Flood Intelligence</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Observed vs. predicted flood extents, road accessibility, shelters, and depots.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={selectedIncidentId}
            onChange={(e) => setSelectedIncidentId(e.target.value)}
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
            onClick={handleSeedMaharashtra}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium disabled:opacity-50"
          >
            <RefreshCw className="w-4 h-4" />
            <span>Load Maharashtra Flood Demo</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-md bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3 p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs">
        <span className="inline-flex items-center gap-1 font-semibold text-slate-500">
          <Layers className="w-3.5 h-3.5" /> Layers:
        </span>
        {[
          { key: "areas", label: "Affected Areas" },
          { key: "observed_flood", label: "Observed Flood (Blue)" },
          { key: "predicted_flood", label: "Predicted Flood (Amber)" },
          { key: "roads", label: "Roads & Closures" },
          { key: "warehouses", label: "Warehouses" },
          { key: "shelters", label: "Shelters" },
        ].map((item) => (
          <label key={item.key} className="inline-flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={visibleLayers[item.key]}
              onChange={() => toggleLayer(item.key)}
            />
            <span>{item.label}</span>
          </label>
        ))}
      </div>

      <DisasterMap layers={layers} visibleLayers={visibleLayers} />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <h2 className="text-sm font-semibold mb-3">Road Accessibility Status</h2>
          <div className="space-y-2 text-xs">
            {roads.map((r) => (
              <div
                key={r.id}
                className="flex items-center justify-between p-2 rounded border border-slate-100 dark:border-slate-800"
              >
                <div>
                  <div className="font-medium">{r.name}</div>
                  <div className="text-slate-500">{r.reason}</div>
                </div>
                <span
                  className={`px-2 py-0.5 rounded font-semibold uppercase ${
                    r.is_accessible
                      ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                      : "bg-red-100 text-red-700 dark:bg-red-950 dark:text-red-300"
                  }`}
                >
                  {r.is_accessible ? "Passable" : "Blocked"}
                </span>
              </div>
            ))}
            {roads.length === 0 && <div className="text-slate-500">No road segments loaded.</div>}
          </div>
        </div>

        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <h2 className="text-sm font-semibold mb-3 inline-flex items-center gap-1.5">
            <Database className="w-4 h-4" /> Data-Source Registry & Provenance
          </h2>
          <div className="space-y-2 text-xs">
            {sources.map((s) => (
              <div
                key={s.id}
                className="flex items-center justify-between p-2 rounded border border-slate-100 dark:border-slate-800"
              >
                <div>
                  <div className="font-medium">{s.name}</div>
                  <div className="text-slate-500">
                    {s.dataset} • {s.update_frequency}
                  </div>
                </div>
                <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 uppercase">
                  {s.freshness_status}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
