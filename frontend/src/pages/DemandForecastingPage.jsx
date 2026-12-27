import { useEffect, useState } from "react";
import { BarChart3 } from "lucide-react";
import { demandApi, incidentsApi } from "../api/operations";

export default function DemandForecastingPage() {
  const [incidents, setIncidents] = useState([]);
  const [incidentId, setIncidentId] = useState("");
  const [modelType, setModelType] = useState("baseline");
  const [forecasts, setForecasts] = useState([]);
  const [metrics, setMetrics] = useState([]);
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
    Promise.all([demandApi.list(incidentId), demandApi.metrics()])
      .then(([fc, m]) => {
        setForecasts(fc);
        setMetrics(m);
      })
      .catch((err) => setError(err.message));
  }, [incidentId]);

  const handleForecast = async () => {
    if (!incidentId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await demandApi.forecast(incidentId, { model_type: modelType, horizon_days: 3 });
      setForecasts(data);
      const m = await demandApi.metrics();
      setMetrics(m);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Demand Forecasting</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Transparent baseline &amp; ML (XGBoost / LightGBM) commodity requirement estimates.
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
          <select
            value={modelType}
            onChange={(e) => setModelType(e.target.value)}
            className="px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
          >
            <option value="baseline">Baseline (Rule-Based)</option>
            <option value="xgboost">XGBoost Regressor</option>
            <option value="lightgbm">LightGBM Regressor</option>
          </select>
          <button
            type="button"
            onClick={handleForecast}
            disabled={loading || !incidentId}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium disabled:opacity-50"
          >
            <BarChart3 className="w-4 h-4" />
            <span>{loading ? "Forecasting..." : "Generate Forecast"}</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-md bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {metrics.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {metrics.map((m) => (
            <div
              key={m.model_type}
              className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs"
            >
              <div className="font-semibold uppercase text-blue-600 dark:text-blue-400">
                {m.model_type} Evaluation ({m.data_origin})
              </div>
              <div className="mt-2 flex gap-6">
                <span>MAE: {m.mae}</span>
                <span>RMSE: {m.rmse}</span>
                <span>Train N: {m.training_samples}</span>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Area</th>
              <th className="px-4 py-3">Commodity</th>
              <th className="px-4 py-3">Required Qty</th>
              <th className="px-4 py-3">95% Range</th>
              <th className="px-4 py-3">Priority</th>
              <th className="px-4 py-3">Model</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {forecasts.map((f) => (
              <tr key={f.id}>
                <td className="px-4 py-3 font-medium">{f.area_name}</td>
                <td className="px-4 py-3">{f.commodity_name}</td>
                <td className="px-4 py-3 font-semibold">
                  {f.quantity_required.toLocaleString()} {f.unit}
                </td>
                <td className="px-4 py-3 text-xs text-slate-500">
                  {f.confidence_interval_low.toLocaleString()} – {f.confidence_interval_high.toLocaleString()}
                </td>
                <td className="px-4 py-3">{f.priority_score}</td>
                <td className="px-4 py-3 uppercase text-xs">{f.forecast_type}</td>
              </tr>
            ))}
            {forecasts.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                  No demand forecasts yet. Select a model and click Generate Forecast.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
