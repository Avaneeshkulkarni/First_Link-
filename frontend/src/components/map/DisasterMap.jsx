import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

export default function DisasterMap({ layers, visibleLayers, onFeatureSelect }) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layerGroupRef = useRef(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current).setView([16.74, 74.45], 10);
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
    if (!group || !layers) return;
    group.clearLayers();

    if (visibleLayers.areas && layers.areas) {
      L.geoJSON(layers.areas, {
        style: { color: "#64748b", weight: 1.5, fillOpacity: 0.1 },
        onEachFeature: (feat, layer) => {
          const p = feat.properties;
          layer.bindPopup(
            `<strong>${p.name}</strong><br/>Pop: ${p.population?.toLocaleString()}<br/>Vulnerable: ${p.vulnerable_population?.toLocaleString()}`
          );
          layer.on("click", () => onFeatureSelect?.({ type: "area", properties: p }));
        },
      }).addTo(group);
    }

    if (visibleLayers.predicted_flood && layers.predicted_flood) {
      L.geoJSON(layers.predicted_flood, {
        style: { color: "#f59e0b", weight: 2, dashArray: "6 4", fillOpacity: 0.18 },
        onEachFeature: (feat, layer) => {
          const p = feat.properties;
          layer.bindPopup(
            `<strong>Predicted Flood</strong><br/>Depth: ${p.metric_value} ${p.unit}<br/>Origin: ${p.data_origin}`
          );
        },
      }).addTo(group);
    }

    if (visibleLayers.observed_flood && layers.observed_flood) {
      L.geoJSON(layers.observed_flood, {
        style: { color: "#2563eb", weight: 2, fillOpacity: 0.35 },
        onEachFeature: (feat, layer) => {
          const p = feat.properties;
          layer.bindPopup(
            `<strong>Observed Flood</strong><br/>Depth: ${p.metric_value} ${p.unit}<br/>Origin: ${p.data_origin}`
          );
        },
      }).addTo(group);
    }

    if (visibleLayers.roads && layers.roads) {
      L.geoJSON(layers.roads, {
        style: (feat) => ({
          color: feat.properties.is_accessible ? "#10b981" : "#ef4444",
          weight: feat.properties.is_accessible ? 3 : 4,
          dashArray: feat.properties.is_accessible ? null : "4 4",
        }),
        onEachFeature: (feat, layer) => {
          const p = feat.properties;
          layer.bindPopup(
            `<strong>${p.name}</strong><br/>Status: ${p.is_accessible ? "Passable" : "Blocked"}<br/>${p.reason}`
          );
          layer.on("click", () => onFeatureSelect?.({ type: "road", properties: p }));
        },
      }).addTo(group);
    }

    if (visibleLayers.warehouses && layers.warehouses) {
      L.geoJSON(layers.warehouses, {
        pointToLayer: (_, latlng) =>
          L.circleMarker(latlng, { radius: 7, color: "#0f172a", fillColor: "#8b5cf6", fillOpacity: 0.9, weight: 2 }),
        onEachFeature: (feat, layer) => {
          const p = feat.properties;
          layer.bindPopup(`<strong>Warehouse: ${p.name}</strong><br/>Code: ${p.code}<br/>Cap: ${p.capacity_tons}t`);
          layer.on("click", () => onFeatureSelect?.({ type: "warehouse", properties: p }));
        },
      }).addTo(group);
    }

    if (visibleLayers.shelters && layers.shelters) {
      L.geoJSON(layers.shelters, {
        pointToLayer: (_, latlng) =>
          L.circleMarker(latlng, { radius: 6, color: "#0f172a", fillColor: "#14b8a6", fillOpacity: 0.9, weight: 2 }),
        onEachFeature: (feat, layer) => {
          const p = feat.properties;
          layer.bindPopup(
            `<strong>Shelter: ${p.name}</strong><br/>Occupancy: ${p.current_occupancy} / ${p.capacity}`
          );
        },
      }).addTo(group);
    }

    // Dynamically fit map bounds to active incident features
    const bounds = L.latLngBounds([]);
    group.eachLayer((lyr) => {
      if (typeof lyr.getBounds === "function") {
        const b = lyr.getBounds();
        if (b.isValid()) bounds.extend(b);
      } else if (typeof lyr.getLatLng === "function") {
        bounds.extend(lyr.getLatLng());
      }
    });
    if (bounds.isValid() && mapRef.current) {
      mapRef.current.fitBounds(bounds, { padding: [30, 30], maxZoom: 12 });
    }
  }, [layers, visibleLayers]);

  return <div ref={containerRef} className="w-full h-[520px] rounded-lg border border-slate-200 dark:border-slate-800 z-0" />;
}
