import { useEffect, useState } from "react";
import { Bot, CheckCircle2, Play, XCircle } from "lucide-react";
import { agentsApi, incidentsApi } from "../api/operations";

export default function AgentOperationsPage() {
  const [incidents, setIncidents] = useState([]);
  const [incidentId, setIncidentId] = useState("");
  const [runs, setRuns] = useState([]);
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

  const loadRuns = (incId) => {
    if (!incId) return;
    agentsApi
      .listRuns(incId)
      .then(setRuns)
      .catch((err) => setError(err.message));
  };

  useEffect(() => {
    loadRuns(incidentId);
  }, [incidentId]);

  const handleRun = async () => {
    if (!incidentId) return;
    setLoading(true);
    setError(null);
    try {
      await agentsApi.runForIncident(incidentId);
      loadRuns(incidentId);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleResume = async (runId, decision) => {
    setLoading(true);
    setError(null);
    try {
      await agentsApi.resumeRun(runId, decision, `Commander ${decision} via Command UI`);
      loadRuns(incidentId);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const latest = runs[0];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">AI Agent Operations (LangGraph)</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            8-agent orchestrated pipeline with deterministic tool calling and mandatory human approval.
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
            onClick={handleRun}
            disabled={loading || !incidentId}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium disabled:opacity-50"
          >
            <Play className="w-4 h-4" />
            <span>{loading ? "Running..." : "Launch 8-Agent Pipeline"}</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-md bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {latest && (
        <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <Bot className="w-5 h-5 text-blue-600 dark:text-blue-400" />
              <div>
                <div className="text-sm font-semibold">
                  Run Status: <span className="uppercase">{latest.status}</span>
                </div>
                <div className="text-xs text-slate-500">
                  Current Node: {latest.current_node} • Checkpoint: {latest.checkpoint_id}
                </div>
              </div>
            </div>

            {latest.status === "waiting_approval" && (
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => handleResume(latest.id, "approved")}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium"
                >
                  <CheckCircle2 className="w-4 h-4" />
                  <span>Approve &amp; Finalize</span>
                </button>
                <button
                  type="button"
                  onClick={() => handleResume(latest.id, "rejected")}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-red-600 hover:bg-red-700 text-white text-xs font-medium"
                >
                  <XCircle className="w-4 h-4" />
                  <span>Reject Plan</span>
                </button>
              </div>
            )}
          </div>

          {latest.state_snapshot?.final_brief && (
            <div className="p-3 rounded-md bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800 text-sm">
              <strong>Executive Brief:</strong> {latest.state_snapshot.final_brief}
            </div>
          )}

          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase text-slate-500">Execution Audit Trail</div>
            {latest.events?.map((ev) => (
              <div
                key={ev.id}
                className="p-3 rounded border border-slate-100 dark:border-slate-800 text-xs flex flex-col gap-1"
              >
                <div className="flex justify-between font-medium">
                  <span>
                    {ev.node_name} <span className="text-slate-400">({ev.tool_name})</span>
                  </span>
                  <span className="text-slate-400">{ev.duration_ms} ms</span>
                </div>
                <pre className="text-[11px] text-slate-600 dark:text-slate-300 overflow-x-auto">
                  {JSON.stringify(ev.output_summary)}
                </pre>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
