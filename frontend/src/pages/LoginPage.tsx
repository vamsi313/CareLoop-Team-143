import { Suspense, lazy, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ArrowRight, Eye, HeartHandshake, Lock, ShieldCheck, Sparkles } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { GlassCard } from "@/components/3d/GlassCard";
import { TiltCard } from "@/components/3d/TiltCard";

const LazyHeroScene = lazy(() =>
  import("@/components/3d/HeroScene").then((m) => ({ default: m.HeroScene }))
);

const loginSchema = z.object({
  username: z.string().min(2, "Enter your username or email"),
  password: z.string().min(3, "Enter your password"),
});

type LoginFormValues = z.infer<typeof loginSchema>;

const DEMO_ACCOUNTS = [
  { label: "Admin", username: "admin", role: "Governance & Import" },
  { label: "Counsellor (Dr. Lakshmi)", username: "dr.lakshmi", role: "Lead Counsellor" },
  { label: "Mentor (Prof. Rao)", username: "prof.rao", role: "Faculty Mentor" },
  { label: "Financial Aid (Mr. Sharma)", username: "mr.sharma", role: "Fee Routing" },
  { label: "Hostel Warden (Ms. Priya)", username: "ms.priya", role: "Hostel Support" },
  { label: "Student (Arjun S001)", username: "s001", role: "Student Portal" },
];

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { username: "", password: "" },
  });

  const onSubmit = async (data: LoginFormValues) => {
    setServerError(null);
    try {
      const user = await login(data.username, data.password);
      if (user.role === "student" && !user.onboarding_completed) {
        navigate("/app/onboarding");
      } else {
        navigate("/app");
      }
    } catch (err) {
      setServerError(err instanceof Error ? err.message : "Sign-in failed");
    }
  };

  return (
    <div className="relative min-h-screen overflow-hidden bg-slate-950 text-white">
      <Suspense fallback={<div className="absolute inset-0 bg-gradient-to-br from-indigo-950 via-slate-900 to-teal-950" />}>
        <LazyHeroScene />
      </Suspense>

      <div className="relative z-10 mx-auto flex min-h-screen max-w-6xl flex-col justify-center px-4 py-10 sm:px-6 lg:grid lg:grid-cols-12 lg:items-center lg:gap-10">
        {/* Hero Pitch */}
        <div className="mb-8 space-y-6 lg:col-span-7 lg:mb-0">
          <div className="inline-flex items-center gap-2 rounded-full border border-teal-400/30 bg-teal-500/15 px-3.5 py-1 text-xs font-semibold text-teal-200 backdrop-blur-md">
            <Sparkles className="h-3.5 w-3.5" />
            <span>CareLoop · Track 02 Early Warning System (Synthetic Demo)</span>
          </div>

          <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl">
            Notice earlier.{" "}
            <span className="bg-gradient-to-r from-teal-300 to-indigo-300 bg-clip-text text-transparent">
              Reach the right person.
            </span>{" "}
            Close the loop.
          </h1>

          <p className="max-w-xl text-base leading-relaxed text-slate-200">
            CareLoop combines academic patterns, personal baselines, voluntary student check-ins, and
            consented peer or guardian signals into plain-language review flags—routing each case to
            the right human support team with response timers and outcome tracking.
          </p>

          <div className="grid gap-3 sm:grid-cols-3">
            <TiltCard className="rounded-2xl border border-white/15 bg-white/10 p-4 backdrop-blur-md">
              <div className="text-2xl font-bold text-amber-300">40%</div>
              <div className="mt-1 text-xs text-slate-200">
                Rise in mental-health referrals (scenario brief)
              </div>
            </TiltCard>
            <TiltCard className="rounded-2xl border border-white/15 bg-white/10 p-4 backdrop-blur-md">
              <div className="text-2xl font-bold text-teal-300">12 Depts</div>
              <div className="mt-1 text-xs text-slate-200">
                Fragmented student support unified by reason-based routing
              </div>
            </TiltCard>
            <TiltCard className="rounded-2xl border border-white/15 bg-white/10 p-4 backdrop-blur-md">
              <div className="text-2xl font-bold text-indigo-300">3 Weeks</div>
              <div className="mt-1 text-xs text-slate-200">
                Typical wait for first appointment without early triage
              </div>
            </TiltCard>
          </div>

          <div className="flex flex-wrap gap-4 text-xs text-slate-300">
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck className="h-4 w-4 text-teal-300" /> No camera, mic, or emotion AI
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Eye className="h-4 w-4 text-indigo-300" /> Explainable rules + Why NOT flagged
            </span>
            <span className="inline-flex items-center gap-1.5">
              <HeartHandshake className="h-4 w-4 text-amber-300" /> Human-only outreach
            </span>
          </div>
        </div>

        {/* Login Card */}
        <div className="lg:col-span-5">
          <GlassCard tilt className="border-white/20 bg-white/95 text-slate-900 dark:bg-slate-900/95 dark:text-slate-100">
            <div className="mb-5 flex items-center justify-between">
              <div>
                <h2 className="text-xl font-bold">Sign in to CareLoop</h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Role-based access enforced on backend APIs
                </p>
              </div>
              <Lock className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
            </div>

            {serverError && (
              <div role="alert" className="mb-4 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-800 dark:border-red-900 dark:bg-red-950/60 dark:text-red-200">
                {serverError}
              </div>
            )}

            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
              <div>
                <label htmlFor="username" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Username or Email
                </label>
                <input
                  id="username"
                  type="text"
                  autoComplete="username"
                  {...register("username")}
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  placeholder="e.g. prof.rao or admin"
                />
                {errors.username && (
                  <p className="mt-1 text-xs text-red-600">{errors.username.message}</p>
                )}
              </div>

              <div>
                <label htmlFor="password" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Password
                </label>
                <input
                  id="password"
                  type="password"
                  autoComplete="current-password"
                  {...register("password")}
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  placeholder="••••••••"
                />
                {errors.password && (
                  <p className="mt-1 text-xs text-red-600">{errors.password.message}</p>
                )}
              </div>

              <button
                type="submit"
                disabled={isSubmitting}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-teal-600 px-4 py-2.5 text-sm font-semibold text-white shadow-md transition hover:brightness-110 disabled:opacity-60"
              >
                <span>{isSubmitting ? "Signing in..." : "Sign in"}</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </form>

            {/* Quick demo role switcher */}
            <div className="mt-5 border-t border-slate-200 pt-4 dark:border-slate-800">
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                Synthetic Demo Quick-Fill (password: <code className="rounded bg-slate-100 px-1 dark:bg-slate-800">CareLoopDemo!2026</code>)
              </p>
              <div className="grid grid-cols-2 gap-1.5">
                {DEMO_ACCOUNTS.map((acc) => (
                  <button
                    key={acc.username}
                    type="button"
                    onClick={() => {
                      setValue("username", acc.username, { shouldValidate: true });
                      setValue("password", "CareLoopDemo!2026", { shouldValidate: true });
                    }}
                    className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-left text-xs transition hover:border-indigo-400 hover:bg-indigo-50/60 dark:border-slate-700 dark:hover:bg-indigo-950/40"
                  >
                    <div className="font-semibold text-slate-800 dark:text-slate-100">{acc.label}</div>
                    <div className="text-[10px] text-slate-500">{acc.role}</div>
                  </button>
                ))}
              </div>
            </div>
          </GlassCard>
        </div>
      </div>
    </div>
  );
}
