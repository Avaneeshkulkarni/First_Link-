import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Activity } from "lucide-react";
import { impactApi, incidentsApi } from "../api/operations";

export default function ImpactAssessmentPage() {
  const [incidents, setIncidents] = useState([]);
  const [incidentId, setIncidentId] = useState("");
  const [assessments, setAssessments] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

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
    impactApi
      .list(incidentId)
      .then(setAssessments)
      .catch((err) => setError(err.message));
  }, [incidentId]);

  const handleAssess = async () => {
    if (!incidentId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await impactApi.assess(incidentId);
      setAssessments(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const totalAffected = assessments.reduce((s, a) => s + a.affected_population, 0);
  const totalHighRisk = assessments.reduce((s, a) => s + a.high_risk_population, 0);
  const totalFloodedSqkm = assessments.reduce((s, a) => s + a.flooded_area_sqkm, 0);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Impact Assessment</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Spatial population exposure, high-risk settlements, and data-quality indicators.
          </p>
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
                {inc.title}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={handleAssess}
            disabled={loading || !incidentId}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium disabled:opacity-50"
          >
            <Activity className="w-4 h-4" />
            <span>{loading ? "Assessing..." : "Run Impact Assessment"}</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-md bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <div className="text-xs text-slate-500">Estimated Affected Population</div>
          <div className="text-2xl font-semibold mt-1">{totalAffected.toLocaleString()}</div>
        </div>
        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <div className="text-xs text-slate-500">High-Risk / Vulnerable Population</div>
          <div className="text-2xl font-semibold mt-1">{totalHighRisk.toLocaleString()}</div>
        </div>
        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <div className="text-xs text-slate-500">Estimated Flooded Footprint</div>
          <div className="text-2xl font-semibold mt-1">{totalFloodedSqkm.toFixed(1)} km²</div>
        </div>
      </div>

      {assessments.length > 0 && (
        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <h2 className="text-sm font-semibold mb-3">Affected Population by Area</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={assessments}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                <XAxis dataKey="area_name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="affected_population" name="Affected" fill="#2563eb" />
                <Bar dataKey="high_risk_population" name="High-Risk" fill="#ef4444" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Area</th>
              <th className="px-4 py-3">Affected Pop</th>
              <th className="px-4 py-3">High-Risk Pop</th>
              <th className="px-4 py-3">Flooded (km²)</th>
              <th className="px-4 py-3">Confidence</th>
              <th className="px-4 py-3">Data Quality</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {assessments.map((a) => (
              <tr key={a.id}>
                <td className="px-4 py-3 font-medium">{a.area_name}</td>
                <td className="px-4 py-3">{a.affected_population.toLocaleString()}</td>
                <td className="px-4 py-3">{a.high_risk_population.toLocaleString()}</td>
                <td className="px-4 py-3">{a.flooded_area_sqkm}</td>
                <td className="px-4 py-3">{Math.round(a.confidence_score * 100)}%</td>
                <td className="px-4 py-3 uppercase text-xs">{a.data_quality_flag}</td>
              </tr>
            ))}
            {assessments.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                  No assessments yet. Run Impact Assessment above.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
