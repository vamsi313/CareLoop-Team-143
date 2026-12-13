import React, { useMemo, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import { apiFetch } from "@/api/client";
import {
  Activity,
  BarChart3,
  Bell,
  CalendarClock,
  CheckSquare,
  FileSpreadsheet,
  FlaskConical,
  HeartHandshake,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Search,
  ShieldCheck,
  Sliders,
  Sparkles,
  Sun,
  Users,
  Waypoints,
  X,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { useTheme } from "@/contexts/ThemeContext";
import { useReducedMotion } from "@/contexts/ReducedMotionContext";
import { ROLE_LABELS } from "@/lib/tiers";

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  roles: string[];
}

const NAV_ITEMS: NavItem[] = [
  {
    to: "/app",
    label: "Home",
    icon: LayoutDashboard,
    roles: ["student", "mentor", "counsellor", "financial_aid", "hostel_warden", "admin"],
  },
  {
    to: "/app/onboarding",
    label: "Consent & Onboarding",
    icon: ShieldCheck,
    roles: ["student"],
  },
  {
    to: "/app/alerts",
    label: "Alert Center",
    icon: Bell,
    roles: ["mentor", "counsellor", "financial_aid", "hostel_warden", "admin"],
  },
  {
    to: "/app/students",
    label: "Students",
    icon: Users,
    roles: ["mentor", "counsellor", "financial_aid", "hostel_warden", "admin"],
  },
  {
    to: "/app/followups",
    label: "Follow-ups",
    icon: CalendarClock,
    roles: ["mentor", "counsellor", "financial_aid", "hostel_warden"],
  },
  {
    to: "/app/import",
    label: "Data Import",
    icon: FileSpreadsheet,
    roles: ["admin"],
  },
  {
    to: "/app/analytics",
    label: "Analytics",
    icon: BarChart3,
    roles: ["counsellor", "admin"],
  },
  {
    to: "/app/evaluation",
    label: "Evaluation Lab",
    icon: FlaskConical,
    roles: ["counsellor", "admin"],
  },
  {
    to: "/app/rules",
    label: "Rules & Thresholds",
    icon: Sliders,
    roles: ["admin"],
  },
  {
    to: "/app/users-consent",
    label: "Roles & Consent",
    icon: CheckSquare,
    roles: ["admin"],
  },
  {
    to: "/app/audit",
    label: "Audit Log",
    icon: Activity,
    roles: ["admin"],
  },
  {
    to: "/app/demo",
    label: "Demo Controls",
    icon: Sparkles,
    roles: ["admin"],
  },
  {
    to: "/app/design-decisions",
    label: "Design Decisions",
    icon: HeartHandshake,
    roles: ["student", "mentor", "counsellor", "financial_aid", "hostel_warden", "admin"],
  },
  {
    to: "/app/platform-mapping",
    label: "Platform Mapping",
    icon: Waypoints,
    roles: ["mentor", "counsellor", "admin"],
  },
];

export function AppShell() {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { reducedMotion, toggleReducedMotion } = useReducedMotion();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");

  const { data: notifSummary } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => apiFetch<{ unread_count: number }>("/notifications"),
    enabled: Boolean(user),
    refetchInterval: 30000,
  });

  const visibleNav = useMemo(
    () => NAV_ITEMS.filter((item) => user && item.roles.includes(user.role)),
    [user]
  );

  const breadcrumbs = useMemo(() => {
    const parts = location.pathname.split("/").filter(Boolean);
    return parts.map((p, idx) => ({
      label: p.replace(/-/g, " "),
      to: "/" + parts.slice(0, idx + 1).join("/"),
    }));
  }, [location.pathname]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchTerm.trim();
    if (!q || !user) return;
    if (user.role === "student") {
      navigate("/app");
    } else {
      navigate(`/app/students?q=${encodeURIComponent(q)}`);
    }
  };

  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      {/* Subtle 3D parallax gradient backdrop */}
      <div aria-hidden="true" className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
        <div className="absolute -top-40 left-1/4 h-96 w-96 rounded-full bg-indigo-500/10 blur-3xl" />
        <div className="absolute bottom-0 right-1/5 h-96 w-96 rounded-full bg-teal-500/10 blur-3xl" />
      </div>

      {/* Mobile Drawer Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-950/50 backdrop-blur-xs lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-surface)]/95 backdrop-blur-md transition-transform duration-200 lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-[var(--border-subtle)] px-5">
          <Link to="/app" className="flex items-center gap-2.5 font-bold tracking-tight">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-teal-500 text-white shadow-md">
              CL
            </span>
            <div>
              <span className="text-base">CareLoop</span>
              <span className="block text-[10px] font-medium uppercase tracking-wider text-teal-600 dark:text-teal-400">
                Synthetic Demo
              </span>
            </div>
          </Link>
          <button
            type="button"
            aria-label="Close navigation"
            onClick={() => setMobileOpen(false)}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 lg:hidden dark:hover:bg-slate-800"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4" aria-label="Main navigation">
          {visibleNav.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/app"}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-indigo-600 text-white shadow-sm"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800/70 dark:hover:text-white"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-[var(--border-subtle)] p-3 text-xs text-slate-500 dark:text-slate-400">
          <div className="rounded-xl bg-slate-100/80 p-3 dark:bg-slate-800/60">
            <p className="font-semibold text-slate-700 dark:text-slate-200">Human-only support</p>
            <p className="mt-0.5 leading-snug">
              Flags mean review may be helpful. Never a diagnosis.
            </p>
          </div>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex min-h-screen flex-col lg:pl-64">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)]/85 px-4 backdrop-blur-md sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              aria-label="Open navigation menu"
              onClick={() => setMobileOpen(true)}
              className="rounded-xl border border-[var(--border-subtle)] p-2 hover:bg-slate-100 lg:hidden dark:hover:bg-slate-800"
            >
              <Menu className="h-5 w-5" />
            </button>
            <nav aria-label="Breadcrumb" className="hidden items-center gap-1.5 text-sm capitalize text-slate-500 sm:flex">
              {breadcrumbs.map((b, i) => (
                <React.Fragment key={b.to}>
                  {i > 0 && <span>/</span>}
                  <Link to={b.to} className="hover:text-slate-900 dark:hover:text-white">
                    {b.label}
                  </Link>
                </React.Fragment>
              ))}
            </nav>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            {user && user.role !== "student" && (
              <form onSubmit={handleSearch} className="relative hidden md:block">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="search"
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  placeholder="Search student name or ID..."
                  aria-label="Global student search"
                  className="w-56 rounded-xl border border-[var(--border-subtle)] bg-slate-50 py-1.5 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none dark:bg-slate-900"
                />
              </form>
            )}

            <button
              type="button"
              onClick={toggleReducedMotion}
              title={reducedMotion ? "Enable 3D motion" : "Reduce motion"}
              aria-label="Toggle reduced motion"
              className="rounded-xl border border-[var(--border-subtle)] px-2.5 py-1.5 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              {reducedMotion ? "Motion: Off" : "3D: On"}
            </button>

            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="rounded-xl border border-[var(--border-subtle)] p-2 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              {theme === "dark" ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4" />}
            </button>

            <Link
              to="/app/notifications"
              aria-label="Notification center"
              className="relative rounded-xl border border-[var(--border-subtle)] p-2 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <Bell className="h-4 w-4" />
              {(notifSummary?.unread_count ?? 0) > 0 && (
                <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white">
                  {notifSummary?.unread_count}
                </span>
              )}
            </Link>

            {user && (
              <div className="flex items-center gap-2 rounded-xl border border-[var(--border-subtle)] px-2.5 py-1.5">
                <div className="hidden text-right sm:block">
                  <div className="text-xs font-semibold leading-tight">{user.full_name}</div>
                  <div className="text-[11px] text-teal-700 dark:text-teal-300">
                    {ROLE_LABELS[user.role] ?? user.role}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => void logout().then(() => navigate("/login"))}
                  aria-label="Sign out"
                  title="Sign out"
                  className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-red-600 dark:hover:bg-slate-800"
                >
                  <LogOut className="h-4 w-4" />
                </button>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">
          <motion.div
            key={location.pathname}
            initial={reducedMotion ? false : { opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: reducedMotion ? 0 : 0.18 }}
          >
            <Outlet />
          </motion.div>
        </main>
      </div>
    </div>
  );
}
