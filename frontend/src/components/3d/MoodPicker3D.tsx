export interface MoodOption {
  value: number;
  label: string;
  emoji: string;
  gradient: string;
  ring: string;
}

const MOOD_OPTIONS: MoodOption[] = [
  {
    value: 1,
    label: "Very Low",
    emoji: "😞",
    gradient: "from-rose-500 to-red-600 text-white",
    ring: "ring-rose-400",
  },
  {
    value: 2,
    label: "Low",
    emoji: "😕",
    gradient: "from-orange-400 to-amber-600 text-white",
    ring: "ring-orange-400",
  },
  {
    value: 3,
    label: "Okay",
    emoji: "😐",
    gradient: "from-amber-300 to-yellow-500 text-slate-900",
    ring: "ring-amber-400",
  },
  {
    value: 4,
    label: "Good",
    emoji: "🙂",
    gradient: "from-teal-400 to-emerald-500 text-white",
    ring: "ring-teal-400",
  },
  {
    value: 5,
    label: "Great",
    emoji: "😊",
    gradient: "from-indigo-500 to-teal-500 text-white",
    ring: "ring-indigo-400",
  },
];

interface MoodPicker3DProps {
  value: number | null;
  onChange: (value: number) => void;
}

export function MoodPicker3D({ value, onChange }: MoodPicker3DProps) {
  return (
    <div role="radiogroup" aria-label="How are you feeling today?" className="grid grid-cols-5 gap-2.5 sm:gap-3">
      {MOOD_OPTIONS.map((opt) => {
        const selected = value === opt.value;
        return (
          <button
            key={opt.value}
            type="button"
            role="radio"
            aria-checked={selected}
            aria-label={`${opt.label} (${opt.value} out of 5)`}
            data-selected={selected}
            onClick={() => onChange(opt.value)}
            className={`mood-btn-3d flex flex-col items-center justify-center gap-1.5 rounded-2xl bg-gradient-to-br px-2 py-3.5 text-center focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-indigo-500 ${opt.gradient} ${
              selected ? `ring-4 ${opt.ring} scale-[0.98]` : "opacity-90 hover:opacity-100"
            }`}
          >
            <span className="text-2xl sm:text-3xl drop-shadow-sm" aria-hidden="true">
              {opt.emoji}
            </span>
            <span className="text-xs font-semibold tracking-tight">{opt.label}</span>
          </button>
        );
      })}
    </div>
  );
}
