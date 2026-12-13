import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, EyeOff, ShieldCheck } from "lucide-react";
import { apiFetch } from "@/api/client";
import { useAuth } from "@/contexts/AuthContext";
import { GlassCard } from "@/components/3d/GlassCard";

interface StudentPortalData {
  profile: { name: string; student_code: string; consent_active: boolean; onboarding_completed: boolean };
  privacy: { retention_months: number; signals_collected: string[]; never_collected: string[] };
}

export function StudentOnboardingPage() {
  const { refreshUser } = useAuth();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [careConsent, setCareConsent] = useState(true);
  const [parentOptIn, setParentOptIn] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["student-me"],
    queryFn: () => apiFetch<StudentPortalData>("/student/me"),
  });

  const mut = useMutation({
    mutationFn: () =>
      apiFetch("/student/consent", {
        method: "POST",
        body: JSON.stringify({
          care_outreach_consent: careConsent,
          parent_channel_opt_in: parentOptIn,
          reason: "Student onboarding consent",
        }),
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["student-me"] });
      await refreshUser();
      navigate("/app");
    },
  });

  if (isLoading) {
    return <div className="h-48 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />;
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <GlassCard tilt>
        <div className="flex items-start gap-3">
          <div className="rounded-xl bg-teal-100 p-2.5 text-teal-700 dark:bg-teal-950 dark:text-teal-300">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-2xl font-bold">Welcome, {data?.profile.name}</h1>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
              Your privacy comes first. Review exactly what CareLoop collects and choose your preferences.
            </p>
          </div>
        </div>

        <div className="mt-6 grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4 dark:border-emerald-900 dark:bg-emerald-950/30">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-emerald-900 dark:text-emerald-200">
              <CheckCircle2 className="h-4 w-4" /> What is included (when consented)
            </h2>
            <ul className="mt-2.5 space-y-1.5 text-xs text-slate-700 dark:text-slate-300">
              {data?.privacy.signals_collected.map((s) => (
                <li key={s}>• {s}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 p-4 dark:border-indigo-900 dark:bg-indigo-950/30">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-indigo-900 dark:text-indigo-200">
              <EyeOff className="h-4 w-4" /> What we deliberately do NOT do
            </h2>
            <ul className="mt-2.5 space-y-1.5 text-xs text-slate-700 dark:text-slate-300">
              {data?.privacy.never_collected.map((s) => (
                <li key={s}>• {s}</li>
              ))}
            </ul>
          </div>
        </div>

        <div className="mt-6 space-y-3 rounded-xl border border-[var(--border-subtle)] p-4">
          <label className="flex cursor-pointer items-start gap-3">
            <input
              type="checkbox"
              checked={careConsent}
              onChange={(e) => setCareConsent(e.target.checked)}
              className="mt-1 h-4 w-4 rounded border-slate-300 text-indigo-600"
            />
            <span className="text-sm">
              <strong>Care-outreach consent:</strong> Allow my mentor or care team to notice changes in my
              academic & check-in patterns so a human can check in supportively. You can withdraw anytime.
            </span>
          </label>

          <label className="flex cursor-pointer items-start gap-3">
            <input
              type="checkbox"
              checked={parentOptIn}
              onChange={(e) => setParentOptIn(e.target.checked)}
              className="mt-1 h-4 w-4 rounded border-slate-300 text-indigo-600"
            />
            <span className="text-sm">
              <strong>One-way guardian channel opt-in (optional):</strong> Allow nominated trusted contacts to
              share observations. Your marks, attendance, or flags are <em>never</em> shared back.
            </span>
          </label>
        </div>

        <div className="mt-6 flex items-center justify-between gap-3">
          <span className="text-xs text-slate-500">
            Retention period: {data?.privacy.retention_months ?? 12} months
          </span>
          <button
            type="button"
            disabled={mut.isPending}
            onClick={() => mut.mutate()}
            className="rounded-xl bg-gradient-to-r from-indigo-600 to-teal-600 px-5 py-2.5 text-sm font-semibold text-white shadow-md hover:brightness-110 disabled:opacity-60"
          >
            {mut.isPending ? "Saving..." : "Save preferences & continue"}
          </button>
        </div>
      </GlassCard>
    </div>
  );
}
