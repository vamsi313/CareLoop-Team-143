import React, { useRef, useState } from "react";
import { useReducedMotion } from "@/contexts/ReducedMotionContext";

interface TiltCardProps {
  children: React.ReactNode;
  className?: string;
  maxTilt?: number;
  disabled?: boolean;
}

export function TiltCard({ children, className = "", maxTilt = 6, disabled = false }: TiltCardProps) {
  const { reducedMotion } = useReducedMotion();
  const cardRef = useRef<HTMLDivElement>(null);
  const [style, setStyle] = useState<React.CSSProperties>({});
  const [sheen, setSheen] = useState<{ x: number; y: number; active: boolean }>({
    x: 50,
    y: 50,
    active: false,
  });

  const isCoarsePointer =
    typeof window !== "undefined" && window.matchMedia?.("(pointer: coarse)").matches;

  const isDisabled = disabled || reducedMotion || isCoarsePointer;

  const handleMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (isDisabled || !cardRef.current) return;
    const rect = cardRef.current.getBoundingClientRect();
    const px = (e.clientX - rect.left) / Math.max(rect.width, 1);
    const py = (e.clientY - rect.top) / Math.max(rect.height, 1);
    const rotY = (px - 0.5) * 2 * maxTilt;
    const rotX = -(py - 0.5) * 2 * maxTilt;
    setStyle({
      transform: `perspective(1000px) rotateX(${rotX.toFixed(2)}deg) rotateY(${rotY.toFixed(2)}deg) translateZ(4px)`,
      transition: "transform 80ms ease-out",
    });
    setSheen({ x: px * 100, y: py * 100, active: true });
  };

  const handleLeave = () => {
    if (isDisabled) return;
    setStyle({
      transform: "perspective(1000px) rotateX(0deg) rotateY(0deg) translateZ(0px)",
      transition: "transform 240ms cubic-bezier(0.22, 1, 0.36, 1)",
    });
    setSheen((prev) => ({ ...prev, active: false }));
  };

  return (
    <div
      ref={cardRef}
      onPointerMove={handleMove}
      onPointerLeave={handleLeave}
      style={isDisabled ? undefined : style}
      className={`relative rounded-2xl will-change-transform ${className}`}
    >
      {!isDisabled && sheen.active && (
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 rounded-2xl transition-opacity duration-200"
          style={{
            background: `radial-gradient(circle at ${sheen.x}% ${sheen.y}%, rgba(255,255,255,0.16), transparent 60%)`,
          }}
        />
      )}
      {children}
    </div>
  );
}
