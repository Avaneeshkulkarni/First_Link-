import { render, screen, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import DashboardPage from "../DashboardPage";

vi.mock("leaflet", () => {
  const mapObj = {
    setView: vi.fn().mockReturnThis(),
    fitBounds: vi.fn(),
    remove: vi.fn(),
  };
  const layerGroupObj = {
    addTo: vi.fn().mockReturnThis(),
    clearLayers: vi.fn(),
  };
  return {
    default: {
      map: vi.fn(() => mapObj),
      tileLayer: vi.fn(() => ({ addTo: vi.fn() })),
      layerGroup: vi.fn(() => layerGroupObj),
      latLngBounds: vi.fn(() => ({
        extend: vi.fn(),
        isValid: vi.fn(() => false),
      })),
      circleMarker: vi.fn(() => ({
        bindPopup: vi.fn().mockReturnThis(),
        addTo: vi.fn().mockReturnThis(),
      })),
    },
  };
});

const mockGetOverview = vi.fn();
const mockGetWarehouses = vi.fn();

vi.mock("../../api/operations", () => ({
  monitoringApi: {
    overview: (...args) => mockGetOverview(...args),
    seedDefaults: vi.fn(),
    syncAll: vi.fn(),
  },
  warehousesApi: {
    list: (...args) => mockGetWarehouses(...args),
  },
}));

vi.mock("../../store/authStore", () => ({
  useAuthStore: () => ({ user: { organization: { name: "MHSDMA" } } }),
}));

describe("DashboardPage", () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    mockGetWarehouses.mockResolvedValue([]);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.clearAllMocks();
  });

  it("shows Unknown empty state when no regional risks exist", async () => {
    mockGetOverview.mockResolvedValue({
      kpis: { monitored_regions: 0, elevated_risk_regions: 0, active_alerts: 0, healthy_feeds: 0, total_feeds: 0 },
      regions: [],
      developing_threats: [],
      regional_risks: [],
      data_sources: [],
    });

    render(<DashboardPage />);

    await waitFor(() => {
      expect(screen.getAllByText(/Unknown — No fresh observations ingested yet/i).length).toBeGreaterThan(0);
    });
  });

  it("shows LIVE, SIMULATED, and STALE badges and auto-reloads every 60s", async () => {
    const nowIso = new Date().toISOString();
    const staleIso = new Date(Date.now() - 5 * 60 * 60 * 1000).toISOString();

    mockGetOverview.mockResolvedValue({
      kpis: {
        monitored_regions: 3,
        elevated_risk_regions: 1,
        active_alerts: 1,
        healthy_feeds: 2,
        total_feeds: 3,
        last_successful_sync: nowIso,
      },
      regions: [],
      developing_threats: [],
      regional_risks: [
        {
          region_name: "Sangli",
          hazard_type: "flood",
          risk_level: "low",
          risk_score: 10,
          trend: "stable",
          classification: "observed",
          is_simulated: false,
          assessed_at: nowIso,
          contributing_factors: ["No significant flood drivers"],
        },
        {
          region_name: "SimDistrict",
          hazard_type: "flood",
          risk_level: "high",
          risk_score: 80,
          trend: "rising",
          classification: "simulated",
          is_simulated: true,
          assessed_at: nowIso,
          contributing_factors: ["Simulated heavy rain"],
        },
        {
          region_name: "OldRegion",
          hazard_type: "flood",
          risk_level: "unknown",
          risk_score: 0,
          trend: "unknown",
          classification: "observed",
          is_simulated: false,
          assessed_at: staleIso,
          contributing_factors: ["No fresh data"],
        },
      ],
      data_sources: [],
    });

    render(<DashboardPage />);

    await waitFor(() => {
      expect(screen.getByText("LIVE")).toBeInTheDocument();
      expect(screen.getByText("SIMULATED")).toBeInTheDocument();
      expect(screen.getByText("STALE")).toBeInTheDocument();
    });

    expect(mockGetOverview).toHaveBeenCalledTimes(1);

    await vi.advanceTimersByTimeAsync(60000);
    await waitFor(() => {
      expect(mockGetOverview).toHaveBeenCalledTimes(2);
    });
  });
});
