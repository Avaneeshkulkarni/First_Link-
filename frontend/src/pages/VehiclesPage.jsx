import { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { vehiclesApi } from "../api/operations";

export default function VehiclesPage() {
  const [vehicles, setVehicles] = useState([]);
  const [error, setError] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    registration_no: "",
    vehicle_type: "truck",
    capacity_kg: 5000,
    capacity_m3: 20,
  });

  const load = () => {
    vehiclesApi
      .list()
      .then(setVehicles)
      .catch((err) => setError(err.message));
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError(null);
    try {
      await vehiclesApi.create({
        ...form,
        capacity_kg: Number(form.capacity_kg),
        capacity_m3: Number(form.capacity_m3),
      });
      setShowForm(false);
      setForm({ ...form, registration_no: "" });
      load();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold">Vehicle Management</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Track fleet capacity and operational availability.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((v) => !v)}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium"
        >
          <Plus className="w-4 h-4" />
          <span>Register Vehicle</span>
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
          className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 grid grid-cols-1 md:grid-cols-4 gap-3 items-end"
        >
          <div>
            <label className="block text-xs font-medium mb-1">Registration No.</label>
            <input
              type="text"
              required
              value={form.registration_no}
              onChange={(e) => setForm({ ...form, registration_no: e.target.value })}
              placeholder="MH-09-DM-1042"
              className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Type</label>
            <select
              value={form.vehicle_type}
              onChange={(e) => setForm({ ...form, vehicle_type: e.target.value })}
              className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
            >
              <option value="truck">Truck</option>
              <option value="pickup">Pickup</option>
              <option value="boat">Rescue Boat</option>
              <option value="ambulance">Ambulance</option>
              <option value="van">Van</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Capacity (kg)</label>
            <input
              type="number"
              min="100"
              required
              value={form.capacity_kg}
              onChange={(e) => setForm({ ...form, capacity_kg: e.target.value })}
              className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
            />
          </div>
          <button type="submit" className="px-4 py-2 rounded-md bg-blue-600 text-white text-sm font-medium">
            Save Vehicle
          </button>
        </form>
      )}

      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Registration</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">Capacity (kg / m³)</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {vehicles.map((v) => (
              <tr key={v.id}>
                <td className="px-4 py-3 font-mono text-xs">{v.registration_no}</td>
                <td className="px-4 py-3 uppercase text-xs">{v.vehicle_type}</td>
                <td className="px-4 py-3">
                  {v.capacity_kg} kg / {v.capacity_m3} m³
                </td>
                <td className="px-4 py-3 uppercase text-xs">{v.status}</td>
              </tr>
            ))}
            {vehicles.length === 0 && (
              <tr>
                <td colSpan={4} className="px-4 py-6 text-center text-slate-500">
                  No vehicles registered yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
