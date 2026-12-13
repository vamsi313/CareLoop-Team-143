import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Search } from "lucide-react";
import { apiFetch } from "@/api/client";
import { GlassCard } from "@/components/3d/GlassCard";
import { TierBadge } from "@/components/3d/TierBadge";

interface StudentRow {
  id: number;
  student_code: string;
  name: string;
  department: string;
  year: number;
  hostel: string;
  mentor_name: string;
  consent_active: boolean;
  current_tier: string;
  current_score: number;
}

interface DirectoryResp {
  items: StudentRow[];
  total: number;
  page: number;
  page_size: number;
}

export function StudentsDirectoryPage() {
  const [params] = useSearchParams();
  const [q, setQ] = useState(params.get("q") ?? "");
  const [department, setDepartment] = useState("");
  const [year, setYear] = useState("");
  const [tier, setTier] = useState(params.get("tier") ?? "");
  const [page, setPage] = useState(1);

  const queryStr = new URLSearchParams({
    ...(q ? { q } : {}),
    ...(department ? { department } : {}),
    ...(year ? { year } : {}),
    ...(tier ? { tier } : {}),
    page: String(page),
    page_size: "15",
  }).toString();

  const { data, isLoading, error } = useQuery({
    queryKey: ["students-dir", queryStr],
    queryFn: () => apiFetch<DirectoryResp>(`/students?${queryStr}`),
  });

  const totalPages = Math.max(1, Math.ceil((data?.total ?? 0) / 15));

  return (
    <div className="space-y-5">
      <GlassCard>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold">Student Directory</h1>
            <p className="text-xs text-slate-500">
              Role-filtered cohort view ({data?.total ?? 0} accessible students)
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="search"
                value={q}
                onChange={(e) => {
                  setQ(e.target.value);
                  setPage(1);
                }}
                placeholder="Search name or ID..."
                className="rounded-xl border border-[var(--border-subtle)] bg-white py-1.5 pl-9 pr-3 text-sm dark:bg-slate-950"
              />
            </div>

            <select
              aria-label="Filter by department"
              value={department}
              onChange={(e) => {
                setDepartment(e.target.value);
                setPage(1);
              }}
              className="rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-1.5 text-sm dark:bg-slate-950"
            >
              <option value="">All Depts</option>
              {["CSE", "ECE", "MECH", "IT", "CIVIL", "BIO"].map((d) => (
                <option key={d} value={d}>{d}</option>
              ))}
            </select>

            <select
              aria-label="Filter by year"
              value={year}
              onChange={(e) => {
                setYear(e.target.value);
                setPage(1);
              }}
              className="rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-1.5 text-sm dark:bg-slate-950"
            >
              <option value="">All Years</option>
              {[1, 2, 3, 4].map((y) => (
                <option key={y} value={y}>Year {y}</option>
              ))}
            </select>

            <select
              aria-label="Filter by tier"
              value={tier}
              onChange={(e) => {
                setTier(e.target.value);
                setPage(1);
              }}
              className="rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-1.5 text-sm dark:bg-slate-950"
            >
              <option value="">All Tiers</option>
              <option value="urgent">Prompt review (Urgent)</option>
              <option value="priority">Review recommended (Priority)</option>
              <option value="watch">Monitoring suggested (Watch)</option>
              <option value="green">No current flag (Green)</option>
            </select>
          </div>
        </div>
      </GlassCard>

      <GlassCard>
        {isLoading && <div className="h-48 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />}
        {error && <div className="text-sm text-red-600">Failed to load students.</div>}
        {data && data.items.length === 0 && (
          <p className="py-8 text-center text-sm text-slate-500">No students match the selected filters.</p>
        )}
        {data && data.items.length > 0 && (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-[var(--border-subtle)] text-xs uppercase text-slate-500">
                    <th className="py-2.5 pr-4">ID</th>
                    <th className="py-2.5 pr-4">Student</th>
                    <th className="py-2.5 pr-4">Dept / Year</th>
                    <th className="py-2.5 pr-4">Hostel</th>
                    <th className="py-2.5 pr-4">Mentor</th>
                    <th className="py-2.5 pr-4">Consent</th>
                    <th className="py-2.5 pr-4">Status Tier</th>
                    <th className="py-2.5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {data.items.map((st) => (
                    <tr key={st.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                      <td className="py-3 pr-4 font-mono text-xs">{st.student_code}</td>
                      <td className="py-3 pr-4 font-semibold">{st.name}</td>
                      <td className="py-3 pr-4 text-xs text-slate-600 dark:text-slate-300">
                        {st.department} · Y{st.year}
                      </td>
                      <td className="py-3 pr-4 text-xs">Hostel {st.hostel}</td>
                      <td className="py-3 pr-4 text-xs">{st.mentor_name}</td>
                      <td className="py-3 pr-4 text-xs">
                        {st.consent_active ? (
                          <span className="text-emerald-700 dark:text-emerald-300">Active</span>
                        ) : (
                          <span className="text-slate-400">Withdrawn</span>
                        )}
                      </td>
                      <td className="py-3 pr-4">
                        <TierBadge tier={st.current_tier} compact />
                      </td>
                      <td className="py-3 text-right">
                        <Link
                          to={`/app/students/${st.id}`}
                          className="rounded-lg bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 dark:bg-indigo-950 dark:text-indigo-200"
                        >
                          Open 360
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="mt-4 flex items-center justify-between text-xs text-slate-500">
              <span>
                Page {data.page} of {totalPages}
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="inline-flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] px-2.5 py-1 disabled:opacity-40"
                >
                  <ChevronLeft className="h-3.5 w-3.5" /> Prev
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                  className="inline-flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] px-2.5 py-1 disabled:opacity-40"
                >
                  Next <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </>
        )}
      </GlassCard>
    </div>
  );
}
