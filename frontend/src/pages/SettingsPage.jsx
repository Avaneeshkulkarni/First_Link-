import { useEffect, useState } from "react";
import { disasterModulesApi, geospatialApi } from "../api/operations";

export default function SettingsPage() {
  const [modules, setModules] = useState([]);
  const [sources, setSources] = useState([]);

  useEffect(() => {
    disasterModulesApi.list().then(setModules).catch(() => {});
    geospatialApi.listDataSources().then(setSources).catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Platform Settings &amp; Registries</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Registered disaster modules and external data-source provenance.
        </p>
      </div>

      <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        <h2 className="text-sm font-semibold mb-3">Disaster Modules</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          {modules.map((m) => (
            <div key={m.disaster_type} className="p-3 rounded border border-slate-100 dark:border-slate-800 flex justify-between">
              <div>
                <div className="font-semibold">{m.display_name}</div>
                <div className="text-slate-500">Version {m.version}</div>
              </div>
              <span
                className={`px-2 py-0.5 rounded h-fit uppercase font-semibold ${
                  m.status === "active"
                    ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                    : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                }`}
              >
                {m.status}
              </span>
            </div>
          ))}
        </div>
      </div>

      <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        <h2 className="text-sm font-semibold mb-3">External Data-Source Registry</h2>
        <div className="space-y-2 text-xs">
          {sources.map((s) => (
            <div key={s.id} className="p-2.5 rounded border border-slate-100 dark:border-slate-800 flex justify-between">
              <div>
                <div className="font-medium">{s.name} — {s.dataset}</div>
                <div className="text-slate-500">{s.geographic_coverage} • {s.license}</div>
              </div>
              <span className="uppercase text-slate-400">{s.update_frequency}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
