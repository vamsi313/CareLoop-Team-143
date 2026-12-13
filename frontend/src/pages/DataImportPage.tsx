import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, FileSpreadsheet, Upload } from "lucide-react";
import { apiFetch } from "@/api/client";
import { GlassCard } from "@/components/3d/GlassCard";
import { TierBadge } from "@/components/3d/TierBadge";

interface PreviewResp {
  filename: string;
  file_type: string;
  headers: string[];
  total_rows: number;
  valid_count: number;
  error_count: number;
  max_week: number;
  preview: Record<string, unknown>[];
  errors: { row: number; error: string }[];
}

interface ConfirmResp {
  batch_id: number;
  filename: string;
  valid_count: number;
  error_count: number;
  max_week: number;
  tier_changes: {
    student_id: number;
    student_code: string;
    name: string;
    from_tier: string;
    to_tier: string;
    score: number;
  }[];
}

interface BatchHist {
  id: number;
  filename: string;
  file_type: string;
  row_count: number;
  valid_count: number;
  error_count: number;
  created_at: string;
}

export function DataImportPage() {
  const qc = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [fileType, setFileType] = useState<"signals" | "students">("signals");
  const [preview, setPreview] = useState<PreviewResp | null>(null);
  const [result, setResult] = useState<ConfirmResp | null>(null);

  const { data: history } = useQuery({
    queryKey: ["import-history"],
    queryFn: () => apiFetch<BatchHist[]>("/imports/history"),
  });

  const previewMut = useMutation({
    mutationFn: () => {
      if (!file) throw new Error("Choose a CSV file first");
      const fd = new FormData();
      fd.append("file", file);
      fd.append("file_type", fileType);
      return apiFetch<PreviewResp>("/imports/preview", { method: "POST", body: fd });
    },
    onSuccess: (res) => {
      setResult(null);
      setPreview(res);
    },
  });

  const confirmMut = useMutation({
    mutationFn: () => {
      if (!file) throw new Error("Choose a CSV file first");
      const fd = new FormData();
      fd.append("file", file);
      fd.append("file_type", fileType);
      fd.append("run_detection", "true");
      return apiFetch<ConfirmResp>("/imports/confirm", { method: "POST", body: fd });
    },
    onSuccess: async (res) => {
      setResult(res);
      setPreview(null);
      await qc.invalidateQueries({ queryKey: ["import-history"] });
      await qc.invalidateQueries({ queryKey: ["cases"] });
    },
  });

  return (
    <div className="space-y-6">
      <GlassCard tilt>
        <div className="flex items-center gap-3">
          <FileSpreadsheet className="h-6 w-6 text-indigo-600" />
          <div>
            <h1 className="text-2xl font-bold">CSV Data Intake & Validation</h1>
            <p className="text-xs text-slate-500">
              Preview rows, inspect validation errors (never silently discarded), and confirm import to trigger detection.
            </p>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-3">
          <select
            aria-label="CSV file type"
            value={fileType}
            onChange={(e) => setFileType(e.target.value as "signals" | "students")}
            className="rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-2 text-sm dark:bg-slate-950"
          >
            <option value="signals">Weekly Signals CSV (e.g. signals_w11_w12_LIVE.csv)</option>
            <option value="students">Students Roster CSV (students.csv)</option>
          </select>

          <input
            type="file"
            accept=".csv,text/csv"
            aria-label="Upload CSV file"
            onChange={(e) => {
              setFile(e.target.files?.[0] ?? null);
              setPreview(null);
              setResult(null);
            }}
            className="text-sm file:mr-3 file:rounded-xl file:border-0 file:bg-indigo-50 file:px-4 file:py-2 file:text-xs file:font-semibold file:text-indigo-700"
          />

          <button
            type="button"
            disabled={!file || previewMut.isPending}
            onClick={() => previewMut.mutate()}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
          >
            <Upload className="h-4 w-4" />
            <span>{previewMut.isPending ? "Validating..." : "Preview & Validate"}</span>
          </button>
        </div>
      </GlassCard>

      {preview && (
        <GlassCard className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-bold">
              Validation Preview: {preview.filename} ({preview.valid_count} valid, {preview.error_count} invalid)
            </h2>
            <button
              type="button"
              disabled={preview.valid_count === 0 || confirmMut.isPending}
              onClick={() => confirmMut.mutate()}
              className="rounded-xl bg-gradient-to-r from-indigo-600 to-teal-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
            >
              {confirmMut.isPending ? "Importing & Scoring..." : "Confirm Import & Run Detection"}
            </button>
          </div>

          {preview.errors.length > 0 && (
            <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs dark:border-amber-900 dark:bg-amber-950/40">
              <div className="flex items-center gap-1.5 font-bold text-amber-900 dark:text-amber-200">
                <AlertTriangle className="h-4 w-4" /> Invalid Rows Report
              </div>
              <ul className="mt-1.5 space-y-1">
                {preview.errors.slice(0, 10).map((e) => (
                  <li key={e.row}>
                    Row {e.row}: {e.error}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-slate-500">
                  <th className="py-2 pr-3">Student</th>
                  <th className="py-2 pr-3">Type / Name</th>
                  <th className="py-2 pr-3">Week / Dept</th>
                  <th className="py-2">Value</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {preview.preview.map((row, idx) => (
                  <tr key={idx}>
                    <td className="py-2 pr-3 font-mono">{String(row.student_code)}</td>
                    <td className="py-2 pr-3">{String(row.type ?? row.name ?? "")}</td>
                    <td className="py-2 pr-3">{String(row.week_no ?? row.department_id ?? "")}</td>
                    <td className="py-2">{String(row.value ?? row.text_value ?? row.year ?? "")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </GlassCard>
      )}

      {result && (
        <GlassCard className="border-emerald-300 bg-emerald-50/70 dark:border-emerald-900 dark:bg-emerald-950/30">
          <div className="flex items-center gap-2 font-bold text-emerald-900 dark:text-emerald-200">
            <CheckCircle2 className="h-5 w-5" />
            <span>
              Imported {result.valid_count} valid rows from {result.filename} (Week {result.max_week})
            </span>
          </div>
          {result.tier_changes.length > 0 && (
            <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {result.tier_changes.map((tc) => (
                <div key={tc.student_code} className="rounded-xl bg-white/90 p-3 text-xs dark:bg-slate-900">
                  <div className="font-bold">
                    {tc.student_code} · {tc.name}
                  </div>
                  <div className="mt-1.5 flex items-center gap-2">
                    <TierBadge tier={tc.from_tier} compact />
                    <span>→</span>
                    <TierBadge tier={tc.to_tier} compact />
                  </div>
                </div>
              ))}
            </div>
          )}
        </GlassCard>
      )}

      <GlassCard>
        <h2 className="mb-3 text-base font-bold">Import History</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--border-subtle)] text-slate-500">
                <th className="py-2 pr-3">File</th>
                <th className="py-2 pr-3">Type</th>
                <th className="py-2 pr-3">Valid / Errors</th>
                <th className="py-2">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {(history ?? []).map((b) => (
                <tr key={b.id}>
                  <td className="py-2 pr-3 font-semibold">{b.filename}</td>
                  <td className="py-2 pr-3">{b.file_type}</td>
                  <td className="py-2 pr-3">
                    {b.valid_count} valid / {b.error_count} errors
                  </td>
                  <td className="py-2 text-slate-500">{new Date(b.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </GlassCard>
    </div>
  );
}
