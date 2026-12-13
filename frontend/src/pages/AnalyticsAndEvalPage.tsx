import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertCircle, BarChart3, FlaskConical } from "lucide-react";
import { apiFetch } from "@/api/client";
import { GlassCard } from "@/components/3d/GlassCard";

interface BacktestResp {
  banner: string;
  ruleset_version: string;
  weeks_evaluated: number;
  classic_ruleset: {
    precision: number;
    recall: number;
    f1: number;
    tp: number;
    fp: number;
    fn: number;
    tn: number;
    avg_lead_time_weeks: number;
    dismissed_flag_rate_pct: number;
  };
  challenger_logistic_regression: {
    model: string;
    precision: number;
    recall: number;
    f1: number;
    coefficients: { feature: string; coefficient: number }[];
  };
  false_positives_by_department: { department: string; false_positives: number }[];
  weekly_metrics: { week: string; precision: number; recall: number; fp: number }[];
}

export function EvaluationLabPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["eval-backtest"],
    queryFn: () => apiFetch<BacktestResp>("/evaluation/backtest"),
  });

  if (isLoading || !data) return <div className="h-48 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />;

  return (
    <div className="space-y-6">
      <div
        role="note"
        className="flex items-center gap-3 rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm font-semibold text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-100"
      >
        <AlertCircle className="h-5 w-5 shrink-0 text-amber-600" />
        <span>{data.banner}</span>
      </div>

      <GlassCard tilt>
        <div className="flex items-center gap-3">
          <FlaskConical className="h-6 w-6 text-indigo-600" />
          <div>
            <h1 className="text-2xl font-bold">Evaluation Lab (Synthetic Cohort Backtest)</h1>
            <p className="text-xs text-slate-500">
              Week-by-week backtest across {data.weeks_evaluated} weeks using ruleset {data.ruleset_version} vs
              optional Logistic Regression challenger ({data.challenger_logistic_regression.model})
            </p>
          </div>
        </div>
      </GlassCard>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <GlassCard tilt>
          <div className="text-xs text-slate-500">Ruleset Precision / Recall</div>
          <div className="mt-1.5 text-2xl font-bold">
            {(data.classic_ruleset.precision * 100).toFixed(1)}% / {(data.classic_ruleset.recall * 100).toFixed(1)}%
          </div>
        </GlassCard>
        <GlassCard tilt>
          <div className="text-xs text-slate-500">Avg Lead Time Gained</div>
          <div className="mt-1.5 text-2xl font-bold text-teal-700 dark:text-teal-300">
            {data.classic_ruleset.avg_lead_time_weeks} weeks
          </div>
        </GlassCard>
        <GlassCard tilt>
          <div className="text-xs text-slate-500">Dismissed-Flag Rate</div>
          <div className="mt-1.5 text-2xl font-bold">{data.classic_ruleset.dismissed_flag_rate_pct}%</div>
        </GlassCard>
        <GlassCard tilt>
          <div className="text-xs text-slate-500">Challenger LR F1</div>
          <div className="mt-1.5 text-2xl font-bold text-indigo-700 dark:text-indigo-300">
            {(data.challenger_logistic_regression.f1 * 100).toFixed(1)}%
          </div>
        </GlassCard>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <GlassCard>
          <h2 className="mb-3 text-base font-bold">Precision & Recall by Week</h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.weekly_metrics}>
                <XAxis dataKey="week" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 1]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="precision" stroke="#4338ca" strokeWidth={2} />
                <Line type="monotone" dataKey="recall" stroke="#0d9488" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <h2 className="mb-3 text-base font-bold">False Positives by Department</h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.false_positives_by_department}>
                <XAxis dataKey="department" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="false_positives" fill="#d97706" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>

      <GlassCard>
        <h2 className="mb-2 text-base font-bold">
          Challenger Logistic Regression Coefficients (Evaluation Only — Never Decides Production Flags)
        </h2>
        <div className="grid gap-2 sm:grid-cols-5">
          {data.challenger_logistic_regression.coefficients.map((c) => (
            <div key={c.feature} className="rounded-xl border border-[var(--border-subtle)] p-3 text-xs">
              <div className="font-semibold">{c.feature}</div>
              <div className="mt-1 font-mono text-base font-bold text-indigo-700 dark:text-indigo-300">
                {c.coefficient > 0 ? `+${c.coefficient}` : c.coefficient}
              </div>
            </div>
          ))}
        </div>
      </GlassCard>
    </div>
  );
}

export function AnalyticsPage() {
  const { data } = useQuery({
    queryKey: ["dash-admin-analytics"],
    queryFn: () =>
      apiFetch<{
        avg_lead_time_weeks: number;
        closed_loop_pct: number;
        avg_first_contact_hours: number;
        rule_frequency: { rule_code: string; count: number }[];
        intervention_categories: { category: string; count: number }[];
      }>("/dashboards/admin"),
  });

  if (!data) return <div className="h-48 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />;

  return (
    <div className="space-y-6">
      <GlassCard tilt>
        <div className="flex items-center gap-3">
          <BarChart3 className="h-6 w-6 text-teal-600" />
          <div>
            <h1 className="text-2xl font-bold">Institutional Analytics & Reporting</h1>
            <p className="text-xs text-slate-500">
              Aggregated service metrics across synthetic demo cohort (no sensitive individual details).
            </p>
          </div>
        </div>
      </GlassCard>

      <div className="grid gap-6 lg:grid-cols-2">
        <GlassCard>
          <h2 className="mb-3 text-base font-bold">Intervention Categories</h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.intervention_categories}>
                <XAxis dataKey="category" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#4338ca" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <h2 className="mb-3 text-base font-bold">Fired Rule Breakdown</h2>
          <div className="h-60">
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
