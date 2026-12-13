import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, CheckSquare, Play, RotateCcw, Sliders, Sparkles, Timer } from "lucide-react";
import { apiFetch } from "@/api/client";
import { GlassCard } from "@/components/3d/GlassCard";
import { TierBadge } from "@/components/3d/TierBadge";

export function RulesSettingsPage() {
  const qc = useQueryClient();
  const { data: rules } = useQuery({
    queryKey: ["admin-rules"],
    queryFn: () => apiFetch<{ id: number; version: string; name: string; config_json: Record<string, number>; is_active: boolean }[]>("/rules"),
  });
  const { data: keywordsData } = useQuery({
    queryKey: ["admin-keywords"],
    queryFn: () => apiFetch<{ keywords: string[] }>("/crisis-keywords"),
  });
  const { data: settingsData } = useQuery({
    queryKey: ["admin-settings"],
    queryFn: () => apiFetch<{ data_retention_months: number; feature_flags: Record<string, boolean> }>("/admin/settings"),
  });

  const [kwInput, setKwInput] = useState("");
  const [watchMin, setWatchMin] = useState<number | null>(null);
  const activeRule = rules?.find((r) => r.is_active) ?? rules?.[0];

  const saveRuleMut = useMutation({
    mutationFn: () =>
      apiFetch("/rules", {
        method: "PUT",
        body: JSON.stringify({
          name: activeRule?.name ?? "Updated Ruleset",
          config_json: {
            ...(activeRule?.config_json ?? {}),
            tier_watch_min: watchMin ?? activeRule?.config_json.tier_watch_min ?? 30,
          },
        }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-rules"] }),
  });

  const saveKwMut = useMutation({
    mutationFn: (list: string[]) =>
      apiFetch("/crisis-keywords", { method: "PUT", body: JSON.stringify({ keywords: list }) }),
    onSuccess: () => {
      setKwInput("");
      void qc.invalidateQueries({ queryKey: ["admin-keywords"] });
    },
  });

  const toggleFlagMut = useMutation({
    mutationFn: (nextFlags: Record<string, boolean>) =>
      apiFetch("/admin/settings", {
        method: "PUT",
        body: JSON.stringify({
          data_retention_months: settingsData?.data_retention_months ?? 12,
          feature_flags: nextFlags,
        }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-settings"] }),
  });

  return (
    <div className="space-y-6">
      <GlassCard tilt>
        <div className="flex items-center gap-3">
          <Sliders className="h-6 w-6 text-indigo-600" />
          <div>
            <h1 className="text-2xl font-bold">Rules, Feature Flags & Crisis Safety Keywords</h1>
            <p className="text-xs text-slate-500">
              Active ruleset: <strong>{activeRule?.version ?? "classic-v1"}</strong>. Every change creates a new version and audit log.
            </p>
          </div>
        </div>
      </GlassCard>

      <div className="grid gap-6 lg:grid-cols-2">
        <GlassCard className="space-y-4">
          <h2 className="text-base font-bold">Thresholds ({activeRule?.version})</h2>
          <div className="flex items-center gap-3">
            <label className="text-xs font-semibold">Monitoring (Watch) Min Score:</label>
            <input
              type="number"
              value={watchMin ?? activeRule?.config_json.tier_watch_min ?? 30}
              onChange={(e) => setWatchMin(Number(e.target.value))}
              className="w-24 rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-1.5 text-sm dark:bg-slate-950"
            />
            <button
              type="button"
              onClick={() => saveRuleMut.mutate()}
              className="rounded-xl bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white"
            >
              Save New Version
            </button>
          </div>

          <div className="border-t border-[var(--border-subtle)] pt-4">
            <h3 className="mb-2 text-sm font-bold">Extended Detection Feature Flags</h3>
            <div className="space-y-2">
              {Object.entries(settingsData?.feature_flags ?? {}).map(([key, val]) => (
                <label key={key} className="flex items-center justify-between rounded-xl border border-[var(--border-subtle)] px-3 py-2 text-xs">
                  <span className="font-mono">{key}</span>
                  <input
                    type="checkbox"
                    checked={val}
                    onChange={(e) =>
                      toggleFlagMut.mutate({
                        ...(settingsData?.feature_flags ?? {}),
                        [key]: e.target.checked,
                      })
                    }
                  />
                </label>
              ))}
            </div>
          </div>
        </GlassCard>

        <GlassCard className="space-y-4">
          <h2 className="text-base font-bold">Crisis Safety-Net Keyword Configuration</h2>
          <p className="text-xs text-slate-500">
            Simple safety net (not a clinical tool). Matches route immediately to on-duty human counsellor.
          </p>
          <div className="flex flex-wrap gap-1.5">
            {(keywordsData?.keywords ?? []).map((kw) => (
              <span key={kw} className="rounded-full bg-rose-50 px-2.5 py-1 text-xs font-medium text-rose-800 dark:bg-rose-950/60 dark:text-rose-200">
                {kw}
              </span>
            ))}
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              value={kwInput}
              onChange={(e) => setKwInput(e.target.value)}
              placeholder="Add phrase..."
              className="flex-1 rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-2 text-xs dark:bg-slate-950"
            />
            <button
              type="button"
              disabled={!kwInput.trim()}
              onClick={() => saveKwMut.mutate([...(keywordsData?.keywords ?? []), kwInput.trim()])}
              className="rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white disabled:opacity-50"
            >
              Add Phrase
            </button>
          </div>
        </GlassCard>
      </div>
    </div>
  );
}

export function UsersConsentPage() {
  const qc = useQueryClient();
  const { data: users } = useQuery({
    queryKey: ["admin-users"],
    queryFn: () => apiFetch<{ id: number; username: string; full_name: string; email: string; role: string; is_active: boolean }[]>("/admin/users"),
  });
  const { data: consents } = useQuery({
    queryKey: ["admin-consents"],
    queryFn: () => apiFetch<{ id: number; student_code: string; student_name: string; status: string; reason: string; created_at: string }[]>("/admin/consents"),
  });

  const roleMut = useMutation({
    mutationFn: ({ id, role }: { id: number; role: string }) =>
      apiFetch(`/admin/users/${id}/role`, { method: "PATCH", body: JSON.stringify({ role, is_active: true }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-users"] }),
  });

  return (
    <div className="space-y-6">
      <GlassCard tilt>
        <div className="flex items-center gap-3">
          <CheckSquare className="h-6 w-6 text-teal-600" />
          <div>
            <h1 className="text-2xl font-bold">Users, Roles & Consent Ledger</h1>
            <p className="text-xs text-slate-500">All role changes and consent events are immutably audit-logged.</p>
          </div>
        </div>
      </GlassCard>

      <div className="grid gap-6 lg:grid-cols-2">
        <GlassCard>
          <h2 className="mb-3 text-base font-bold">Accounts & Role Assignment</h2>
          <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
            {(users ?? []).map((u) => (
              <div key={u.id} className="flex items-center justify-between gap-2 rounded-xl border border-[var(--border-subtle)] p-2.5 text-xs">
                <div>
                  <div className="font-bold">{u.full_name}</div>
                  <div className="text-slate-500">{u.username} · {u.email}</div>
                </div>
                <select
                  aria-label={`Role for ${u.username}`}
                  value={u.role}
                  onChange={(e) => roleMut.mutate({ id: u.id, role: e.target.value })}
                  className="rounded-lg border border-[var(--border-subtle)] bg-white px-2 py-1 dark:bg-slate-950"
                >
                  {["student", "mentor", "counsellor", "financial_aid", "hostel_warden", "admin"].map((r) => (
                    <option key={r} value={r}>{r}</option>
                  ))}
                </select>
              </div>
            ))}
          </div>
        </GlassCard>

        <GlassCard>
          <h2 className="mb-3 text-base font-bold">Recent Consent Ledger</h2>
          <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
            {(consents ?? []).map((c) => (
              <div key={c.id} className="flex items-center justify-between rounded-xl border border-[var(--border-subtle)] p-2.5 text-xs">
                <div>
                  <span className="font-mono">{c.student_code}</span> <strong>{c.student_name}</strong>
                  <div className="text-slate-500">{c.reason}</div>
                </div>
                <span className={`font-semibold capitalize ${c.status === "granted" ? "text-emerald-700" : "text-amber-700"}`}>
                  {c.status}
                </span>
              </div>
            ))}
          </div>
        </GlassCard>
      </div>
    </div>
  );
}

export function AuditLogPage() {
  const [actionFilter, setActionFilter] = useState("");
  const { data } = useQuery({
    queryKey: ["audit-logs", actionFilter],
    queryFn: () =>
      apiFetch<{ id: number; actor_username: string; actor_role: string; action: string; target_type: string; target_id: string; purpose: string | null; created_at: string }[]>(
        `/audit-logs${actionFilter ? `?action=${actionFilter}` : ""}`
      ),
  });

  return (
    <div className="space-y-5">
      <GlassCard>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Activity className="h-6 w-6 text-indigo-600" />
            <div>
              <h1 className="text-2xl font-bold">Security & Access Audit Log</h1>
              <p className="text-xs text-slate-500">
                Tracks logins, imports, detection runs, Student 360 views, dismissals, overrides, and consent changes.
              </p>
            </div>
          </div>
          <select
            aria-label="Filter audit action"
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
            className="rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-1.5 text-xs dark:bg-slate-950"
          >
            <option value="">All Actions</option>
            {["LOGIN", "VIEW_STUDENT_360", "DETECTION_RUN", "IMPORT_CONFIRMED", "FLAG_DISMISSED", "SLA_ESCALATED", "CONSENT_WITHDRAWN"].map((a) => (
              <option key={a} value={a}>{a}</option>
            ))}
          </select>
        </div>
      </GlassCard>

      <GlassCard>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--border-subtle)] text-slate-500">
                <th className="py-2 pr-3">Time</th>
                <th className="py-2 pr-3">Actor</th>
                <th className="py-2 pr-3">Action</th>
                <th className="py-2 pr-3">Target</th>
                <th className="py-2">Purpose</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {(data ?? []).map((a) => (
                <tr key={a.id}>
                  <td className="py-2 pr-3 text-slate-500">{new Date(a.created_at).toLocaleString()}</td>
                  <td className="py-2 pr-3 font-semibold">{a.actor_username} ({a.actor_role})</td>
                  <td className="py-2 pr-3 font-mono text-indigo-700 dark:text-indigo-300">{a.action}</td>
                  <td className="py-2 pr-3">{a.target_type} #{a.target_id}</td>
                  <td className="py-2 text-slate-500">{a.purpose ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </GlassCard>
    </div>
  );
}

export function DemoControlPage() {
  const qc = useQueryClient();
  const [log, setLog] = useState<string | null>(null);
  const [transitions, setTransitions] = useState<{ student_code: string; name: string; from_tier: string; to_tier: string }[]>([]);

  const invalidateAll = () => {
    void qc.invalidateQueries();
  };

  const resetMut = useMutation({
    mutationFn: () => apiFetch("/demo/reset", { method: "POST" }),
    onSuccess: () => {
      setTransitions([]);
      setLog("Demo dataset reset cleanly to Week 10 starting state.");
      invalidateAll();
    },
  });

  const liveMut = useMutation({
    mutationFn: () =>
      apiFetch<{ loaded_rows: number; week_no: number; transitions: { student_code: string; name: string; from_tier: string; to_tier: string }[] }>(
        "/demo/load-live",
        { method: "POST" }
      ),
    onSuccess: (res) => {
      setTransitions(res.transitions);
      setLog(`Loaded ${res.loaded_rows} held-back signals for Weeks 11–12 and ran detection (Week ${res.week_no}).`);
      invalidateAll();
    },
  });

  const detectMut = useMutation({
    mutationFn: () => apiFetch<{ flags_created: number; week_no: number }>("/detection/run", { method: "POST", body: "{}" }),
    onSuccess: (res) => {
      setLog(`Detection run completed for Week ${res.week_no} (${res.flags_created} new flags).`);
      invalidateAll();
    },
  });

  const timerMut = useMutation({
    mutationFn: () => apiFetch<{ shortened: number; sla: { escalations: number } }>("/demo/shorten-timers", { method: "POST" }),
    onSuccess: (res) => {
      setLog(`Shortened ${res.shortened} open timers; escalated ${res.sla.escalations} overdue cases to Counsellor Lead.`);
      invalidateAll();
    },
  });

  return (
    <div className="space-y-6">
      <GlassCard tilt>
        <div className="flex items-center gap-3">
          <Sparkles className="h-6 w-6 text-amber-500" />
          <div>
            <h1 className="text-2xl font-bold">Demo Control Panel (Admin Only · Synthetic Data)</h1>
            <p className="text-xs text-slate-500">
              Trigger live demo steps or reset the 120-student synthetic cohort to its exact starting state.
            </p>
          </div>
        </div>
      </GlassCard>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <GlassCard tilt className="space-y-3">
          <h2 className="text-sm font-bold">1. Reset Demo (W10)</h2>
          <p className="text-xs text-slate-500">Restores seed 2026 baseline at Week 10 before live W11–12 import.</p>
          <button
            type="button"
            disabled={resetMut.isPending}
            onClick={() => resetMut.mutate()}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-slate-800 px-3 py-2 text-xs font-semibold text-white"
          >
            <RotateCcw className="h-4 w-4" /> Reset Demo
          </button>
        </GlassCard>

        <GlassCard tilt className="space-y-3">
          <h2 className="text-sm font-bold">2. Load Live Weeks 11–12</h2>
          <p className="text-xs text-slate-500">Ingests held-back signals_w11_w12_LIVE.csv and runs detection.</p>
          <button
            type="button"
            disabled={liveMut.isPending}
            onClick={() => liveMut.mutate()}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-teal-600 px-3 py-2 text-xs font-semibold text-white"
          >
            <Play className="h-4 w-4" /> Load Live W11–12
          </button>
        </GlassCard>

        <GlassCard tilt className="space-y-3">
          <h2 className="text-sm font-bold">3. Run Detection</h2>
          <p className="text-xs text-slate-500">Re-evaluates current signals with active ruleset and updates cases.</p>
          <button
            type="button"
            disabled={detectMut.isPending}
            onClick={() => detectMut.mutate()}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-3 py-2 text-xs font-semibold text-white"
          >
            <Play className="h-4 w-4" /> Run Detection Now
          </button>
        </GlassCard>

        <GlassCard tilt className="space-y-3">
          <h2 className="text-sm font-bold">4. Simulate Timer Expiry</h2>
          <p className="text-xs text-slate-500">Shortens open case SLAs to trigger 100% overdue escalation.</p>
          <button
            type="button"
            disabled={timerMut.isPending}
            onClick={() => timerMut.mutate()}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-amber-600 px-3 py-2 text-xs font-semibold text-white"
          >
            <Timer className="h-4 w-4" /> Escalate Overdue Timers
          </button>
        </GlassCard>
      </div>

      {log && (
        <GlassCard className="border-teal-300 bg-teal-50/70 dark:border-teal-900 dark:bg-teal-950/30">
          <p className="text-sm font-semibold">{log}</p>
          {transitions.length > 0 && (
            <div className="mt-3 grid gap-2 sm:grid-cols-3">
              {transitions.map((t) => (
                <div key={t.student_code} className="rounded-xl bg-white/90 p-3 text-xs dark:bg-slate-900">
                  <div className="font-bold">
                    {t.student_code} · {t.name}
                  </div>
                  <div className="mt-1 flex items-center gap-2">
                    <TierBadge tier={t.from_tier} compact />
                    <span>→</span>
                    <TierBadge tier={t.to_tier} compact />
                  </div>
                </div>
              ))}
            </div>
          )}
        </GlassCard>
      )}
    </div>
  );
}
