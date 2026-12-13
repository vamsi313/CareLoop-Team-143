export type TierKey = "green" | "watch" | "priority" | "urgent";

export interface TierMeta {
  key: TierKey;
  label: string;
  shortLabel: string;
  badgeClass: string;
  dotClass: string;
  slaHours: number | null;
}

export const TIER_META: Record<TierKey, TierMeta> = {
  green: {
    key: "green",
    label: "No current flag",
    shortLabel: "No flag",
    badgeClass:
      "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-800",
    dotClass: "bg-emerald-600",
    slaHours: null,
  },
  watch: {
    key: "watch",
    label: "Monitoring suggested",
    shortLabel: "Watch",
    badgeClass:
      "bg-amber-50 text-amber-900 border-amber-300 dark:bg-amber-950/60 dark:text-amber-200 dark:border-amber-800",
    dotClass: "bg-amber-500",
    slaHours: 168,
  },
  priority: {
    key: "priority",
    label: "Review recommended",
    shortLabel: "Priority",
    badgeClass:
      "bg-orange-50 text-orange-900 border-orange-300 dark:bg-orange-950/60 dark:text-orange-200 dark:border-orange-800",
    dotClass: "bg-orange-600",
    slaHours: 72,
  },
  urgent: {
    key: "urgent",
    label: "Prompt review recommended",
    shortLabel: "Urgent",
    badgeClass:
      "bg-red-50 text-red-900 border-red-300 dark:bg-red-950/70 dark:text-red-200 dark:border-red-800",
    dotClass: "bg-red-700",
    slaHours: 24,
  },
};

export function getTierMeta(tier: string | undefined | null): TierMeta {
  if (tier === "watch" || tier === "priority" || tier === "urgent" || tier === "green") {
    return TIER_META[tier];
  }
  return TIER_META.green;
}

export const ROLE_LABELS: Record<string, string> = {
  student: "Student",
  mentor: "Mentor / Advisor",
  counsellor: "Counsellor",
  financial_aid: "Financial Aid Officer",
  hostel_warden: "Hostel Warden",
  admin: "Administrator",
};
