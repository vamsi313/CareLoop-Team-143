import { useQuery } from "@tanstack/react-query";
import { Ban, CheckCircle2, HeartHandshake, ShieldCheck, Waypoints } from "lucide-react";
import { apiFetch } from "@/api/client";
import { GlassCard } from "@/components/3d/GlassCard";

export function DesignDecisionsPage() {
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <GlassCard tilt>
        <div className="flex items-center gap-3">
          <HeartHandshake className="h-7 w-7 text-teal-600" />
          <div>
            <h1 className="text-2xl font-bold">Design Decisions: Safety, Privacy & Non-Surveillance</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              We watch patterns that students already create in academic systems and signals they choose to
              share. We do not watch their faces or voices.
            </p>
          </div>
        </div>
      </GlassCard>

      <div className="grid gap-5 md:grid-cols-2">
        <GlassCard>
          <h2 className="flex items-center gap-2 text-base font-bold text-red-700 dark:text-red-300">
            <Ban className="h-5 w-5" /> What we deliberately do NOT build
          </h2>
          <ul className="mt-3 space-y-2.5 text-sm text-slate-700 dark:text-slate-300">
            <li>• <strong>No face, voice, camera, or microphone emotion AI</strong> — scientifically weak, culturally biased, and invasive.</li>
            <li>• <strong>No keystroke logging or screen capture</strong> — zero campus surveillance.</li>
            <li>• <strong>No social-media scraping or GPS tracking</strong> — only academic & consented signals.</li>
            <li>• <strong>No clinical diagnosis</strong> — never labels a student as depressed or mentally ill.</li>
            <li>• <strong>No automated student outreach</strong> — no bot ever replies to a distress message.</li>
          </ul>
        </GlassCard>

        <GlassCard>
          <h2 className="flex items-center gap-2 text-base font-bold text-emerald-700 dark:text-emerald-300">
            <ShieldCheck className="h-5 w-5" /> How CareLoop earns trust
          </h2>
          <ul className="mt-3 space-y-2.5 text-sm text-slate-700 dark:text-slate-300">
            <li>• <strong>Personal baselines:</strong> Compares each student against their own history first.</li>
            <li>• <strong>Why NOT flagged guard:</strong> Approved leave suppresses false alarms and documents why.</li>
            <li>• <strong>One-way guardian channel:</strong> Parents can share context; marks and flags never leak back.</li>
            <li>• <strong>Anonymous peer concern:</strong> Reporter identity is isolated in a separate restricted table.</li>
            <li>• <strong>Human safety net:</strong> Crisis keywords trigger immediate human counsellor review + Tele-MANAS 14416 / KIRAN 1800-599-0019.</li>
          </ul>
        </GlassCard>
      </div>
    </div>
  );
}

interface ServiceNowStatus {
  mode: string;
  connected: boolean;
  notice: string;
  table_mapping: Record<string, string>;
  sample_dispatch: { external_id: string; table: string; message: string };
}

export function PlatformMappingPage() {
  const { data } = useQuery({
    queryKey: ["servicenow-mapping"],
    queryFn: () => apiFetch<ServiceNowStatus>("/servicenow/mapping"),
  });

  const rows = [
    ["Students & Weekly Signals", "Custom Scoped Tables (u_careloop_student, u_careloop_signal)", "Normalized longitudinal records"],
    ["Pure Scoring Engine", "Script Include + Scheduled Business Rule", "Deterministic ruleset & evidence generation"],
    ["Flags & Care Cases", "Case extending Task (u_careloop_case)", "Structured human triage & ownership"],
    ["Reason-Based Routing", "Flow Designer Decision Table", "Routes finance -> FinAid, mood -> Counsellor, etc."],
    ["Response Clocks (24h/72h/7d)", "SLA Definitions (contract_sla)", "50% warning & 100% auto-escalation"],
    ["RBAC & Counselling Isolation", "Table/Field ACLs + Scoped Separation", "Protects counselling notes & peer identity"],
  ];

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <GlassCard tilt>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Waypoints className="h-7 w-7 text-indigo-600" />
            <div>
              <h1 className="text-2xl font-bold">Platform Mapping (Conceptual ServiceNow Alignment)</h1>
              <p className="text-sm text-slate-500 dark:text-slate-400">
                {data?.notice ?? "Not connected to a ServiceNow instance in this prototype."}
              </p>
            </div>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-900 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200">
            <CheckCircle2 className="h-3.5 w-3.5" /> Adapter Mode: {data?.mode ?? "mock"} (Disconnected)
          </span>
        </div>
      </GlassCard>

      <GlassCard>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-[var(--border-subtle)] text-xs uppercase text-slate-500">
                <th className="py-2.5 pr-4">CareLoop Module</th>
                <th className="py-2.5 pr-4">ServiceNow Equivalent</th>
                <th className="py-2.5">Role in Closed Loop</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {rows.map(([a, b, c]) => (
                <tr key={a}>
                  <td className="py-3 pr-4 font-semibold">{a}</td>
                  <td className="py-3 pr-4 font-mono text-xs text-indigo-700 dark:text-indigo-300">{b}</td>
                  <td className="py-3 text-slate-600 dark:text-slate-300">{c}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {data?.sample_dispatch && (
          <div className="mt-4 rounded-xl border border-[var(--border-subtle)] bg-slate-50 p-3 text-xs font-mono dark:bg-slate-900">
            <div>Sample Mock Adapter Dispatch ({data.sample_dispatch.external_id}):</div>
            <div className="mt-1 text-slate-600 dark:text-slate-300">{data.sample_dispatch.message}</div>
          </div>
        )}
      </GlassCard>
    </div>
  );
}
