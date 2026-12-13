import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ArrowLeft, CheckCircle2, Info, Lock, ShieldCheck } from "lucide-react";
import { apiFetch } from "@/api/client";
import { useAuth } from "@/contexts/AuthContext";
import { GlassCard } from "@/components/3d/GlassCard";
import { FlipReasonCard } from "@/components/3d/FlipReasonCard";
import { TierBadge } from "@/components/3d/TierBadge";

interface Student360Data {
  student: {
    id: number;
    student_code: string;
    name: string;
    department: string;
    department_name: string;
    year: number;
    hostel: string;
    mentor_name: string;
    consent_active: boolean;
    current_tier: string;
    current_score: number;
  };
  current_evaluation: {
    week_no: number;
    score: number;
    tier: string;
    ruleset_version: string;
    active_groups: string[];
    data_considered: string[];
    data_unavailable: string[];
    why_not_flagged: string | null;
    evidence: {
      rule_code: string;
      rule_group: string;
      rule_name: string;
      points: number;
      evidence_text: string;
      is_soft: boolean;
    }[];
  };
  baselines: Record<
    string,
    { current: number | null; baseline_mean: number | null; ewma: number | null; z_score: number | null }
  >;
  counterfactual: {
    first_flagged_week: number | null;
    conventional_week: number | null;
    lead_time_weeks: number;
    summary: string;
  };
  sparklines: {
    week_no: number;
    logins: number | null;
    assignments: number | null;
    attendance: number | null;
    mood: number | null;
    fee: string | null;
    leave: boolean;
  }[];
  peer_concerns: { id: number; week_no: number; source: string; reason_chip: string; note: string | null }[];
  trusted_contacts: { id: number; name: string; relationship: string; contact_hint: string }[];
  parent_invites: { id: number; status: string; token_preview: string; expires_at: string }[];
  parent_concerns: {
    id: number;
    week_no: number;
    chips: string[];
    frequency: string;
    since_when: string;
    note: string | null;
    staff_verified: boolean;
  }[];
  staff_notes: {
    id: number;
    category: string;
    note: string;
    author_name: string;
    is_counselling_restricted: boolean;
    created_at: string;
  }[];
  cases: { id: number; status: string; tier: string; routed_role: string; first_contact_hours: number | null }[];
}

export function Student360Page() {
  const { id = "" } = useParams();
  const { user } = useAuth();
  const qc = useQueryClient();

  const [noteCategory, setNoteCategory] = useState("academic");
  const [noteText, setNoteText] = useState("");
  const [restricted, setRestricted] = useState(false);
  const [generatedLink, setGeneratedLink] = useState<string | null>(null);

  const { data, isLoading, error } = useQuery({
    queryKey: ["student-360", id],
    queryFn: () => apiFetch<Student360Data>(`/students/${id}/360?purpose=Staff+360+review`),
  });

  const addNoteMut = useMutation({
    mutationFn: () =>
      apiFetch(`/students/${id}/notes`, {
        method: "POST",
        body: JSON.stringify({
          category: noteCategory,
          note: noteText,
          is_counselling_restricted: restricted,
        }),
      }),
    onSuccess: async () => {
      setNoteText("");
      await qc.invalidateQueries({ queryKey: ["student-360", id] });
    },
  });

  const inviteMut = useMutation({
    mutationFn: (tcId: number) =>
      apiFetch<{ link_path: string }>(`/students/${id}/parent-invite`, {
        method: "POST",
        body: JSON.stringify({ trusted_contact_id: tcId }),
      }),
    onSuccess: async (res) => {
      setGeneratedLink(`${window.location.origin}${res.link_path}`);
      await qc.invalidateQueries({ queryKey: ["student-360", id] });
    },
  });

  const revokeMut = useMutation({
    mutationFn: (invId: number) =>
      apiFetch(`/students/${id}/parent-invite/${invId}/revoke`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["student-360", id] }),
  });

  const verifyParentMut = useMutation({
    mutationFn: (cid: number) =>
      apiFetch(`/students/${id}/parent-concerns/${cid}/verify`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["student-360", id] }),
  });

  if (isLoading) return <div className="h-64 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />;
  if (error || !data) {
    return (
      <GlassCard>
        <p className="text-sm text-red-600">
          {error instanceof Error ? error.message : "Unable to load Student 360"}
        </p>
      </GlassCard>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link
          to="/app/students"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-300"
        >
          <ArrowLeft className="h-4 w-4" /> Back to Student Directory
        </Link>
        <span className="text-xs text-slate-400">Profile view audited · Week {data.current_evaluation.week_no}</span>
      </div>

      {/* Profile Header */}
      <GlassCard tilt>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="rounded-lg bg-indigo-100 px-2.5 py-1 font-mono text-xs font-bold text-indigo-800 dark:bg-indigo-950 dark:text-indigo-200">
                {data.student.student_code}
              </span>
              <h1 className="text-2xl font-bold">{data.student.name}</h1>
            </div>
            <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-300">
              {data.student.department_name} ({data.student.department}) · Year {data.student.year} · Hostel{" "}
              {data.student.hostel} · Mentor: <strong>{data.student.mentor_name}</strong>
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] px-3 py-1 text-xs">
              <ShieldCheck className="h-4 w-4 text-teal-600" />
              <span>{data.student.consent_active ? "Consent Active" : "Consent Withdrawn"}</span>
            </div>
            <TierBadge tier={data.current_evaluation.tier} />
            <span className="rounded-xl bg-slate-100 px-3 py-1 text-xs font-bold dark:bg-slate-800">
              Score: {data.current_evaluation.score}
            </span>
          </div>
        </div>

        {/* Why NOT flagged or Counterfactual box */}
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          <div className="rounded-xl border border-teal-200 bg-teal-50/70 p-3.5 text-xs dark:border-teal-900 dark:bg-teal-950/30">
            <div className="font-bold text-teal-900 dark:text-teal-200">Lead-time Counterfactual</div>
            <p className="mt-1 text-slate-700 dark:text-slate-300">{data.counterfactual.summary}</p>
          </div>
          <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 p-3.5 text-xs dark:border-indigo-900 dark:bg-indigo-950/30">
            <div className="flex items-center gap-1.5 font-bold text-indigo-900 dark:text-indigo-200">
              <Info className="h-4 w-4" /> Why NOT Flagged / Guard Explanation
            </div>
            <p className="mt-1 text-slate-700 dark:text-slate-300">
              {data.current_evaluation.why_not_flagged ??
                `Active ruleset ${data.current_evaluation.ruleset_version}. Unavailable signals (marked unknown, never negative): ${
                  data.current_evaluation.data_unavailable.join(", ") || "none"
                }.`}
            </p>
          </div>
        </div>
      </GlassCard>

      {/* Evidence Flip Cards */}
      {data.current_evaluation.evidence.length > 0 && (
        <div>
          <h2 className="mb-3 text-base font-bold">Explainable Reasons & Personal Baseline Evidence</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {data.current_evaluation.evidence.map((ev, idx) => (
              <FlipReasonCard
                key={`${ev.rule_code}-${idx}`}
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
      )}

      {/* 12-Week Sparklines */}
      <div className="grid gap-4 md:grid-cols-2">
        {[
          { key: "logins", title: "Weekly Portal Logins", color: "#4338ca" },
          { key: "assignments", title: "Assignments On-Time %", color: "#0d9488" },
          { key: "attendance", title: "Attendance %", color: "#d97706" },
          { key: "mood", title: "Voluntary Check-in Mood (1–5)", color: "#e11d48" },
        ].map((chart) => {
          const base = data.baselines[chart.key];
          return (
            <GlassCard key={chart.key}>
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-sm font-bold">{chart.title}</h3>
                {base && (
                  <span className="text-[11px] text-slate-500">
                    Curr: {base.current ?? "unknown"} · 4w avg: {base.baseline_mean ?? "—"} · z:{" "}
                    {base.z_score ?? "—"}
                  </span>
                )}
              </div>
              <div className="h-40 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.sparklines}>
                    <XAxis dataKey="week_no" tickFormatter={(w) => `W${w}`} tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} width={32} />
                    <Tooltip />
                    <Line
                      type="monotone"
                      dataKey={chart.key}
                      stroke={chart.color}
                      strokeWidth={2.5}
                      dot={{ r: 3 }}
                      connectNulls={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </GlassCard>
          );
        })}
      </div>

      {/* Cases, Peer Concerns, Parent Channel & Staff Notes */}
      <div className="grid gap-6 lg:grid-cols-2">
        <GlassCard>
          <h2 className="text-base font-bold">Cases, Peer Signals & Guardian Channel</h2>
          <div className="mt-3 space-y-3">
            {data.cases.map((c) => (
              <div key={c.id} className="flex items-center justify-between rounded-xl border border-[var(--border-subtle)] p-3 text-xs">
                <div>
                  <span className="font-bold">Case #{c.id}</span> · {c.status} · Routed: {c.routed_role}
                </div>
                <Link to={`/app/cases/${c.id}`} className="font-semibold text-indigo-600 hover:underline">
                  Open Case
                </Link>
              </div>
            ))}

            {data.peer_concerns.map((pc) => (
              <div key={pc.id} className="rounded-xl border border-amber-200 bg-amber-50/50 p-3 text-xs dark:border-amber-900 dark:bg-amber-950/30">
                <div className="font-semibold">
                  Source: {pc.source} (Week {pc.week_no}) · {pc.reason_chip.replace(/_/g, " ")}
                </div>
                {pc.note && <p className="mt-1 text-slate-600 dark:text-slate-300">{pc.note}</p>}
              </div>
            ))}

            <div className="border-t border-[var(--border-subtle)] pt-3">
              <div className="text-xs font-semibold uppercase text-slate-500">
                One-Way Parent / Guardian Invites (No response is never treated as evidence)
              </div>
              {data.trusted_contacts.length === 0 ? (
                <p className="mt-1 text-xs text-slate-500">Student has not opted in trusted contacts.</p>
              ) : (
                <div className="mt-2 space-y-2">
                  {data.trusted_contacts.map((tc) => (
                    <div key={tc.id} className="flex items-center justify-between text-xs">
                      <span>{tc.name} ({tc.relationship})</span>
                      <button
                        type="button"
                        onClick={() => inviteMut.mutate(tc.id)}
                        className="rounded-lg bg-teal-600 px-2.5 py-1 font-semibold text-white"
                      >
                        Send Invite Link
                      </button>
                    </div>
                  ))}
                </div>
              )}
              {generatedLink && (
                <div className="mt-2 rounded-lg bg-indigo-50 p-2 text-xs break-all dark:bg-indigo-950/50">
                  Link: <a href={generatedLink} className="underline">{generatedLink}</a>
                </div>
              )}
              {data.parent_invites.map((inv) => (
                <div key={inv.id} className="mt-2 flex items-center justify-between text-xs text-slate-500">
                  <span>Invite {inv.token_preview} · Status: {inv.status}</span>
                  {inv.status === "pending" && (
                    <button type="button" onClick={() => revokeMut.mutate(inv.id)} className="text-red-600 underline">
                      Revoke
                    </button>
                  )}
                </div>
              ))}
              {data.parent_concerns.map((pc) => (
                <div key={pc.id} className="mt-2 flex items-center justify-between rounded-lg border border-[var(--border-subtle)] p-2.5 text-xs">
                  <div>
                    <strong>Guardian note (W{pc.week_no}):</strong> {pc.chips.join(", ")} ({pc.frequency})
                    {pc.note && <p className="mt-0.5 text-slate-600 dark:text-slate-300">{pc.note}</p>}
                  </div>
                  {pc.staff_verified ? (
                    <span className="inline-flex items-center gap-1 text-emerald-700 dark:text-emerald-300">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Verified
                    </span>
                  ) : (
                    <button
                      type="button"
                      onClick={() => verifyParentMut.mutate(pc.id)}
                      className="rounded-lg bg-indigo-600 px-2.5 py-1 font-semibold text-white"
                    >
                      Verify Context
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        </GlassCard>

        <GlassCard>
          <h2 className="text-base font-bold">Staff Notes</h2>
          <div className="mt-3 space-y-2.5">
            {data.staff_notes.map((n) => (
              <div key={n.id} className="rounded-xl border border-[var(--border-subtle)] p-3 text-xs">
                <div className="flex items-center justify-between font-semibold">
                  <span>{n.category} · {n.author_name}</span>
                  {n.is_counselling_restricted && (
                    <span className="inline-flex items-center gap-1 rounded bg-rose-100 px-2 py-0.5 text-rose-800 dark:bg-rose-950 dark:text-rose-200">
                      <Lock className="h-3 w-3" /> Counselling Restricted
                    </span>
                  )}
                </div>
                <p className="mt-1 text-slate-700 dark:text-slate-300">{n.note}</p>
              </div>
            ))}
          </div>

          <div className="mt-4 space-y-2.5 border-t border-[var(--border-subtle)] pt-4">
            <select
              value={noteCategory}
              onChange={(e) => setNoteCategory(e.target.value)}
              className="w-full rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-2 text-xs dark:bg-slate-950"
            >
              <option value="academic">Academic observation</option>
              <option value="attendance">Attendance / hostel context</option>
              <option value="financial">Financial support note</option>
              <option value="counselling">Counselling note</option>
            </select>
            <textarea
              rows={2}
              value={noteText}
              onChange={(e) => setNoteText(e.target.value)}
              placeholder="Add contextual staff note..."
              className="w-full rounded-xl border border-[var(--border-subtle)] bg-white p-2.5 text-xs dark:bg-slate-950"
            />
            {user?.role === "counsellor" && (
              <label className="flex items-center gap-2 text-xs">
                <input
                  type="checkbox"
                  checked={restricted}
                  onChange={(e) => setRestricted(e.target.checked)}
                />
                <span>Mark as counselling-restricted (visible only to counsellors)</span>
              </label>
            )}
            <button
              type="button"
              disabled={!noteText.trim() || addNoteMut.isPending}
              onClick={() => addNoteMut.mutate()}
              className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
            >
              Save Staff Note
            </button>
          </div>
        </GlassCard>
      </div>
    </div>
  );
}
