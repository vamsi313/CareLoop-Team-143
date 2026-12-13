import { useState } from "react";
import { useParams } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { CheckCircle2, HeartHandshake, Lock } from "lucide-react";
import { apiFetch } from "@/api/client";
import { GlassCard } from "@/components/3d/GlassCard";

interface ParentFormMeta {
  student_first_name: string;
  contact_name: string;
  heading: string;
  one_way_notice: string;
  chip_options: { id: string; label: string }[];
}

export function ParentConcernPublicPage() {
  const { token = "" } = useParams();
  const [chips, setChips] = useState<string[]>([]);
  const [frequency, setFrequency] = useState("Occasionally");
  const [sinceWhen, setSinceWhen] = useState("Last 2 weeks");
  const [note, setNote] = useState("");
  const [honeypot, setHoneypot] = useState("");
  const [submittedMsg, setSubmittedMsg] = useState<string | null>(null);

  const { data, isLoading, error } = useQuery({
    queryKey: ["parent-form", token],
    queryFn: () => apiFetch<ParentFormMeta>(`/parent/form/${token}`),
    retry: false,
  });

  const submitMut = useMutation({
    mutationFn: () =>
      apiFetch<{ message: string }>(`/parent/form/${token}`, {
        method: "POST",
        body: JSON.stringify({
          chips,
          frequency,
          since_when: sinceWhen,
          note: note || null,
          website_url: honeypot,
        }),
      }),
    onSuccess: (res) => setSubmittedMsg(res.message),
  });

  const toggle = (id: string) =>
    setChips((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-indigo-950 to-teal-950 px-4 py-12 text-slate-900 dark:text-slate-100">
      <div className="mx-auto max-w-2xl">
        <GlassCard className="bg-white/95 dark:bg-slate-900/95">
          <div className="flex items-center gap-2.5 text-teal-700 dark:text-teal-300">
            <HeartHandshake className="h-6 w-6" />
            <span className="text-xs font-bold uppercase tracking-wider">CareLoop · One-Way Guardian Channel</span>
          </div>

          {isLoading && <div className="mt-6 h-40 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />}

          {error && (
            <div className="mt-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/60 dark:text-red-200">
              {error instanceof Error ? error.message : "This link is no longer valid."}
            </div>
          )}

          {submittedMsg && (
            <div className="mt-6 space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-5 text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-200">
              <div className="flex items-center gap-2 font-bold">
                <CheckCircle2 className="h-5 w-5" />
                <span>Observation Received</span>
              </div>
              <p className="text-sm">{submittedMsg}</p>
            </div>
          )}

          {data && !submittedMsg && (
            <div className="mt-4 space-y-5">
              <h1 className="text-xl font-bold">{data.heading}</h1>
              <div className="flex items-start gap-2 rounded-xl border border-indigo-200 bg-indigo-50/70 p-3 text-xs text-indigo-900 dark:border-indigo-900 dark:bg-indigo-950/40 dark:text-indigo-200">
                <Lock className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{data.one_way_notice}</span>
              </div>

              <div>
                <span className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                  What have you noticed? (Select all that apply)
                </span>
                <div className="mt-2 flex flex-wrap gap-2">
                  {data.chip_options.map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => toggle(opt.id)}
                      className={`rounded-full px-3 py-1.5 text-xs font-semibold transition ${
                        chips.includes(opt.id)
                          ? "bg-teal-600 text-white"
                          : "border border-slate-300 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">Frequency</label>
                  <select
                    value={frequency}
                    onChange={(e) => setFrequency(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  >
                    <option value="Once or twice">Once or twice</option>
                    <option value="Occasionally">Occasionally</option>
                    <option value="Frequently">Frequently</option>
                    <option value="Constantly">Almost every day</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">Since when</label>
                  <input
                    type="text"
                    value={sinceWhen}
                    onChange={(e) => setSinceWhen(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
              </div>

              {/* Honeypot anti-bot field */}
              <div className="hidden" aria-hidden="true">
                <input type="text" tabIndex={-1} value={honeypot} onChange={(e) => setHoneypot(e.target.value)} />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                  Optional short note
                </label>
                <textarea
                  rows={3}
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white p-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                  placeholder="Share gentle context for the care team..."
                />
              </div>

              {submitMut.isError && (
                <p className="text-xs text-red-600">
                  {submitMut.error instanceof Error ? submitMut.error.message : "Submission failed"}
                </p>
              )}

              <button
                type="button"
                disabled={chips.length === 0 || submitMut.isPending}
                onClick={() => submitMut.mutate()}
                className="rounded-xl bg-gradient-to-r from-indigo-600 to-teal-600 px-5 py-2.5 text-sm font-semibold text-white shadow-md disabled:opacity-50"
              >
                {submitMut.isPending ? "Submitting..." : "Submit observation"}
              </button>
            </div>
          )}
        </GlassCard>
      </div>
    </div>
  );
}
