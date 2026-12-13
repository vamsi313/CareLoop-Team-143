import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Clock, Search } from "lucide-react";
import { apiFetch } from "@/api/client";
import { GlassCard } from "@/components/3d/GlassCard";
import { TierBadge } from "@/components/3d/TierBadge";

interface CaseListItem {
  id: number;
  student_id: number;
  student_code: string;
  student_name: string;
  department: string;
  hostel: string;
  tier: string;
  score: number;
  status: string;
  routed_role: string;
  assigned_to_name: string;
  active_groups: string[];
  top_reasons: string[];
  lead_time_weeks: number | null;
  is_crisis: boolean;
  sla: {
    sla_hours: number;
    remaining_hours: number;
    elapsed_pct: number;
    warning: boolean;
    overdue: boolean;
    escalated: boolean;
    stopped: boolean;
  };
}

export function AlertCenterPage() {
  const [tier, setTier] = useState("");
  const [status, setStatus] = useState("");
  const [department, setDepartment] = useState("");
  const [reason, setReason] = useState("");
  const [q, setQ] = useState("");

  const qs = new URLSearchParams({
    ...(tier ? { tier } : {}),
    ...(status ? { status } : {}),
    ...(department ? { department } : {}),
    ...(reason ? { reason } : {}),
    ...(q ? { q } : {}),
  }).toString();

  const { data, isLoading, error } = useQuery({
    queryKey: ["cases", qs],
    queryFn: () => apiFetch<CaseListItem[]>(`/cases?${qs}`),
  });

  return (
    <div className="space-y-5">
      <GlassCard>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold">Alert & Case Center</h1>
            <p className="text-xs text-slate-500">
              Prioritized human-review queue with reason-based routing and SLA response timers
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="search"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Search student..."
                className="rounded-xl border border-[var(--border-subtle)] bg-white py-1.5 pl-9 pr-3 text-sm dark:bg-slate-950"
              />
            </div>

            <select
              aria-label="Filter tier"
              value={tier}
              onChange={(e) => setTier(e.target.value)}
              className="rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-1.5 text-sm dark:bg-slate-950"
            >
              <option value="">All Tiers</option>
              <option value="urgent">Prompt review (Urgent)</option>
              <option value="priority">Review recommended (Priority)</option>
              <option value="watch">Monitoring suggested (Watch)</option>
            </select>

            <select
              aria-label="Filter status"
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-1.5 text-sm dark:bg-slate-950"
            >
              <option value="">All Statuses</option>
              {["NEW", "UNDER_REVIEW", "INTERVENTION_CREATED", "FOLLOW_UP", "RESOLVED", "DISMISSED"].map((s) => (
                <option key={s} value={s}>{s.replace(/_/g, " ")}</option>
              ))}
            </select>

            <select
              aria-label="Filter reason group"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              className="rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-1.5 text-sm dark:bg-slate-950"
            >
              <option value="">All Reasons</option>
              {["finance", "mood", "silence", "peer", "academic", "attendance", "engagement"].map((r) => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>

            <select
              aria-label="Filter department"
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              className="rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-1.5 text-sm dark:bg-slate-950"
            >
              <option value="">All Depts</option>
              {["CSE", "ECE", "MECH", "IT", "CIVIL", "BIO"].map((d) => (
                <option key={d} value={d}>{d}</option>
              ))}
            </select>
          </div>
        </div>
      </GlassCard>

      {isLoading && <div className="h-48 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />}
      {error && <div className="text-sm text-red-600">Unable to load cases.</div>}

      {data && data.length === 0 && (
        <GlassCard>
          <p className="py-8 text-center text-sm text-slate-500">No alerts match the selected filters.</p>
        </GlassCard>
      )}

      {data && data.length > 0 && (
        <div className="grid gap-4 md:grid-cols-2">
          {data.map((c) => (
            <GlassCard key={c.id} tilt className="flex flex-col justify-between gap-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs text-slate-500">{c.student_code}</span>
                    <span className="font-bold">{c.student_name}</span>
                    <span className="text-xs text-slate-500">({c.department})</span>
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
                    <span>Routed: <strong>{c.routed_role}</strong></span>
                    <span>·</span>
                    <span>Assigned: {c.assigned_to_name}</span>
                    {c.lead_time_weeks ? (
                      <>
                        <span>·</span>
                        <span className="text-teal-700 dark:text-teal-300">+{c.lead_time_weeks}w lead time</span>
                      </>
                    ) : null}
                  </div>
                </div>
                <TierBadge tier={c.tier} compact />
              </div>

              <div className="flex flex-wrap gap-1.5">
                {c.top_reasons.map((r) => (
                  <span
                    key={r}
                    className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-200"
                  >
                    {r}
                  </span>
                ))}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-subtle)] pt-3 text-xs">
                <div className="flex items-center gap-1.5">
                  <Clock
                    className={`h-4 w-4 ${
                      c.sla.overdue
                        ? "text-red-600"
                        : c.sla.warning
                        ? "text-amber-600"
                        : "text-teal-600"
                    }`}
                  />
                  {c.sla.stopped ? (
                    <span className="text-emerald-700 dark:text-emerald-300 font-semibold">Contact logged</span>
                  ) : c.sla.overdue ? (
                    <span className="font-bold text-red-700 dark:text-red-300">
                      Overdue {c.sla.escalated ? "(Escalated)" : ""}
                    </span>
                  ) : (
                    <span className={c.sla.warning ? "font-semibold text-amber-700 dark:text-amber-300" : ""}>
                      {c.sla.remaining_hours}h left ({c.sla.elapsed_pct}%)
                    </span>
                  )}
                  <span className="ml-2 rounded bg-indigo-50 px-2 py-0.5 font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-200">
                    {c.status.replace(/_/g, " ")}
                  </span>
                </div>

                <Link
                  to={`/app/cases/${c.id}`}
                  className="rounded-xl bg-indigo-600 px-3 py-1.5 font-semibold text-white hover:bg-indigo-700"
                >
                  Review Case
                </Link>
              </div>
            </GlassCard>
          ))}
        </div>
      )}
    </div>
  );
}
