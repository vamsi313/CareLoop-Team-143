import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, CheckCircle2 } from "lucide-react";
import { apiFetch } from "@/api/client";
import { GlassCard } from "@/components/3d/GlassCard";

interface FollowupItem {
  id: number;
  case_id: number;
  student_code: string;
  student_name: string;
  category: string;
  due_at: string;
  completed_at: string | null;
  outcome: string | null;
  rescore_tier_before: string | null;
  rescore_tier_after: string | null;
  loop_closed: boolean;
  state: "upcoming" | "overdue" | "completed";
}

export function FollowupsPage() {
  const qc = useQueryClient();
  const [filter, setFilter] = useState<"all" | "upcoming" | "overdue" | "completed">("all");

  const { data, isLoading } = useQuery({
    queryKey: ["followups"],
    queryFn: () => apiFetch<FollowupItem[]>("/followups"),
  });

  const completeMut = useMutation({
    mutationFn: ({ id, outcome }: { id: number; outcome: string }) =>
      apiFetch(`/followups/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ outcome, notes: "Updated via Follow-up Tracker" }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["followups"] }),
  });

  const rows = (data ?? []).filter((f) => filter === "all" || f.state === filter);

  return (
    <div className="space-y-5">
      <GlassCard>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <CalendarClock className="h-6 w-6 text-indigo-600" />
            <div>
              <h1 className="text-2xl font-bold">Follow-up Schedule & Loop Closure</h1>
              <p className="text-xs text-slate-500">
                No response or unable-to-contact is never treated as recovered; a 7-day retry is auto-scheduled.
              </p>
            </div>
          </div>
          <div className="flex gap-1.5">
            {(["all", "upcoming", "overdue", "completed"] as const).map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => setFilter(tab)}
                className={`rounded-xl px-3 py-1.5 text-xs font-semibold capitalize ${
                  filter === tab
                    ? "bg-indigo-600 text-white"
                    : "border border-[var(--border-subtle)] hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
              >
                {tab}
              </button>
            ))}
          </div>
        </div>
      </GlassCard>

      <GlassCard>
        {isLoading && <div className="h-40 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />}
        {!isLoading && rows.length === 0 && (
          <p className="py-8 text-center text-sm text-slate-500">No follow-ups in this filter.</p>
        )}
        <div className="space-y-3">
          {rows.map((fu) => (
            <div
              key={fu.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] p-3.5 text-xs"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-slate-500">{fu.student_code}</span>
                  <strong className="text-sm">{fu.student_name}</strong>
                  <span
                    className={`rounded-full px-2 py-0.5 font-semibold uppercase ${
                      fu.state === "overdue"
                        ? "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200"
                        : fu.state === "completed"
                        ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200"
                        : "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200"
                    }`}
                  >
                    {fu.state}
                  </span>
                </div>
                <div className="mt-1 text-slate-500">
                  {fu.category} · Due: {new Date(fu.due_at).toLocaleDateString()}
                  {fu.outcome && ` · Outcome: ${fu.outcome}`}
                  {fu.loop_closed && (
                    <span className="ml-2 inline-flex items-center gap-1 font-semibold text-emerald-700 dark:text-emerald-300">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Re-scored {fu.rescore_tier_before} → {fu.rescore_tier_after}
                    </span>
                  )}
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {!fu.completed_at && (
                  <>
                    <button
                      type="button"
                      onClick={() => completeMut.mutate({ id: fu.id, outcome: "support_accepted" })}
                      className="rounded-lg bg-emerald-600 px-2.5 py-1.5 font-semibold text-white"
                    >
                      Support Accepted & Re-score
                    </button>
                    <button
                      type="button"
                      onClick={() => completeMut.mutate({ id: fu.id, outcome: "unable_to_contact" })}
                      className="rounded-lg border border-slate-300 px-2.5 py-1.5 font-semibold"
                    >
                      Unable to Contact
                    </button>
                  </>
                )}
                <Link to={`/app/cases/${fu.case_id}`} className="font-semibold text-indigo-600 hover:underline">
                  Case #{fu.case_id}
                </Link>
              </div>
            </div>
          ))}
        </div>
      </GlassCard>
    </div>
  );
}
