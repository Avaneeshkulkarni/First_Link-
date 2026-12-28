import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import { incidentsApi } from "../api/operations";

export default function IncidentsPage() {
  const [incidents, setIncidents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    disaster_type: "flood",
    title: "",
    region_name: "",
    severity: "high",
    description: "",
    center_lat: 19.076,
    center_lon: 72.8777,
  });

  const load = () => {
    setLoading(true);
    incidentsApi
      .list({ page: 1, page_size: 50 })
      .then((res) => setIncidents(res.items || []))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError(null);
    try {
      await incidentsApi.create({
        ...form,
        center_lat: form.center_lat ? Number(form.center_lat) : null,
        center_lon: form.center_lon ? Number(form.center_lon) : null,
      });
      setForm({ ...form, title: "", description: "" });
      setShowForm(false);
      load();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold">Incident Management</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Track multi-disaster incidents across your organization&apos;s jurisdiction.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((v) => !v)}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium"
        >
          <Plus className="w-4 h-4" />
          <span>New Incident</span>
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-md bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {showForm && (
        <form
          onSubmit={handleCreate}
          className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 grid grid-cols-1 md:grid-cols-2 gap-4"
        >
          <div>
            <label className="block text-xs font-medium mb-1">Title</label>
            <input
              type="text"
              required
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="Panchganga River Flood Alert"
              className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Region</label>
            <input
              type="text"
              required
              value={form.region_name}
              onChange={(e) => setForm({ ...form, region_name: e.target.value })}
              className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Disaster Type</label>
            <select
              value={form.disaster_type}
              onChange={(e) => setForm({ ...form, disaster_type: e.target.value })}
              className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
            >
              <option value="flood">Flood (Active Module)</option>
              <option value="cyclone">Cyclone (Planned)</option>
              <option value="earthquake">Earthquake (Planned)</option>
              <option value="wildfire">Wildfire (Planned)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Severity</label>
            <select
              value={form.severity}
              onChange={(e) => setForm({ ...form, severity: e.target.value })}
              className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
            >
              <option value="low">Low</option>
              <option value="moderate">Moderate</option>
              <option value="high">High</option>
              <option value="critical">Critical</option>
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Center Latitude</label>
              <input
                type="number"
                step="any"
                value={form.center_lat}
                onChange={(e) => setForm({ ...form, center_lat: e.target.value })}
                className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Center Longitude</label>
              <input
                type="number"
                step="any"
                value={form.center_lon}
                onChange={(e) => setForm({ ...form, center_lon: e.target.value })}
                className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
              />
            </div>
          </div>
          <div className="md:col-span-2">
            <label className="block text-xs font-medium mb-1">Description</label>
            <textarea
              rows={2}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
            />
          </div>
          <div className="md:col-span-2 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="px-3 py-1.5 rounded-md border border-slate-300 dark:border-slate-700 text-sm"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-1.5 rounded-md bg-blue-600 text-white text-sm font-medium"
            >
              Create Incident
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <div className="text-sm text-slate-500">Loading incidents...</div>
      ) : incidents.length === 0 ? (
        <div className="p-8 text-center rounded-lg border border-dashed border-slate-300 dark:border-slate-700 text-sm text-slate-500">
          No incidents recorded yet. Click &quot;New Incident&quot; to create one.
        </div>
      ) : (
        <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Title</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Region</th>
                <th className="px-4 py-3">Severity</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {incidents.map((inc) => (
                <tr key={inc.id}>
                  <td className="px-4 py-3 font-medium">
                    <Link to={`/incidents/${inc.id}`} className="text-blue-600 dark:text-blue-400 hover:underline">
                      {inc.title}
                    </Link>
                    {inc.is_demo && (
                      <span className="ml-2 px-1.5 py-0.5 rounded text-[10px] bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300 uppercase">
                        Simulated Demo
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 uppercase text-xs">{inc.disaster_type}</td>
                  <td className="px-4 py-3 text-slate-500">{inc.region_name}</td>
                  <td className="px-4 py-3 uppercase text-xs font-semibold">{inc.severity}</td>
                  <td className="px-4 py-3 uppercase text-xs">{inc.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
