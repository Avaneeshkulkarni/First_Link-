import { useEffect, useState } from "react";
import { disasterModulesApi, incidentsApi, vehiclesApi, warehousesApi } from "../api/operations";
import { useAuthStore } from "../store/authStore";

export default function DashboardPage() {
  const { user } = useAuthStore();
  const [stats, setStats] = useState({ incidents: 0, warehouses: 0, vehicles: 0, modules: [] });

  useEffect(() => {
    Promise.all([
      incidentsApi.list({ page: 1, page_size: 1 }),
      warehousesApi.list({ page: 1, page_size: 1 }),
      vehiclesApi.list(),
      disasterModulesApi.list(),
    ])
      .then(([inc, wh, veh, mods]) => {
        setStats({
          incidents: inc.total || 0,
          warehouses: wh.total || 0,
          vehicles: veh.length || 0,
          modules: mods || [],
        });
      })
      .catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Operations Dashboard</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Organization: {user?.organization?.name} ({user?.organization?.region_code})
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {[
          { label: "Total Incidents", value: stats.incidents, note: "Active & historical" },
          { label: "Warehouses", value: stats.warehouses, note: "Registered depots" },
          { label: "Fleet Vehicles", value: stats.vehicles, note: "Tracked units" },
          {
            label: "Disaster Modules",
            value: stats.modules.filter((m) => m.status === "active").length + " / " + stats.modules.length,
            note: "Flood active; 3 planned",
          },
        ].map((card) => (
          <div
            key={card.label}
            className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900"
          >
            <div className="text-xs font-medium text-slate-500 dark:text-slate-400">{card.label}</div>
            <div className="text-2xl font-semibold mt-1">{card.value}</div>
            <div className="text-[11px] text-slate-400 mt-1">{card.note}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
