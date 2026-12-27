import { useEffect, useState } from "react";
import { incidentsApi } from "../api/operations";

export default function FieldReportsPage() {
  const [incidents, setIncidents] = useState([]);
  const [selectedIncidentId, setSelectedIncidentId] = useState("");
  const [reports, setReports] = useState([]);
  const [error, setError] = useState(null);
  const [form, setForm] = useState({
    title: "",
    description: "",
    report_type: "situation",
    urgency: "high",
  });

  useEffect(() => {
    incidentsApi
      .list({ page: 1, page_size: 50 })
      .then((res) => {
        const items = res.items || [];
        setIncidents(items);
        if (items.length) setSelectedIncidentId(items[0].id);
      })
      .catch((err) => setError(err.message));
  }, []);

  const loadReports = (incId) => {
    if (!incId) return;
    incidentsApi
      .listFieldReports(incId)
      .then(setReports)
      .catch((err) => setError(err.message));
  };

  useEffect(() => {
    loadReports(selectedIncidentId);
  }, [selectedIncidentId]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    try {
      await incidentsApi.createFieldReport({
        incident_id: selectedIncidentId,
        ...form,
      });
      setForm({ ...form, title: "", description: "" });
      loadReports(selectedIncidentId);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleVerify = async (reportId, status) => {
    setError(null);
    try {
      await incidentsApi.verifyFieldReport(reportId, status);
      loadReports(selectedIncidentId);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold">Field Reports</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Ground responder observations and verification queue.
          </p>
        </div>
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
      </div>

      {error && (
        <div className="p-3 rounded-md bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {selectedIncidentId && (
        <form
          onSubmit={handleSubmit}
          className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 grid grid-cols-1 md:grid-cols-3 gap-3"
        >
          <input
            type="text"
            required
            placeholder="Report title"
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            className="px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
          />
          <select
            value={form.report_type}
            onChange={(e) => setForm({ ...form, report_type: e.target.value })}
            className="px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
          >
            <option value="situation">Situation</option>
            <option value="road_closure">Road Closure</option>
            <option value="shelter_need">Shelter Need</option>
            <option value="medical">Medical</option>
          </select>
          <select
            value={form.urgency}
            onChange={(e) => setForm({ ...form, urgency: e.target.value })}
            className="px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
          >
            <option value="low">Low</option>
            <option value="moderate">Moderate</option>
            <option value="high">High</option>
            <option value="critical">Critical</option>
          </select>
          <textarea
            rows={2}
            required
            placeholder="Detailed field observation..."
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            className="md:col-span-2 px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
          />
          <button type="submit" className="px-4 py-2 rounded-md bg-blue-600 text-white text-sm font-medium self-end">
            Submit Report
          </button>
        </form>
      )}

      <div className="space-y-3">
        {reports.map((r) => (
          <div
            key={r.id}
            className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex justify-between items-start gap-4"
          >
            <div>
              <div className="font-medium">{r.title}</div>
              <p className="text-sm text-slate-600 dark:text-slate-300 mt-1">{r.description}</p>
              <div className="text-xs text-slate-400 mt-2 uppercase">
                {r.report_type} • Urgency: {r.urgency} • Status: {r.verification_status}
              </div>
            </div>
            {r.verification_status === "pending" && (
              <div className="flex gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => handleVerify(r.id, "verified")}
                  className="px-2.5 py-1 rounded bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium"
                >
                  Verify
                </button>
                <button
                  type="button"
                  onClick={() => handleVerify(r.id, "rejected")}
                  className="px-2.5 py-1 rounded bg-red-600 hover:bg-red-700 text-white text-xs font-medium"
                >
                  Reject
                </button>
              </div>
            )}
          </div>
        ))}
        {reports.length === 0 && (
          <div className="p-6 text-center rounded-lg border border-dashed border-slate-300 dark:border-slate-700 text-sm text-slate-500">
            No field reports for this incident yet.
          </div>
        )}
      </div>
    </div>
  );
}
