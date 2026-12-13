import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2, Clock, Lightbulb, Lock, UserCheck } from "lucide-react";
import { apiFetch } from "@/api/client";
import { useAuth } from "@/contexts/AuthContext";
import { GlassCard } from "@/components/3d/GlassCard";
import { FlipReasonCard } from "@/components/3d/FlipReasonCard";
import { TierBadge } from "@/components/3d/TierBadge";

interface CaseDetailResp {
  case: {
    id: number;
    status: string;
    tier: string;
    routed_role: string;
    assigned_to_id: number | null;
    assigned_to_name: string;
    first_contact_hours: number | null;
    sla: {
      sla_hours: number;
      remaining_hours: number;
      elapsed_pct: number;
      warning: boolean;
      overdue: boolean;
      escalated: boolean;
      stopped: boolean;
    };
  };
  student: { id: number; student_code: string; name: string; department: string; year: number; hostel: string };
  flag: {
    score: number;
    tier: string;
    week_no: number;
    ruleset_version: string;
    why_not_flagged: string | null;
    is_crisis: boolean;
    dismissed_reason: string | null;
    evidence: {
      id: number;
      rule_code: string;
      rule_group: string;
      rule_name: string;
      points: number;
      evidence_text: string;
      is_soft: boolean;
    }[];
  };
  counterfactual: { summary: string };
  next_best_support: { category: string; recovery_count: number; label: string }[];
  interventions: {
    id: number;
    category: string;
    action_plan: string;
    status: string;
    assigned_to_name: string;
    notes: { id: number; author_name: string; note: string; is_counselling_restricted: boolean; created_at: string }[];
    followups: {
      id: number;
      due_at: string;
      completed_at: string | null;
      outcome: string | null;
      rescore_tier_before: string | null;
      rescore_tier_after: string | null;
      loop_closed: boolean;
    }[];
  }[];
  care_staff: { id: number; full_name: string; role: string }[];
}

const INTERVENTION_CATEGORIES = [
  "Academic support",
  "Financial assistance",
  "Counselling referral",
  "Attendance support",
  "Accommodation support",
  "General student support",
];

export function CaseDetailPage() {
  const { id = "" } = useParams();
  const { user } = useAuth();
  const qc = useQueryClient();

  const [category, setCategory] = useState(INTERVENTION_CATEGORIES[0]);
  const [actionPlan, setActionPlan] = useState("");
  const [dismissReason, setDismissReason] = useState("");
  const [overrideTier, setOverrideTier] = useState("watch");
  const [overrideReason, setOverrideReason] = useState("");
  const [noteText, setNoteText] = useState("");
  const [restricted, setRestricted] = useState(false);

  const { data, isLoading, error } = useQuery({
    queryKey: ["case-detail", id],
    queryFn: () => apiFetch<CaseDetailResp>(`/cases/${id}`),
  });

  const refresh = () => qc.invalidateQueries({ queryKey: ["case-detail", id] });

  const ackMut = useMutation({
    mutationFn: () => apiFetch(`/cases/${id}/acknowledge`, { method: "POST" }),
    onSuccess: refresh,
  });

  const reassignMut = useMutation({
    mutationFn: (staffId: number) =>
      apiFetch(`/cases/${id}/reassign`, {
        method: "POST",
        body: JSON.stringify({ assigned_to_id: staffId }),
      }),
    onSuccess: refresh,
  });

  const dismissMut = useMutation({
    mutationFn: () =>
      apiFetch(`/cases/${id}/dismiss`, {
        method: "POST",
        body: JSON.stringify({ reason: dismissReason }),
      }),
    onSuccess: async () => {
      setDismissReason("");
      await refresh();
    },
  });

  const overrideMut = useMutation({
    mutationFn: () =>
      apiFetch(`/cases/${id}/override-tier`, {
        method: "POST",
        body: JSON.stringify({ tier: overrideTier, reason: overrideReason }),
      }),
    onSuccess: async () => {
      setOverrideReason("");
      await refresh();
    },
  });

  const createIntMut = useMutation({
    mutationFn: () =>
      apiFetch(`/cases/${id}/interventions`, {
        method: "POST",
        body: JSON.stringify({ category, action_plan: actionPlan, next_followup_days: 7 }),
      }),
    onSuccess: async () => {
      setActionPlan("");
      await refresh();
    },
  });

  const addNoteMut = useMutation({
    mutationFn: (ivId: number) =>
      apiFetch(`/interventions/${ivId}/notes`, {
        method: "POST",
        body: JSON.stringify({ note: noteText, is_counselling_restricted: restricted }),
      }),
    onSuccess: async () => {
      setNoteText("");
      await refresh();
    },
  });

  const completeFollowupMut = useMutation({
    mutationFn: ({ fuId, outcome }: { fuId: number; outcome: string }) =>
      apiFetch(`/followups/${fuId}`, {
        method: "PATCH",
        body: JSON.stringify({ outcome, notes: "Recorded from Case Detail" }),
      }),
    onSuccess: refresh,
  });

  if (isLoading) return <div className="h-64 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />;
  if (error || !data) return <div className="text-sm text-red-600">Unable to load case details.</div>;

  const c = data.case;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link to="/app/alerts" className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:underline">
          <ArrowLeft className="h-4 w-4" /> Back to Alert Center
        </Link>
        <Link to={`/app/students/${data.student.id}`} className="text-xs font-semibold text-teal-700 hover:underline dark:text-teal-300">
          Open Student 360 →
        </Link>
      </div>

      {/* Case Header */}
      <GlassCard tilt>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="font-mono text-xs font-bold text-indigo-600">Case #{c.id}</span>
              <span className="rounded-lg bg-slate-100 px-2 py-0.5 text-xs font-semibold dark:bg-slate-800">
                {c.status.replace(/_/g, " ")}
              </span>
              {data.flag.is_crisis && (
                <span className="rounded-lg bg-red-100 px-2 py-0.5 text-xs font-bold text-red-800 dark:bg-red-950 dark:text-red-200">
                  Crisis Safety-Net Triggered (Human Review)
                </span>
              )}
            </div>
            <h1 className="mt-1 text-2xl font-bold">
              {data.student.name} ({data.student.student_code})
            </h1>
            <p className="text-xs text-slate-500">
              {data.student.department} · Year {data.student.year} · Hostel {data.student.hostel} · Routed:{" "}
              <strong>{c.routed_role}</strong> · Assigned: <strong>{c.assigned_to_name}</strong>
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <TierBadge tier={c.tier} />
            <div className="flex items-center gap-1.5 rounded-xl border border-[var(--border-subtle)] px-3 py-1.5 text-xs">
              <Clock className="h-4 w-4 text-teal-600" />
              {c.sla.stopped ? (
                <span className="font-semibold text-emerald-700 dark:text-emerald-300">
                  Contact logged in {c.first_contact_hours}h
                </span>
              ) : (
                <span>
                  SLA: {c.sla.remaining_hours}h left ({c.sla.elapsed_pct}%)
                </span>
              )}
            </div>
            {c.status === "NEW" && user?.role !== "admin" && (
              <button
                type="button"
                onClick={() => ackMut.mutate()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white"
              >
                <UserCheck className="h-3.5 w-3.5" /> Acknowledge
              </button>
            )}
          </div>
        </div>

        <div className="mt-4 grid gap-3 md:grid-cols-2">
          <div className="rounded-xl border border-teal-200 bg-teal-50/70 p-3 text-xs dark:border-teal-900 dark:bg-teal-950/30">
            <strong>Lead-time counterfactual:</strong> {data.counterfactual.summary}
          </div>
          <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 p-3 text-xs dark:border-indigo-900 dark:bg-indigo-950/30">
            <strong>Ruleset {data.flag.ruleset_version}:</strong> Score {data.flag.score}.{" "}
            {data.flag.why_not_flagged ?? "A flag means human review may be appropriate."}
          </div>
        </div>
      </GlassCard>

      {/* Flip Reason Cards */}
      <div>
        <h2 className="mb-3 text-base font-bold">Explainable Reasons (Click or Press Enter to Flip for Evidence)</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {data.flag.evidence.map((ev) => (
            <FlipReasonCard
              key={ev.id}
              ruleCode={ev.rule_code}
              ruleGroup={ev.rule_group}
              ruleName={ev.rule_name}
              points={ev.points}
              evidenceText={ev.evidence_text}
              isSoft={ev.is_soft}
            />
          ))}
        </div>
      </div>

      {/* Interventions & Actions */}
      <div className="grid gap-6 lg:grid-cols-3">
        <GlassCard className="lg:col-span-2 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-bold">Interventions & Follow-up Loop</h2>
            {data.next_best_support.length > 0 && (
              <div className="flex items-center gap-1.5 rounded-xl bg-amber-50 px-3 py-1.5 text-xs text-amber-900 dark:bg-amber-950/50 dark:text-amber-200">
                <Lightbulb className="h-4 w-4 shrink-0" />
                <span>
                  Suggestion: <strong>{data.next_best_support[0].category}</strong> ({data.next_best_support[0].label})
                </span>
              </div>
            )}
          </div>

          {user?.role !== "admin" && (
            <div className="space-y-3 rounded-xl border border-[var(--border-subtle)] p-4">
              <h3 className="text-sm font-semibold">Log Contact & Create Intervention (Stops Response Timer)</h3>
              <div className="grid gap-3 sm:grid-cols-2">
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-2 text-xs dark:bg-slate-950"
                >
                  {INTERVENTION_CATEGORIES.map((cat) => (
                    <option key={cat} value={cat}>{cat}</option>
                  ))}
                </select>
                <button
                  type="button"
                  disabled={!actionPlan.trim() || createIntMut.isPending}
                  onClick={() => createIntMut.mutate()}
                  className="rounded-xl bg-gradient-to-r from-indigo-600 to-teal-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
                >
                  Log First Contact & Save Plan
                </button>
              </div>
              <textarea
                rows={2}
                value={actionPlan}
                onChange={(e) => setActionPlan(e.target.value)}
                placeholder="Describe supportive action plan and next steps..."
                className="w-full rounded-xl border border-[var(--border-subtle)] bg-white p-2.5 text-xs dark:bg-slate-950"
              />
            </div>
          )}

          {data.interventions.map((iv) => (
            <div key={iv.id} className="space-y-3 rounded-xl border border-[var(--border-subtle)] p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="text-sm font-bold">{iv.category}</div>
                <span className="rounded-lg bg-teal-50 px-2.5 py-0.5 text-xs font-semibold text-teal-800 dark:bg-teal-950 dark:text-teal-200">
                  {iv.status}
                </span>
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-300">{iv.action_plan}</p>

              {/* Follow-ups */}
              {iv.followups.map((fu) => (
                <div key={fu.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-50 p-2.5 text-xs dark:bg-slate-900">
                  <div>
                    <strong>Follow-up:</strong> Due {new Date(fu.due_at).toLocaleDateString()} ·{" "}
                    {fu.outcome ? (
                      <span>
                        Outcome: <strong>{fu.outcome}</strong>{" "}
                        {fu.loop_closed && (
                          <span className="inline-flex items-center gap-1 text-emerald-700 dark:text-emerald-300">
                            <CheckCircle2 className="h-3.5 w-3.5" /> Loop Closed ({fu.rescore_tier_before} →{" "}
                            {fu.rescore_tier_after})
                          </span>
                        )}
                      </span>
                    ) : (
                      "Pending"
                    )}
                  </div>
                  {!fu.completed_at && user?.role !== "admin" && (
                    <div className="flex flex-wrap gap-1.5">
                      <button
                        type="button"
                        onClick={() => completeFollowupMut.mutate({ fuId: fu.id, outcome: "support_accepted" })}
                        className="rounded-lg bg-emerald-600 px-2.5 py-1 font-semibold text-white"
                      >
                        Support Accepted & Re-score
                      </button>
                      <button
                        type="button"
                        onClick={() => completeFollowupMut.mutate({ fuId: fu.id, outcome: "unable_to_contact" })}
                        className="rounded-lg border border-slate-300 px-2.5 py-1 font-semibold"
                      >
                        Unable to Contact
                      </button>
                    </div>
                  )}
                </div>
              ))}

              {/* Notes */}
              {iv.notes.map((n) => (
                <div key={n.id} className="rounded-lg border border-[var(--border-subtle)] p-2.5 text-xs">
                  <div className="flex items-center justify-between font-semibold">
                    <span>{n.author_name}</span>
                    {n.is_counselling_restricted && (
                      <span className="inline-flex items-center gap-1 text-rose-700 dark:text-rose-300">
                        <Lock className="h-3 w-3" /> Counselling Restricted
                      </span>
                    )}
                  </div>
                  <p className="mt-1">{n.note}</p>
                </div>
              ))}

              {user?.role !== "admin" && (
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <input
                    type="text"
                    value={noteText}
                    onChange={(e) => setNoteText(e.target.value)}
                    placeholder="Add progress note..."
                    className="flex-1 rounded-lg border border-[var(--border-subtle)] bg-white px-2.5 py-1.5 text-xs dark:bg-slate-950"
                  />
                  {user?.role === "counsellor" && (
                    <label className="flex items-center gap-1 text-xs">
                      <input type="checkbox" checked={restricted} onChange={(e) => setRestricted(e.target.checked)} />
                      Restricted
                    </label>
                  )}
                  <button
                    type="button"
                    disabled={!noteText.trim()}
                    onClick={() => addNoteMut.mutate(iv.id)}
                    className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-50"
                  >
                    Add Note
                  </button>
                </div>
              )}
            </div>
          ))}
        </GlassCard>

        {/* Governance Actions: Reassign, Override, Dismiss */}
        <GlassCard className="space-y-5">
          <div>
            <h3 className="text-sm font-bold">Reassign Case</h3>
            <select
              value={c.assigned_to_id ?? ""}
              onChange={(e) => reassignMut.mutate(Number(e.target.value))}
              className="mt-2 w-full rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-2 text-xs dark:bg-slate-950"
            >
              {data.care_staff.map((st) => (
                <option key={st.id} value={st.id}>
                  {st.full_name} ({st.role})
                </option>
              ))}
            </select>
          </div>

          {user?.role !== "admin" && (
            <>
              <div className="space-y-2 border-t border-[var(--border-subtle)] pt-4">
                <h3 className="text-sm font-bold">Override Tier (Mandatory Reason)</h3>
                <select
                  value={overrideTier}
                  onChange={(e) => setOverrideTier(e.target.value)}
                  className="w-full rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-2 text-xs dark:bg-slate-950"
                >
                  <option value="watch">Monitoring suggested (Watch)</option>
                  <option value="priority">Review recommended (Priority)</option>
                  <option value="urgent">Prompt review (Urgent)</option>
                  <option value="green">No current flag (Green)</option>
                </select>
                <input
                  type="text"
                  value={overrideReason}
                  onChange={(e) => setOverrideReason(e.target.value)}
                  placeholder="Reason for human override..."
                  className="w-full rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-2 text-xs dark:bg-slate-950"
                />
                <button
                  type="button"
                  disabled={overrideReason.trim().length < 5}
                  onClick={() => overrideMut.mutate()}
                  className="w-full rounded-xl border border-indigo-300 px-3 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-50 disabled:opacity-50 dark:text-indigo-300"
                >
                  Apply Tier Override
                </button>
              </div>

              <div className="space-y-2 border-t border-[var(--border-subtle)] pt-4">
                <h3 className="text-sm font-bold">Dismiss Flag (Mandatory Reason)</h3>
                <input
                  type="text"
                  value={dismissReason}
                  onChange={(e) => setDismissReason(e.target.value)}
                  placeholder="Why is this flag being dismissed?"
                  className="w-full rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-2 text-xs dark:bg-slate-950"
                />
                <button
                  type="button"
                  disabled={dismissReason.trim().length < 5}
                  onClick={() => dismissMut.mutate()}
                  className="w-full rounded-xl bg-slate-700 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  Dismiss Flag
                </button>
              </div>
            </>
          )}
        </GlassCard>
      </div>
    </div>
  );
}
