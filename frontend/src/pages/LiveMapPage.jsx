import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Database, ExternalLink, Layers, RefreshCw } from "lucide-react";
import { geospatialApi, impactApi, incidentsApi, inventoryApi, monitoringApi } from "../api/operations";
import DisasterMap from "../components/map/DisasterMap";

export default function LiveMapPage() {
  const [mode, setMode] = useState("incident"); // "regional" | "incident"
  const [incidents, setIncidents] = useState([]);
  const [selectedIncidentId, setSelectedIncidentId] = useState("");
  const [layers, setLayers] = useState(null);
  const [roads, setRoads] = useState([]);
  const [sources, setSources] = useState([]);
  const [impacts, setImpacts] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [regionalOverview, setRegionalOverview] = useState(null);
  const [selectedFeature, setSelectedFeature] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [examples, setExamples] = useState([]);
  const [selectedExample, setSelectedExample] = useState("assam_brahmaputra");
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
    } else if (items.length === 0) {
      setMode("regional");
    }
  };

  const loadMapData = async (incId) => {
    if (!incId) return;
    setLoading(true);
    setError(null);
    try {
      const [layerData, roadData, srcData, impData, invData] = await Promise.all([
        geospatialApi.getIncidentLayers(incId),
        geospatialApi.getRoadAccessibility(incId),
        geospatialApi.listDataSources(),
        impactApi.list(incId),
        inventoryApi.list(),
      ]);
      setLayers(layerData);
      setRoads(roadData);
      setSources(srcData);
      setImpacts(impData || []);
      setInventory(invData || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const loadRegionalLayers = async () => {
    setLoading(true);
    try {
      const ov = await monitoringApi.overview(true);
      setRegionalOverview(ov);
      setSources(ov.data_sources || []);
      const regionFeatures = (ov.regions || []).map((r) => ({
        type: "Feature",
        geometry: { type: "Point", coordinates: [r.center_lon, r.center_lat] },
        properties: {
          id: r.id,
          name: r.name,
          population: r.population || 0,
          disaster_state: r.disaster_state,
          is_simulated: r.is_simulated,
        },
      }));
      setLayers({
        areas: { type: "FeatureCollection", features: regionFeatures },
        observed_flood: { type: "FeatureCollection", features: [] },
        predicted_flood: { type: "FeatureCollection", features: [] },
        roads: { type: "FeatureCollection", features: [] },
        warehouses: { type: "FeatureCollection", features: [] },
        shelters: { type: "FeatureCollection", features: [] },
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadIncidents().catch((err) => setError(err.message));
    geospatialApi.listExamples().then((list) => {
      if (Array.isArray(list) && list.length > 0) {
        setExamples(list);
        setSelectedExample(list[0].key);
      }
    }).catch(() => {});
  }, []);

  useEffect(() => {
    if (mode === "regional") {
      loadRegionalLayers();
    } else if (selectedIncidentId) {
      loadMapData(selectedIncidentId);
    }
  }, [mode, selectedIncidentId]);

  const handleSeedMaharashtra = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await geospatialApi.seedMaharashtra();
      await loadIncidents();
      setMode("incident");
      setSelectedIncidentId(res.incident_id);
      await loadMapData(res.incident_id);
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  };

  const handleSeedRealExample = async () => {
    if (!selectedExample) return;
    setLoading(true);
    setError(null);
    try {
      const res = await geospatialApi.seedExample(selectedExample);
      await loadIncidents();
      setMode("incident");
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
          <h1 className="text-xl font-semibold">Operational GIS Map</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Switch between Regional Monitoring and Active Incident operations; click map features to inspect live data.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-md border border-slate-300 dark:border-slate-700 overflow-hidden text-xs">
            <button
              type="button"
              onClick={() => setMode("regional")}
              className={`px-3 py-2 font-medium ${mode === "regional" ? "bg-blue-600 text-white" : "bg-white dark:bg-slate-900"}`}
            >
              Regional Monitoring
            </button>
            <button
              type="button"
              onClick={() => setMode("incident")}
              className={`px-3 py-2 font-medium ${mode === "incident" ? "bg-blue-600 text-white" : "bg-white dark:bg-slate-900"}`}
            >
              Active Incident
            </button>
          </div>

          {mode === "incident" && (
            <>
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
              {selectedIncidentId && (
                <Link
                  to={`/incidents/${selectedIncidentId}`}
                  className="inline-flex items-center gap-1 px-3 py-2 rounded-md border border-blue-600 text-blue-600 dark:text-blue-400 text-xs font-medium"
                >
                  <span>Open Workspace</span>
                  <ExternalLink className="w-3.5 h-3.5" />
                </Link>
              )}
            </>
          )}

          <div className="inline-flex items-center gap-1.5">
            <select
              value={selectedExample}
              onChange={(e) => setSelectedExample(e.target.value)}
              className="px-2.5 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
            >
              {examples.map((ex) => (
                <option key={ex.key} value={ex.key}>
                  {ex.title}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={handleSeedRealExample}
              disabled={loading || !selectedExample}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-md bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium disabled:opacity-50"
            >
              <Database className="w-3.5 h-3.5" />
              <span>Load Real-Data Example</span>
            </button>
          </div>

          <button
            type="button"
            onClick={handleSeedMaharashtra}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium disabled:opacity-50"
          >
            <RefreshCw className="w-4 h-4" />
            <span>Load Sangli Demo</span>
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
          { key: "areas", label: mode === "regional" ? "Monitored Regions" : "Affected Areas" },
          { key: "observed_flood", label: "Observed Flood" },
          { key: "predicted_flood", label: "Predicted Flood" },
          { key: "roads", label: "Roads & Closures" },
          { key: "warehouses", label: "Warehouses" },
          { key: "shelters", label: "Shelters" },
        ].map((item) => (
          <label key={item.key} className="inline-flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={visibleLayers[item.key]} onChange={() => toggleLayer(item.key)} />
            <span>{item.label}</span>
          </label>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2">
          <DisasterMap layers={layers} visibleLayers={visibleLayers} onFeatureSelect={setSelectedFeature} />
        </div>

        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-3 text-xs">
          <h2 className="text-sm font-semibold">Feature Inspector</h2>
          {!selectedFeature && (
            <p className="text-slate-500">
              Click any affected area, warehouse, road segment, or monitored region on the map to inspect its live operational data.
            </p>
          )}
          {selectedFeature?.type === "area" && (
            <div className="space-y-2">
              <div className="font-semibold text-sm">{selectedFeature.properties.name}</div>
              {(() => {
                const imp = impacts.find((a) => a.area_id === selectedFeature.properties.id);
                if (imp) {
                  return (
                    <div className="p-2.5 rounded bg-slate-50 dark:bg-slate-800 space-y-1">
                      <div>Affected Pop: <strong>{imp.affected_population.toLocaleString()}</strong></div>
                      <div>High-Risk Pop: <strong>{imp.high_risk_population.toLocaleString()}</strong></div>
                      <div>Flooded Area: {imp.flooded_area_sqkm} km²</div>
                      <div>Quality: {imp.data_quality_flag}</div>
                    </div>
                  );
                }
                const reg = regionalOverview?.regions?.find((r) => r.id === selectedFeature.properties.id);
                if (reg) {
                  return (
                    <div className="p-2.5 rounded bg-slate-50 dark:bg-slate-800 space-y-1">
                      <div>State: <strong className="uppercase">{reg.disaster_state}</strong></div>
                      <div>1h Rain: {reg.metrics?.precipitation_1h_mm?.value ?? "—"} mm/h</div>
                      <div>GloFAS Q: {reg.metrics?.river_discharge_m3s?.value ?? "—"} m³/s</div>
                    </div>
                  );
                }
                return <div className="text-slate-500">No impact assessment run yet for this area.</div>;
              })()}
            </div>
          )}
          {selectedFeature?.type === "warehouse" && (
            <div className="space-y-2">
              <div className="font-semibold text-sm">{selectedFeature.properties.name}</div>
              <div className="text-slate-500">Status: {selectedFeature.properties.status} • Capacity: {selectedFeature.properties.capacity_tons}t</div>
              <div className="space-y-1">
                {inventory
                  .filter((i) => i.warehouse_id === selectedFeature.properties.id)
                  .map((i) => (
                    <div key={i.id} className="flex justify-between p-1.5 rounded bg-slate-50 dark:bg-slate-800">
                      <span>{i.commodity?.name}</span>
                      <strong>{i.quantity_available} avail / {i.quantity_reserved} res</strong>
                    </div>
                  ))}
              </div>
            </div>
          )}
          {selectedFeature?.type === "road" && (
            <div className="space-y-2">
              <div className="font-semibold text-sm">{selectedFeature.properties.name}</div>
              <div>Status: <strong>{selectedFeature.properties.is_accessible ? "Passable" : "Blocked"}</strong></div>
              <div>Reason: {selectedFeature.properties.reason}</div>
              <div>Flood Depth: {selectedFeature.properties.observed_flood_depth_m}m (threshold {selectedFeature.properties.flood_threshold_m}m)</div>
            </div>
          )}
        </div>
      </div>

      <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        <h2 className="text-sm font-semibold mb-3 inline-flex items-center gap-1.5">
          <Database className="w-4 h-4" /> Data-Source Registry &amp; Provenance
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-2 text-xs">
          {sources.map((s) => (
            <div key={s.id} className="flex items-center justify-between p-2 rounded border border-slate-100 dark:border-slate-800">
              <span className="font-medium">{s.name}</span>
              <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 uppercase">{s.freshness_status}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
