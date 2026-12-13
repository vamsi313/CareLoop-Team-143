import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ArrowUpRight, Clock, ShieldCheck, TrendingUp, Users } from "lucide-react";
import { apiFetch } from "@/api/client";
import { useAuth } from "@/contexts/AuthContext";
import { GlassCard } from "@/components/3d/GlassCard";
import { TierBadge } from "@/components/3d/TierBadge";
import { StudentHomePage } from "./StudentHomePage";
import { AlertCenterPage } from "./AlertCenterPage";

interface MentorDash {
  mentee_count: number;
  open_cases_count: number;
  overdue_followups_count: number;
  who_to_check_today: {
    case_id: number;
    student_id: number;
    student_code: string;
    student_name: string;
    tier: string;
    top_reasons: string[];
    remaining_hours: number;
  }[];
  caseload_tiers: Record<string, number>;
}

interface CounsellorDash {
  queue_by_tier: Record<string, number>;
  crisis_and_urgent: { case_id: number; student_name: string; student_code: string; tier: string; is_crisis: boolean }[];
  escalated_cases: { case_id: number; student_name: string; student_code: string; tier: string }[];
  workload_per_staff: { name: string; cases: number }[];
  avg_first_contact_hours: number | null;
  outcomes_distribution: { outcome: string; count: number }[];
}

interface AdminDash {
  students_monitored: number;
  total_students: number;
  flags_by_tier: Record<string, number>;
  department_heatmap: { department: string; green: number; watch: number; priority: number; urgent: number }[];
  flags_over_time: { week: string; watch: number; priority: number; urgent: number }[];
  intervention_status_distribution: { status: string; count: number }[];
  avg_first_contact_hours: number;
  closed_loop_pct: number;
  sla_breaches: number;
  rule_frequency: { rule_code: string; count: number }[];
  dismissed_flag_rate_pct: number;
  avg_lead_time_weeks: number;
}

const PIE_COLORS = ["#0d9488", "#4338ca", "#d97706", "#ea580c", "#059669"];

function MentorDashboardView() {
  const { data, isLoading } = useQuery({
    queryKey: ["dash-mentor"],
    queryFn: () => apiFetch<MentorDash>("/dashboards/mentor"),
  });
  if (isLoading || !data) return <div className="h-48 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />;

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-3">
        <Link to="/app/students">
          <GlassCard tilt>
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>Assigned Mentees</span>
              <Users className="h-4 w-4 text-indigo-600" />
            </div>
            <div className="mt-2 text-3xl font-bold">{data.mentee_count}</div>
          </GlassCard>
        </Link>
        <Link to="/app/alerts">
          <GlassCard tilt>
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>Open Cases</span>
              <ArrowUpRight className="h-4 w-4 text-amber-600" />
            </div>
            <div className="mt-2 text-3xl font-bold">{data.open_cases_count}</div>
          </GlassCard>
        </Link>
        <Link to="/app/followups">
          <GlassCard tilt>
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>Overdue Follow-ups</span>
              <Clock className="h-4 w-4 text-rose-600" />
            </div>
            <div className="mt-2 text-3xl font-bold">{data.overdue_followups_count}</div>
          </GlassCard>
        </Link>
      </div>

      <GlassCard>
        <h2 className="text-lg font-bold">Who to Check On Today</h2>
        <div className="mt-4 space-y-3">
          {data.who_to_check_today.length === 0 ? (
            <p className="text-sm text-slate-500">All assigned students are currently clear.</p>
          ) : (
            data.who_to_check_today.map((item) => (
              <div
                key={item.case_id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] p-3.5"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs text-slate-500">{item.student_code}</span>
                    <span className="font-bold">{item.student_name}</span>
                    <TierBadge tier={item.tier} compact />
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    Top reasons: {item.top_reasons.join(" · ") || "Under review"}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-xs font-semibold text-slate-600 dark:text-slate-300">
                    {item.remaining_hours}h left on timer
                  </span>
                  <Link
                    to={`/app/cases/${item.case_id}`}
                    className="rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white"
                  >
                    Open Case
                  </Link>
                </div>
              </div>
            ))
          )}
        </div>
      </GlassCard>
    </div>
  );
}

function CounsellorDashboardView() {
  const { data, isLoading } = useQuery({
    queryKey: ["dash-counsellor"],
    queryFn: () => apiFetch<CounsellorDash>("/dashboards/counsellor"),
  });
  if (isLoading || !data) return <div className="h-48 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />;

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-4">
        <Link to="/app/alerts?tier=urgent">
          <GlassCard tilt>
            <div className="text-xs font-semibold text-slate-500">Prompt Review / Crisis</div>
            <div className="mt-2 text-3xl font-bold text-red-700 dark:text-red-300">
              {data.crisis_and_urgent.length}
            </div>
          </GlassCard>
        </Link>
        <Link to="/app/alerts">
          <GlassCard tilt>
            <div className="text-xs font-semibold text-slate-500">Escalated Overdue</div>
            <div className="mt-2 text-3xl font-bold text-amber-600">{data.escalated_cases.length}</div>
          </GlassCard>
        </Link>
        <GlassCard tilt>
          <div className="text-xs font-semibold text-slate-500">Avg Time to 1st Contact</div>
          <div className="mt-2 text-3xl font-bold text-teal-700 dark:text-teal-300">
            {data.avg_first_contact_hours ?? "—"}h
          </div>
        </GlassCard>
        <Link to="/app/alerts?tier=priority">
          <GlassCard tilt>
            <div className="text-xs font-semibold text-slate-500">Review Recommended</div>
            <div className="mt-2 text-3xl font-bold text-orange-600">
              {data.queue_by_tier.priority ?? 0}
            </div>
          </GlassCard>
        </Link>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <GlassCard>
          <h2 className="mb-3 text-base font-bold">Active Workload per Staff Member</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.workload_per_staff}>
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="cases" fill="#4338ca" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <h2 className="mb-3 text-base font-bold">Prompt Review & Crisis Queue</h2>
          <div className="space-y-2.5">
            {data.crisis_and_urgent.length === 0 ? (
              <p className="text-sm text-slate-500">No urgent cases in queue.</p>
            ) : (
              data.crisis_and_urgent.map((c) => (
                <div key={c.case_id} className="flex items-center justify-between rounded-xl border border-[var(--border-subtle)] p-3 text-xs">
                  <div className="flex items-center gap-2">
                    <span className="font-mono">{c.student_code}</span>
                    <strong>{c.student_name}</strong>
                    <TierBadge tier={c.tier} compact />
                  </div>
                  <Link to={`/app/cases/${c.case_id}`} className="font-semibold text-indigo-600 hover:underline">
                    Review →
                  </Link>
                </div>
              ))
            )}
          </div>
        </GlassCard>
      </div>
    </div>
  );
}

function AdminDashboardView() {
  const { data, isLoading } = useQuery({
    queryKey: ["dash-admin"],
    queryFn: () => apiFetch<AdminDash>("/dashboards/admin"),
  });
  if (isLoading || !data) return <div className="h-48 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold">Institution Overview (Aggregates Only · Synthetic Demo)</h1>
          <p className="text-xs text-slate-500">
            Admin dashboards never expose individual counselling notes or crisis text.
          </p>
        </div>
        <Link
          to="/app/demo"
          className="rounded-xl bg-gradient-to-r from-indigo-600 to-teal-600 px-4 py-2 text-xs font-semibold text-white shadow-sm"
        >
          Open Demo Controls
        </Link>
      </div>

      {/* KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Link to="/app/students">
          <GlassCard tilt>
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span>Students Monitored</span>
              <ShieldCheck className="h-4 w-4 text-teal-600" />
            </div>
            <div className="mt-1.5 text-2xl font-bold">
              {data.students_monitored}/{data.total_students}
            </div>
          </GlassCard>
        </Link>
        <Link to="/app/alerts">
          <GlassCard tilt>
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span>Avg Lead Time Gained</span>
              <TrendingUp className="h-4 w-4 text-indigo-600" />
            </div>
            <div className="mt-1.5 text-2xl font-bold text-indigo-700 dark:text-indigo-300">
              {data.avg_lead_time_weeks} wks
            </div>
          </GlassCard>
        </Link>
        <GlassCard tilt>
          <div className="text-xs text-slate-500">Avg First Contact</div>
          <div className="mt-1.5 text-2xl font-bold text-teal-700 dark:text-teal-300">
            {data.avg_first_contact_hours}h
          </div>
        </GlassCard>
        <GlassCard tilt>
          <div className="text-xs text-slate-500">Closed-Loop Rate</div>
          <div className="mt-1.5 text-2xl font-bold text-emerald-700 dark:text-emerald-300">
            {data.closed_loop_pct}%
          </div>
        </GlassCard>
        <GlassCard tilt>
          <div className="text-xs text-slate-500">Dismissed Rate / SLA Breaches</div>
          <div className="mt-1.5 text-2xl font-bold">
            {data.dismissed_flag_rate_pct}% / {data.sla_breaches}
          </div>
        </GlassCard>
      </div>

      {/* Charts Grid */}
      <div className="grid gap-6 lg:grid-cols-2">
        <GlassCard>
          <h2 className="mb-3 text-base font-bold">Flags Over Time (Cohort Replay)</h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.flags_over_time}>
                <XAxis dataKey="week" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="watch" name="Monitoring" stroke="#d97706" strokeWidth={2} />
                <Line type="monotone" dataKey="priority" name="Review Rec." stroke="#ea580c" strokeWidth={2} />
                <Line type="monotone" dataKey="urgent" name="Prompt Review" stroke="#b91c1c" strokeWidth={2.5} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <h2 className="mb-3 text-base font-bold">Flags by Department (Stacked)</h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.department_heatmap}>
                <XAxis dataKey="department" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="watch" stackId="a" name="Watch" fill="#d97706" />
                <Bar dataKey="priority" stackId="a" name="Priority" fill="#ea580c" />
                <Bar dataKey="urgent" stackId="a" name="Urgent" fill="#b91c1c" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <h2 className="mb-3 text-base font-bold">Intervention Status Distribution</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.intervention_status_distribution}
                  dataKey="count"
                  nameKey="status"
                  innerRadius={48}
                  outerRadius={80}
                >
                  {data.intervention_status_distribution.map((entry, idx) => (
                    <Cell key={entry.status} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <h2 className="mb-3 text-base font-bold">Rule Frequency</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.rule_frequency}>
                <XAxis dataKey="rule_code" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#0d9488" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>
    </div>
  );
}

export function DashboardHomePage() {
  const { user } = useAuth();
  if (!user) return null;
  if (user.role === "student") return <StudentHomePage />;
  if (user.role === "mentor") return <MentorDashboardView />;
  if (user.role === "counsellor") return <CounsellorDashboardView />;
  if (user.role === "admin") return <AdminDashboardView />;
  return <AlertCenterPage />;
}
