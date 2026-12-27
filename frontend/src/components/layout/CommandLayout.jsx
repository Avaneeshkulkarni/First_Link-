import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bot,
  Boxes,
  FileText,
  FlaskConical,
  LayoutDashboard,
  LogOut,
  Map,
  Moon,
  Route,
  Settings,
  ShieldAlert,
  Sun,
  Truck,
  Users,
  Warehouse,
} from "lucide-react";
import { useAuthStore } from "../../store/authStore";
import { useThemeStore } from "../../store/themeStore";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/incidents", label: "Incidents", icon: AlertTriangle },
  { to: "/command-center", label: "Command Center", icon: ShieldAlert },
  { to: "/map", label: "Live GIS Map", icon: Map },
  { to: "/impact", label: "Impact Assessment", icon: Activity },
  { to: "/demand", label: "Demand Forecast", icon: BarChart3 },
  { to: "/inventory", label: "Inventory", icon: Boxes },
  { to: "/warehouses", label: "Warehouses", icon: Warehouse },
  { to: "/vehicles", label: "Vehicles", icon: Truck },
  { to: "/optimization", label: "Logistics Opt.", icon: Route },
  { to: "/agents", label: "AI Agents", icon: Bot },
  { to: "/scenarios", label: "Scenario Sim", icon: FlaskConical },
  { to: "/field-reports", label: "Field Reports", icon: FileText },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
  { to: "/users", label: "Users & Org", icon: Users },
  { to: "/settings", label: "Settings", icon: Settings },
];

export default function CommandLayout() {
  const { user, logout } = useAuthStore();
  const { isDark, toggleTheme } = useThemeStore();
  const location = useLocation();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      <aside className="w-64 shrink-0 border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex flex-col">
        <div className="h-14 px-4 flex items-center gap-2.5 border-b border-slate-200 dark:border-slate-800">
          <ShieldAlert className="w-6 h-6 text-blue-600 dark:text-blue-400" />
          <div>
            <div className="font-semibold tracking-tight text-sm">DisasterMind</div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400">
              {user?.organization?.name || "Operations Center"}
            </div>
          </div>
        </div>

        <nav className="flex-1 overflow-y-auto p-2 space-y-0.5">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => {
            const active = location.pathname === to;
            return (
              <Link
                key={to}
                to={to}
                className={`flex items-center gap-2.5 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                  active
                    ? "bg-blue-600 text-white"
                    : "text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-200 dark:border-slate-800 text-xs">
          <div className="font-medium truncate">{user?.full_name}</div>
          <div className="text-slate-500 dark:text-slate-400 uppercase tracking-wider text-[10px] mt-0.5">
            {user?.role?.name || "viewer"}
          </div>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 px-6 border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex items-center justify-between">
          <div className="text-sm font-medium text-slate-600 dark:text-slate-300">
            Region: <span className="font-semibold text-slate-900 dark:text-white">{user?.organization?.region_code || "IN-MH"}</span>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle theme"
              className="p-2 rounded-md border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm font-medium border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <LogOut className="w-4 h-4" />
              <span>Sign out</span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-6 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
