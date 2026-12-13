import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  HeartHandshake,
  History,
  Lock,
  PhoneCall,
  Send,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  UserPlus,
  Users,
} from "lucide-react";
import { apiFetch } from "@/api/client";
import { GlassCard } from "@/components/3d/GlassCard";
import { MoodPicker3D } from "@/components/3d/MoodPicker3D";

interface StudentPortalHome {
  profile: {
    id: number;
    student_code: string;
    name: string;
    department: string;
    year: number;
    hostel: string;
    consent_active: boolean;
  };
  privacy: {
    retention_months: number;
    signals_collected: string[];
    never_collected: string[];
  };
  trusted_contacts: { id: number; name: string; relationship: string; contact_hint: string }[];
  consent_history: { id: number; status: string; reason: string; created_at: string }[];
  checkins: { id: number; week_no: number; mood: number; chips: string[]; text: string | null; created_at: string }[];
  resources: { name: string; contact: string; type: string }[];
}

interface PeerItem {
  id: number;
  student_code: string;
  name: string;
  department: string;
}

const WEIGHING_CHIPS = ["Studies", "Money", "Health", "Home", "Friends", "Sleep", "Other"];
const FRIEND_CHIPS = [
  { id: "missing_classes", label: "Missing classes often" },
  { id: "stopped_talking", label: "Stopped talking / isolating" },
  { id: "seems_very_low", label: "Seems very low or overwhelmed" },
  { id: "giving_things_away", label: "Giving things away / urgent worry" },
  { id: "other", label: "Other worry" },
];

export function StudentHomePage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<"checkin" | "friend" | "contacts" | "history" | "privacy">("checkin");

  // Check-in form
  const [mood, setMood] = useState<number | null>(null);
  const [chips, setChips] = useState<string[]>([]);
  const [checkinText, setCheckinText] = useState("");
  const [checkinBanner, setCheckinBanner] = useState<string | null>(null);
  const [crisisCard, setCrisisCard] = useState<{
    message: string;
    helplines: { name: string; number: string }[];
  } | null>(null);

  // Friend form
  const [targetId, setTargetId] = useState<number | "">("");
  const [friendChip, setFriendChip] = useState("seems_very_low");
  const [friendNote, setFriendNote] = useState("");
  const [friendMsg, setFriendMsg] = useState<string | null>(null);
  const [friendErr, setFriendErr] = useState<string | null>(null);

  // Trusted contact form
  const [tcName, setTcName] = useState("");
  const [tcRel, setTcRel] = useState("Parent");
  const [tcHint, setTcHint] = useState("");
  const [inviteLink, setInviteLink] = useState<string | null>(null);

  const { data, isLoading, error } = useQuery({
    queryKey: ["student-me"],
    queryFn: () => apiFetch<StudentPortalHome>("/student/me"),
  });

  const { data: peers } = useQuery({
    queryKey: ["student-peers"],
    queryFn: () => apiFetch<PeerItem[]>("/student/peers"),
  });

  const checkinMut = useMutation({
    mutationFn: () =>
      apiFetch<{ crisis_support: { message: string; helplines: { name: string; number: string }[] } | null; message: string }>(
        "/student/checkin",
        {
          method: "POST",
          body: JSON.stringify({ mood, chips, text: checkinText || null }),
        }
      ),
    onSuccess: async (res) => {
      setCheckinBanner(res.message);
      setCrisisCard(res.crisis_support);
      setMood(null);
      setChips([]);
      setCheckinText("");
      await qc.invalidateQueries({ queryKey: ["student-me"] });
    },
  });

  const friendMut = useMutation({
    mutationFn: () =>
      apiFetch<{ message: string }>("/student/friend-concern", {
        method: "POST",
        body: JSON.stringify({
          target_student_id: Number(targetId),
          reason_chip: friendChip,
          note: friendNote || null,
        }),
      }),
    onSuccess: (res) => {
      setFriendErr(null);
      setFriendMsg(res.message);
      setFriendNote("");
      setTargetId("");
    },
    onError: (err) => {
      setFriendMsg(null);
      setFriendErr(err instanceof Error ? err.message : "Could not submit concern");
    },
  });

  const addContactMut = useMutation({
    mutationFn: () =>
      apiFetch("/student/trusted-contacts", {
        method: "POST",
        body: JSON.stringify({ name: tcName, relationship_label: tcRel, contact_hint: tcHint }),
      }),
    onSuccess: async () => {
      setTcName("");
      setTcHint("");
      await qc.invalidateQueries({ queryKey: ["student-me"] });
    },
  });

  const removeContactMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/student/trusted-contacts/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["student-me"] }),
  });

  const inviteMut = useMutation({
    mutationFn: (tcId: number) =>
      apiFetch<{ link_path: string }>(`/student/${data?.profile.id}/parent-invite`, {
        method: "POST",
        body: JSON.stringify({ trusted_contact_id: tcId }),
      }),
    onSuccess: (res) => setInviteLink(`${window.location.origin}${res.link_path}`),
  });

  const withdrawMut = useMutation({
    mutationFn: () => apiFetch("/student/consent/withdraw", { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["student-me"] }),
  });

  if (isLoading) return <div className="h-64 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />;
  if (error || !data) return <div className="text-red-600">Unable to load student portal.</div>;

  const toggleChip = (c: string) =>
    setChips((prev) => (prev.includes(c) ? prev.filter((x) => x !== c) : [...prev, c]));

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {/* Header Card */}
      <GlassCard tilt>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="text-xs font-semibold uppercase tracking-wider text-teal-700 dark:text-teal-300">
              {data.profile.student_code} · {data.profile.department} Year {data.profile.year} · Hostel{" "}
              {data.profile.hostel}
            </span>
            <h1 className="mt-1 text-2xl font-bold">Hi {data.profile.name.split(" ")[0]}, how are things going?</h1>
          </div>
          <div className="flex items-center gap-2 rounded-full border border-[var(--border-subtle)] px-3 py-1.5 text-xs font-semibold">
            <ShieldCheck className={`h-4 w-4 ${data.profile.consent_active ? "text-emerald-600" : "text-slate-400"}`} />
            <span>{data.profile.consent_active ? "Care-outreach consent active" : "Consent paused"}</span>
          </div>
        </div>

        {/* Sub-navigation */}
        <div className="mt-5 flex flex-wrap gap-2">
          {[
            { id: "checkin", label: "Check-in", icon: HeartHandshake },
            { id: "friend", label: "Support a Friend", icon: Users },
            { id: "contacts", label: "Trusted Contacts", icon: UserPlus },
            { id: "history", label: "My History & Resources", icon: History },
            { id: "privacy", label: "Privacy & Consent", icon: Lock },
          ].map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id as typeof tab)}
                className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                  active
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "border border-[var(--border-subtle)] hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>
      </GlassCard>

      {/* TAB 1: Check-in */}
      {tab === "checkin" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <GlassCard className="lg:col-span-2">
            <h2 className="text-lg font-bold">Weekly Check-in</h2>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Voluntary self check-in. Shared only with your care team when needed.
            </p>

            {crisisCard && (
              <div
                role="status"
                className="mt-4 rounded-2xl border border-teal-300 bg-teal-50 p-4 text-slate-900 dark:border-teal-800 dark:bg-teal-950/60 dark:text-slate-100"
              >
                <div className="flex items-center gap-2 font-bold text-teal-800 dark:text-teal-200">
                  <PhoneCall className="h-5 w-5" />
                  <span>{crisisCard.message}</span>
                </div>
                <div className="mt-3 grid gap-2 sm:grid-cols-2">
                  {crisisCard.helplines.map((h) => (
                    <div key={h.number} className="rounded-xl bg-white/90 px-3 py-2 text-sm dark:bg-slate-900">
                      <div className="font-semibold">{h.name}</div>
                      <div className="text-base font-bold text-teal-700 dark:text-teal-300">{h.number}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {checkinBanner && !crisisCard && (
              <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-200">
                {checkinBanner}
              </div>
            )}

            <div className="mt-5 space-y-5">
              <div>
                <label className="mb-2 block text-xs font-semibold uppercase tracking-wider text-slate-500">
                  1. Pick your mood
                </label>
                <MoodPicker3D value={mood} onChange={setMood} />
              </div>

              <div>
                <label className="mb-2 block text-xs font-semibold uppercase tracking-wider text-slate-500">
                  2. What is weighing on you? (optional)
                </label>
                <div className="flex flex-wrap gap-2">
                  {WEIGHING_CHIPS.map((c) => (
                    <button
                      key={c}
                      type="button"
                      onClick={() => toggleChip(c)}
                      className={`rounded-full px-3 py-1.5 text-xs font-semibold transition ${
                        chips.includes(c)
                          ? "bg-teal-600 text-white"
                          : "border border-[var(--border-subtle)] hover:bg-slate-100 dark:hover:bg-slate-800"
                      }`}
                    >
                      {c}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label htmlFor="checkin-note" className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-500">
                  3. Anything you want your care team to know? (optional)
                </label>
                <textarea
                  id="checkin-note"
                  rows={3}
                  value={checkinText}
                  onChange={(e) => setCheckinText(e.target.value)}
                  placeholder="Share freely in your own words..."
                  className="w-full rounded-xl border border-[var(--border-subtle)] bg-white/70 p-3 text-sm focus:border-indigo-500 focus:outline-none dark:bg-slate-950/60"
                />
              </div>

              <button
                type="button"
                disabled={mood === null || checkinMut.isPending}
                onClick={() => checkinMut.mutate()}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-teal-600 px-5 py-2.5 text-sm font-semibold text-white shadow-md hover:brightness-110 disabled:opacity-50"
              >
                <Send className="h-4 w-4" />
                <span>{checkinMut.isPending ? "Saving..." : "Submit Check-in"}</span>
              </button>
            </div>
          </GlassCard>

          <GlassCard tilt>
            <h3 className="text-sm font-bold">Support Resources (24x7)</h3>
            <div className="mt-3 space-y-2.5">
              {data.resources.map((r) => (
                <div key={r.name} className="rounded-xl border border-[var(--border-subtle)] p-3">
                  <div className="text-xs font-semibold">{r.name}</div>
                  <div className="mt-0.5 text-sm font-bold text-teal-700 dark:text-teal-300">{r.contact}</div>
                  <div className="text-[11px] text-slate-500">{r.type}</div>
                </div>
              ))}
            </div>
          </GlassCard>
        </div>
      )}

      {/* TAB 2: Support a Friend */}
      {tab === "friend" && (
        <GlassCard className="max-w-2xl">
          <h2 className="text-lg font-bold">I am worried about someone</h2>
          <p className="mt-1 text-sm text-teal-700 dark:text-teal-300 font-medium">
            Your name is never shown to them. Staff see only "a peer". (Limit: 3 reports per week.)
          </p>

          {friendMsg && (
            <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-200">
              {friendMsg}
            </div>
          )}
          {friendErr && (
            <div className="mt-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/50 dark:text-red-200">
              {friendErr}
            </div>
          )}

          <div className="mt-5 space-y-4">
            <div>
              <label htmlFor="friend-select" className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                Select friend
              </label>
              <select
                id="friend-select"
                value={targetId}
                onChange={(e) => setTargetId(e.target.value ? Number(e.target.value) : "")}
                className="mt-1 w-full rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-2 text-sm dark:bg-slate-950"
              >
                <option value="">Choose a student...</option>
                {peers?.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.student_code} · {p.department})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <span className="block text-xs font-semibold text-slate-600 dark:text-slate-300">What have you noticed?</span>
              <div className="mt-2 flex flex-wrap gap-2">
                {FRIEND_CHIPS.map((fc) => (
                  <button
                    key={fc.id}
                    type="button"
                    onClick={() => setFriendChip(fc.id)}
                    className={`rounded-full px-3 py-1.5 text-xs font-semibold transition ${
                      friendChip === fc.id
                        ? "bg-indigo-600 text-white"
                        : "border border-[var(--border-subtle)] hover:bg-slate-100 dark:hover:bg-slate-800"
                    }`}
                  >
                    {fc.label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label htmlFor="friend-note" className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                Optional context for the care team
              </label>
              <textarea
                id="friend-note"
                rows={3}
                value={friendNote}
                onChange={(e) => setFriendNote(e.target.value)}
                placeholder="Share gently what you noticed..."
                className="mt-1 w-full rounded-xl border border-[var(--border-subtle)] bg-white p-3 text-sm dark:bg-slate-950"
              />
            </div>

            <button
              type="button"
              disabled={!targetId || friendMut.isPending}
              onClick={() => friendMut.mutate()}
              className="rounded-xl bg-gradient-to-r from-indigo-600 to-teal-600 px-5 py-2.5 text-sm font-semibold text-white shadow-md disabled:opacity-50"
            >
              {friendMut.isPending ? "Sending..." : "Submit anonymously"}
            </button>
          </div>
        </GlassCard>
      )}

      {/* TAB 3: Trusted Contacts */}
      {tab === "contacts" && (
        <div className="grid gap-6 md:grid-cols-2">
          <GlassCard>
            <h2 className="text-lg font-bold">Nominated Trusted Contacts (max 2)</h2>
            <p className="mt-1 text-xs text-slate-500">
              One-way channel only: guardians can share what they notice, but never see your grades, attendance, or flags.
            </p>
            <div className="mt-4 space-y-3">
              {data.trusted_contacts.length === 0 ? (
                <p className="text-sm text-slate-500">No trusted contacts nominated yet.</p>
              ) : (
                data.trusted_contacts.map((tc) => (
                  <div key={tc.id} className="flex items-center justify-between rounded-xl border border-[var(--border-subtle)] p-3">
                    <div>
                      <div className="text-sm font-semibold">{tc.name}</div>
                      <div className="text-xs text-slate-500">
                        {tc.relationship} · {tc.contact_hint}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => inviteMut.mutate(tc.id)}
                        className="rounded-lg bg-teal-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-teal-700"
                      >
                        Create 1-way link
                      </button>
                      <button
                        type="button"
                        aria-label={`Remove ${tc.name}`}
                        onClick={() => removeContactMut.mutate(tc.id)}
                        className="rounded-lg p-1.5 text-slate-400 hover:text-red-600"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                ))
              )}

              {inviteLink && (
                <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-3 text-xs dark:border-indigo-900 dark:bg-indigo-950/60">
                  <div className="font-semibold">Single-use 7-day guardian link generated:</div>
                  <a href={inviteLink} className="mt-1 block break-all font-mono text-indigo-700 underline dark:text-indigo-300">
                    {inviteLink}
                  </a>
                </div>
              )}
            </div>
          </GlassCard>

          <GlassCard>
            <h2 className="text-lg font-bold">Add Trusted Contact</h2>
            <div className="mt-4 space-y-3">
              <input
                type="text"
                value={tcName}
                onChange={(e) => setTcName(e.target.value)}
                placeholder="Parent / Guardian Name"
                className="w-full rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-2 text-sm dark:bg-slate-950"
              />
              <select
                value={tcRel}
                onChange={(e) => setTcRel(e.target.value)}
                className="w-full rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-2 text-sm dark:bg-slate-950"
              >
                <option value="Parent">Parent</option>
                <option value="Guardian">Guardian</option>
              </select>
              <input
                type="text"
                value={tcHint}
                onChange={(e) => setTcHint(e.target.value)}
                placeholder="Email or phone hint"
                className="w-full rounded-xl border border-[var(--border-subtle)] bg-white px-3 py-2 text-sm dark:bg-slate-950"
              />
              <button
                type="button"
                disabled={!tcName.trim() || !tcHint.trim() || data.trusted_contacts.length >= 2 || addContactMut.isPending}
                onClick={() => addContactMut.mutate()}
                className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
              >
                Save Contact
              </button>
            </div>
          </GlassCard>
        </div>
      )}

      {/* TAB 4: My Check-in History & Resources */}
      {tab === "history" && (
        <GlassCard>
          <h2 className="text-lg font-bold">My Check-in History</h2>
          <p className="mt-1 text-xs text-slate-500">
            For your wellbeing and privacy, CareLoop never displays automated risk scores to students.
          </p>
          <div className="mt-4 space-y-2.5">
            {data.checkins.length === 0 ? (
              <p className="text-sm text-slate-500">No check-ins submitted yet.</p>
            ) : (
              data.checkins.map((c) => (
                <div key={c.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--border-subtle)] p-3">
                  <div>
                    <span className="text-xs font-semibold text-indigo-600 dark:text-indigo-300">Week {c.week_no}</span>
                    <span className="mx-2 text-slate-300">·</span>
                    <span className="text-sm font-semibold">Mood: {c.mood}/5</span>
                    {c.chips.length > 0 && (
                      <span className="ml-2 text-xs text-slate-500">({c.chips.join(", ")})</span>
                    )}
                    {c.text && <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{c.text}</p>}
                  </div>
                  <span className="text-xs text-slate-400">{new Date(c.created_at).toLocaleDateString()}</span>
                </div>
              ))
            )}
          </div>
        </GlassCard>
      )}

      {/* TAB 5: Privacy & Consent */}
      {tab === "privacy" && (
        <GlassCard>
          <h2 className="text-lg font-bold">Privacy & Transparency</h2>
          <p className="mt-1 text-xs text-slate-500">
            Retention period: {data.privacy.retention_months} months. You control your care-outreach consent.
          </p>
          <div className="mt-4 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-amber-200 bg-amber-50/70 p-4 dark:border-amber-900 dark:bg-amber-950/30">
            <div className="flex items-start gap-3">
              <ShieldAlert className="mt-0.5 h-5 w-5 text-amber-700 dark:text-amber-300" />
              <div className="text-sm">
                <strong>Withdraw consent:</strong> Stops scoring and automated flag creation immediately. This
                action is audit-logged.
              </div>
            </div>
            {data.profile.consent_active && (
              <button
                type="button"
                disabled={withdrawMut.isPending}
                onClick={() => withdrawMut.mutate()}
                className="rounded-xl border border-red-300 bg-red-600 px-4 py-2 text-xs font-semibold text-white hover:bg-red-700"
              >
                Withdraw Consent
              </button>
            )}
          </div>
          <div className="mt-4 space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Consent Ledger</h3>
            {data.consent_history.map((ch) => (
              <div key={ch.id} className="flex justify-between rounded-lg border border-[var(--border-subtle)] px-3 py-2 text-xs">
                <span>
                  <strong className="capitalize">{ch.status}</strong> — {ch.reason}
                </span>
                <span className="text-slate-400">{new Date(ch.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        </GlassCard>
      )}
    </div>
  );
}
