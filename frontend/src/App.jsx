import { useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import CommandLayout from "./components/layout/CommandLayout";
import DashboardPage from "./pages/DashboardPage";
import AgentOperationsPage from "./pages/AgentOperationsPage";
import AnalyticsReportsPage from "./pages/AnalyticsReportsPage";
import CommandCenterPage from "./pages/CommandCenterPage";
import DemandForecastingPage from "./pages/DemandForecastingPage";
import FieldReportsPage from "./pages/FieldReportsPage";
import ImpactAssessmentPage from "./pages/ImpactAssessmentPage";
import IncidentWorkspacePage from "./pages/IncidentWorkspacePage";
import IncidentsPage from "./pages/IncidentsPage";
import InventoryPage from "./pages/InventoryPage";
import LiveMapPage from "./pages/LiveMapPage";
import LoginPage from "./pages/LoginPage";
import LogisticsOptimizationPage from "./pages/LogisticsOptimizationPage";
import ModulePlaceholderPage from "./pages/ModulePlaceholderPage";
import ScenarioSimulatorPage from "./pages/ScenarioSimulatorPage";
import SettingsPage from "./pages/SettingsPage";
import UsersPage from "./pages/UsersPage";
import VehiclesPage from "./pages/VehiclesPage";
import WarehousesPage from "./pages/WarehousesPage";
import { useAuthStore } from "./store/authStore";
import { useThemeStore } from "./store/themeStore";

function ProtectedRoute({ children }) {
  const accessToken = useAuthStore((s) => s.accessToken);
  if (!accessToken) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

export default function App() {
  const initTheme = useThemeStore((s) => s.initTheme);

  useEffect(() => {
    initTheme();
  }, [initTheme]);

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <CommandLayout />
            </ProtectedRoute>
          }
        >
          <Route index element={<DashboardPage />} />
          <Route path="incidents" element={<IncidentsPage />} />
          <Route path="incidents/:incidentId" element={<IncidentWorkspacePage />} />
          <Route path="command-center" element={<CommandCenterPage />} />
          <Route path="map" element={<LiveMapPage />} />
          <Route path="impact" element={<ImpactAssessmentPage />} />
          <Route path="demand" element={<DemandForecastingPage />} />
          <Route path="inventory" element={<InventoryPage />} />
          <Route path="warehouses" element={<WarehousesPage />} />
          <Route path="vehicles" element={<VehiclesPage />} />
          <Route path="optimization" element={<LogisticsOptimizationPage />} />
          <Route path="agents" element={<AgentOperationsPage />} />
          <Route path="scenarios" element={<ScenarioSimulatorPage />} />
          <Route path="field-reports" element={<FieldReportsPage />} />
          <Route path="analytics" element={<AnalyticsReportsPage />} />
          <Route path="users" element={<UsersPage />} />
          <Route path="settings" element={<SettingsPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
