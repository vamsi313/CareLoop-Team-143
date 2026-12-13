import { AlertCircle, AlertTriangle, CheckCircle2, Eye } from "lucide-react";
import { getTierMeta } from "@/lib/tiers";

interface TierBadgeProps {
  tier: string;
  compact?: boolean;
}

export function TierBadge({ tier, compact = false }: TierBadgeProps) {
  const meta = getTierMeta(tier);
  const Icon =
    meta.key === "urgent"
      ? AlertCircle
      : meta.key === "priority"
      ? AlertTriangle
      : meta.key === "watch"
      ? Eye
      : CheckCircle2;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${meta.badgeClass}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{compact ? meta.shortLabel : meta.label}</span>
    </span>
  );
}
