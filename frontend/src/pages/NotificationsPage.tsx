import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, CheckCheck, Mail } from "lucide-react";
import { BASE_URL, apiFetch, getAccessToken } from "@/api/client";
import { useAuth } from "@/contexts/AuthContext";
import { GlassCard } from "@/components/3d/GlassCard";

interface NotifItem {
  id: number;
  title: string;
  message: string;
  link: string;
  severity: string;
  is_read: boolean;
  created_at: string;
}

export function NotificationsPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [sseConnected, setSseConnected] = useState(false);

  const { data } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => apiFetch<{ unread_count: number; items: NotifItem[] }>("/notifications"),
  });

  const { data: digest } = useQuery({
    queryKey: ["digest-preview"],
    queryFn: () =>
      apiFetch<{
        subject: string;
        check_on_today: { case_id: number; student_code: string; student_name: string; message: string }[];
        recent_email_outbox: { id: number; recipient_email: string; subject: string; status: string }[];
      }>("/notifications/digest-preview"),
    enabled: Boolean(user && user.role !== "student"),
  });

  useEffect(() => {
    const token = getAccessToken();
    if (!token) return;
    const es = new EventSource(`${BASE_URL}/notifications/stream?token=${encodeURIComponent(token)}`);
    es.addEventListener("connected", () => setSseConnected(true));
    es.addEventListener("notification", () => {
      void qc.invalidateQueries({ queryKey: ["notifications"] });
    });
    es.onerror = () => setSseConnected(false);
    return () => es.close();
  }, [qc]);

  const markReadMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/notifications/${id}/read`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const readAllMut = useMutation({
    mutationFn: () => apiFetch("/notifications/read-all", { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });

  return (
    <div className="space-y-6">
      <GlassCard>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Bell className="h-6 w-6 text-indigo-600" />
            <div>
              <h1 className="text-2xl font-bold">Notification Center</h1>
              <p className="text-xs text-slate-500">
                Supportive, non-sensitive alerts · Live SSE:{" "}
                <strong className={sseConnected ? "text-emerald-600" : "text-slate-400"}>
                  {sseConnected ? "Connected" : "Reconnecting"}
                </strong>
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => readAllMut.mutate()}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border-subtle)] px-3 py-1.5 text-xs font-semibold hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <CheckCheck className="h-4 w-4" /> Mark all read ({data?.unread_count ?? 0})
          </button>
        </div>
      </GlassCard>

      <div className="grid gap-6 lg:grid-cols-2">
        <GlassCard>
          <h2 className="mb-3 text-base font-bold">In-App Alerts</h2>
          <div className="space-y-2.5">
            {(data?.items ?? []).length === 0 ? (
              <p className="text-sm text-slate-500">No notifications yet.</p>
            ) : (
              data?.items.map((n) => (
                <div
                  key={n.id}
                  className={`flex items-start justify-between gap-3 rounded-xl border p-3 text-xs ${
                    n.is_read
                      ? "border-[var(--border-subtle)] opacity-75"
                      : "border-indigo-300 bg-indigo-50/50 dark:border-indigo-900 dark:bg-indigo-950/30"
                  }`}
                >
                  <div>
                    <div className="font-bold">{n.title}</div>
                    <p className="mt-0.5 text-slate-600 dark:text-slate-300">{n.message}</p>
                    <Link to={n.link} className="mt-1 inline-block font-semibold text-indigo-600 hover:underline">
                      Open →
                    </Link>
                  </div>
                  {!n.is_read && (
                    <button
                      type="button"
                      onClick={() => markReadMut.mutate(n.id)}
                      className="rounded-lg border border-[var(--border-subtle)] px-2 py-1 text-[11px]"
                    >
                      Mark read
                    </button>
                  )}
                </div>
              ))
            )}
          </div>
        </GlassCard>

        {digest && (
          <GlassCard>
            <h2 className="mb-3 flex items-center gap-2 text-base font-bold">
              <Mail className="h-4 w-4 text-teal-600" /> Daily Digest & Email Outbox (PHI-Free)
            </h2>
            <p className="text-xs font-semibold text-slate-600 dark:text-slate-300">{digest.subject}</p>
            <div className="mt-3 space-y-2">
              {digest.check_on_today.map((c) => (
                <div key={c.case_id} className="rounded-lg border border-[var(--border-subtle)] p-2.5 text-xs">
                  <strong>{c.student_code} · {c.student_name}:</strong> {c.message}
                </div>
              ))}
            </div>
            <h3 className="mt-4 mb-2 text-xs font-bold uppercase text-slate-500">Email Outbox Log</h3>
            <div className="space-y-1.5 text-xs">
              {digest.recent_email_outbox.slice(0, 6).map((e) => (
                <div key={e.id} className="flex justify-between rounded-lg bg-slate-50 px-2.5 py-1.5 dark:bg-slate-900">
                  <span className="truncate">{e.recipient_email} · {e.subject}</span>
                  <span className="ml-2 font-mono text-teal-700 dark:text-teal-300">{e.status}</span>
                </div>
              ))}
            </div>
          </GlassCard>
        )}
      </div>
    </div>
  );
}
