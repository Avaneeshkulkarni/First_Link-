import apiClient from "./client";

export const incidentsApi = {
  list: (params) => apiClient.get("/incidents", { params }).then((r) => r.data),
  create: (payload) => apiClient.post("/incidents", payload).then((r) => r.data),
  update: (id, payload) => apiClient.patch(`/incidents/${id}`, payload).then((r) => r.data),
  listAreas: (id) => apiClient.get(`/incidents/${id}/areas`).then((r) => r.data),
  linkArea: (id, payload) => apiClient.post(`/incidents/${id}/areas`, payload).then((r) => r.data),
  listFieldReports: (id) => apiClient.get(`/incidents/${id}/field-reports`).then((r) => r.data),
  createFieldReport: (payload) => apiClient.post("/incidents/field-reports", payload).then((r) => r.data),
  verifyFieldReport: (id, status) =>
    apiClient.patch(`/incidents/field-reports/${id}/verify`, { verification_status: status }).then((r) => r.data),
  getWorkspace: (id) => apiClient.get(`/incidents/${id}/workspace`).then((r) => r.data),
  orchestrate: (id, params = {}) =>
    apiClient.post(`/incidents/${id}/orchestrate`, null, { params }).then((r) => r.data),
  decideWorkflow: (id, decision, comments = "") =>
    apiClient.post(`/incidents/${id}/workflow/decide`, null, { params: { decision, comments } }).then((r) => r.data),
};

export const disasterModulesApi = {
  list: () => apiClient.get("/disaster-modules").then((r) => r.data),
};

export const geospatialApi = {
  listAreas: (params) => apiClient.get("/geospatial/areas", { params }).then((r) => r.data),
  createArea: (payload) => apiClient.post("/geospatial/areas", payload).then((r) => r.data),
  listDataSources: () => apiClient.get("/geospatial/data-sources").then((r) => r.data),
  seedMaharashtra: () => apiClient.post("/geospatial/seed-maharashtra").then((r) => r.data),
  listExamples: () => apiClient.get("/geospatial/examples").then((r) => r.data),
  seedExample: (exampleKey) => apiClient.post(`/geospatial/seed-example/${exampleKey}`).then((r) => r.data),
  getIncidentLayers: (incidentId) =>
    apiClient.get(`/geospatial/incidents/${incidentId}/layers`).then((r) => r.data),
  getRoadAccessibility: (incidentId) =>
    apiClient.get(`/geospatial/incidents/${incidentId}/roads/accessibility`).then((r) => r.data),
  listObservations: (incidentId) =>
    apiClient.get(`/geospatial/incidents/${incidentId}/observations`).then((r) => r.data),
  ingestIncident: (incidentId, sources = null) =>
    apiClient
      .post(`/geospatial/incidents/${incidentId}/ingest`, null, {
        params: sources ? { sources } : {},
      })
      .then((r) => r.data),
  listAlerts: (incidentId) =>
    apiClient.get(`/geospatial/incidents/${incidentId}/alerts`).then((r) => r.data),
  acknowledgeAlert: (alertId) =>
    apiClient.patch(`/geospatial/alerts/${alertId}/acknowledge`).then((r) => r.data),
};

export const warehousesApi = {
  list: (params) => apiClient.get("/warehouses", { params }).then((r) => r.data),
  create: (payload) => apiClient.post("/warehouses", payload).then((r) => r.data),
  update: (id, payload) => apiClient.patch(`/warehouses/${id}`, payload).then((r) => r.data),
};

export const inventoryApi = {
  list: (params) => apiClient.get("/inventory", { params }).then((r) => r.data),
  listCommodities: () => apiClient.get("/inventory/commodities").then((r) => r.data),
  createCommodity: (payload) => apiClient.post("/inventory/commodities", payload).then((r) => r.data),
  createTransaction: (payload) => apiClient.post("/inventory/transactions", payload).then((r) => r.data),
  listTransactions: (params) => apiClient.get("/inventory/transactions", { params }).then((r) => r.data),
};

export const vehiclesApi = {
  list: () => apiClient.get("/vehicles").then((r) => r.data),
  create: (payload) => apiClient.post("/vehicles", payload).then((r) => r.data),
  update: (id, payload) => apiClient.patch(`/vehicles/${id}`, payload).then((r) => r.data),
};

export const impactApi = {
  assess: (incidentId) => apiClient.post(`/impact/incidents/${incidentId}/assess`).then((r) => r.data),
  list: (incidentId) => apiClient.get(`/impact/incidents/${incidentId}/assessments`).then((r) => r.data),
};

export const demandApi = {
  forecast: (incidentId, payload) =>
    apiClient.post(`/demand/incidents/${incidentId}/forecast`, payload).then((r) => r.data),
  list: (incidentId) => apiClient.get(`/demand/incidents/${incidentId}/forecasts`).then((r) => r.data),
  metrics: () => apiClient.get("/demand/models/metrics").then((r) => r.data),
};

export const optimizationApi = {
  optimize: (incidentId, payload) =>
    apiClient.post(`/optimization/incidents/${incidentId}/optimize`, payload).then((r) => r.data),
  compare: (incidentId) =>
    apiClient.post(`/optimization/incidents/${incidentId}/compare`).then((r) => r.data),
  listPlans: (incidentId) =>
    apiClient.get("/logistics/plans", { params: incidentId ? { incident_id: incidentId } : {} }).then((r) => r.data),
};

export const approvalsApi = {
  submit: (planId) => apiClient.post(`/approvals/${planId}/submit`).then((r) => r.data),
  approve: (planId, comments = "") => apiClient.post(`/approvals/${planId}/approve`, { comments }).then((r) => r.data),
  reject: (planId, comments = "") => apiClient.post(`/approvals/${planId}/reject`, { comments }).then((r) => r.data),
};

export const agentsApi = {
  runForIncident: (incidentId) => apiClient.post(`/agents/incidents/${incidentId}/run`).then((r) => r.data),
  listRuns: (incidentId) =>
    apiClient.get("/agents/runs", { params: incidentId ? { incident_id: incidentId } : {} }).then((r) => r.data),
  resumeRun: (runId, decision, comments = "") =>
    apiClient.post(`/agents/runs/${runId}/resume`, { decision, comments }).then((r) => r.data),
};

export const scenariosApi = {
  simulate: (incidentId, payload) =>
    apiClient.post(`/scenarios/incidents/${incidentId}/simulate`, payload).then((r) => r.data),
  list: (incidentId) => apiClient.get(`/scenarios/incidents/${incidentId}`).then((r) => r.data),
};

export const analyticsApi = {
  summary: (incidentId) => apiClient.get(`/analytics/incidents/${incidentId}/summary`).then((r) => r.data),
  sitrep: (incidentId) => apiClient.get(`/reports/incidents/${incidentId}/sitrep`).then((r) => r.data),
  auditLogs: () => apiClient.get("/reports/audit-logs").then((r) => r.data),
};

export const monitoringApi = {
  overview: (includeSimulated = true) =>
    apiClient.get("/monitoring/overview", { params: { include_simulated: includeSimulated } }).then((r) => r.data),
  seedDefaults: () => apiClient.post("/monitoring/regions/seed-defaults").then((r) => r.data),
  syncAll: () => apiClient.post("/monitoring/sync").then((r) => r.data),
  createRegion: (payload) => apiClient.post("/monitoring/regions", payload).then((r) => r.data),
  transitionState: (regionId, payload) =>
    apiClient.post(`/monitoring/regions/${regionId}/transition`, payload).then((r) => r.data),
  simulateLifecycle: (payload) => apiClient.post("/monitoring/simulate", payload).then((r) => r.data),
  resetSimulation: () => apiClient.post("/monitoring/simulate/reset").then((r) => r.data),
};
