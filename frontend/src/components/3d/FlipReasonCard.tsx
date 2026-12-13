import { useState } from "react";
import { RotateCw, ChevronDown, ChevronUp } from "lucide-react";
import { useReducedMotion } from "@/contexts/ReducedMotionContext";

interface FlipReasonCardProps {
  ruleCode: string;
  ruleGroup: string;
  ruleName: string;
  points: number;
  evidenceText: string;
  isSoft?: boolean;
}

export function FlipReasonCard({
  ruleCode,
  ruleGroup,
  ruleName,
  points,
  evidenceText,
  isSoft = false,
}: FlipReasonCardProps) {
  const { reducedMotion } = useReducedMotion();
  const [flipped, setFlipped] = useState(false);
  const [expanded, setExpanded] = useState(false);

  if (reducedMotion || expanded) {
    return (
      <div className="glass-3d rounded-2xl p-4">
        <div className="flex items-start justify-between gap-2">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold text-indigo-800 dark:bg-indigo-950 dark:text-indigo-200">
              {ruleCode} · {ruleGroup}
              {isSoft ? " (soft)" : ""}
            </span>
            <h4 className="mt-2 font-semibold text-slate-900 dark:text-slate-100">{ruleName}</h4>
          </div>
          <span className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
            +{points} pts
          </span>
        </div>
        <p className="mt-2.5 text-sm text-slate-600 dark:text-slate-300">{evidenceText}</p>
        {!reducedMotion && (
          <button
            type="button"
            onClick={() => setExpanded(false)}
            className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:underline dark:text-teal-300"
          >
            <ChevronUp className="h-3.5 w-3.5" /> Use 3D flip view
          </button>
        )}
      </div>
    );
  }

  return (
    <div className="perspective-root">
      <div
        role="button"
        tabIndex={0}
        aria-pressed={flipped}
        aria-label={`${ruleName}. Press to ${flipped ? "hide" : "reveal"} supporting evidence.`}
        onClick={() => setFlipped((f) => !f)}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            setFlipped((f) => !f);
          }
        }}
        className={`preserve-3d relative min-h-[156px] w-full cursor-pointer rounded-2xl transition-transform duration-500 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-indigo-500 ${
          flipped ? "rotate-y-180" : ""
        }`}
      >
        {/* Front */}
        <div className="glass-3d backface-hidden absolute inset-0 flex flex-col justify-between rounded-2xl p-4">
          <div className="flex items-start justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold text-indigo-800 dark:bg-indigo-950 dark:text-indigo-200">
              {ruleCode} · {ruleGroup}
              {isSoft ? " (soft)" : ""}
            </span>
            <span className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
              +{points} pts
            </span>
          </div>
          <div>
            <h4 className="text-base font-semibold text-slate-900 dark:text-slate-100">{ruleName}</h4>
            <div className="mt-2 flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
              <span className="inline-flex items-center gap-1">
                <RotateCw className="h-3.5 w-3.5" /> Flip for evidence
              </span>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  setExpanded(true);
                }}
                className="inline-flex items-center gap-1 text-teal-700 hover:underline dark:text-teal-300"
              >
                <ChevronDown className="h-3.5 w-3.5" /> Expand
              </button>
            </div>
          </div>
        </div>

        {/* Back */}
        <div className="glass-3d backface-hidden rotate-y-180 absolute inset-0 flex flex-col justify-between rounded-2xl border-teal-500/30 bg-teal-50/90 p-4 dark:bg-slate-900/95">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-teal-700 dark:text-teal-300">
              Evidence · {ruleCode}
            </span>
            <RotateCw className="h-3.5 w-3.5 text-slate-400" />
          </div>
          <p className="text-sm font-medium leading-relaxed text-slate-800 dark:text-slate-100">
            {evidenceText}
          </p>
          <span className="text-xs text-slate-500">Click to flip back</span>
        </div>
      </div>
    </div>
  );
}
