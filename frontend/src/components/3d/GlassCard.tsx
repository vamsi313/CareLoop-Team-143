import React from "react";
import { TiltCard } from "./TiltCard";

interface GlassCardProps {
  children: React.ReactNode;
  className?: string;
  tilt?: boolean;
}

export function GlassCard({ children, className = "", tilt = false }: GlassCardProps) {
  const inner = (
    <div className={`glass-3d rounded-2xl p-5 ${className}`}>
      {children}
    </div>
  );
  return tilt ? <TiltCard>{inner}</TiltCard> : inner;
}
