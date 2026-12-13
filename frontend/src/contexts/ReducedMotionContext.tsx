import React, { createContext, useContext, useEffect, useState } from "react";

interface ReducedMotionContextValue {
  reducedMotion: boolean;
  setReducedMotion: (val: boolean) => void;
  toggleReducedMotion: () => void;
}

const ReducedMotionContext = createContext<ReducedMotionContextValue | null>(null);

export function ReducedMotionProvider({ children }: { children: React.ReactNode }) {
  const [reducedMotion, setReducedMotion] = useState<boolean>(() => {
    const saved = localStorage.getItem("careloop_reduced_motion");
    if (saved !== null) return saved === "true";
    return Boolean(
      typeof window !== "undefined" &&
        typeof window.matchMedia === "function" &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
  });

  useEffect(() => {
    document.documentElement.classList.toggle("reduced-motion", reducedMotion);
    localStorage.setItem("careloop_reduced_motion", String(reducedMotion));
  }, [reducedMotion]);

  const toggleReducedMotion = () => setReducedMotion((prev) => !prev);

  return (
    <ReducedMotionContext.Provider value={{ reducedMotion, setReducedMotion, toggleReducedMotion }}>
      {children}
    </ReducedMotionContext.Provider>
  );
}

export function useReducedMotion() {
  const ctx = useContext(ReducedMotionContext);
  if (!ctx) throw new Error("useReducedMotion must be used within ReducedMotionProvider");
  return ctx;
}
