# CareLoop — UI Design System

## 1. Visual Identity
- **Palette:** Deep Navy (`#0B132B`) and Indigo (`#3B4CCA` / `#4F46E5`) base; Teal (`#0D9488`) primary accent; Amber (`#D97706`) for *Monitoring suggested* (Watch); Coral (`#EA580C`) for *Review recommended* (Priority); Deep Red (`#B91C1C`) exclusively for *Prompt review recommended* (Urgent); Emerald (`#059669`) for *No current flag* (Green).
- **Surfaces:** Soft light grey (`#F8FAFC`) and crisp white cards in light mode; slate-navy layered surfaces (`#0F172A` / `#1E293B`) in dark mode.
- **Tier Accessibility:** Every tier badge always renders **Icon + Text Label + Colour**, never colour alone.

## 2. 3D-Style Spatial System
- **Hero Scene (`HeroScene.tsx`):** Lazy-loaded Three.js floating translucent orbs (≤ 40 meshes, DPR ≤ 2, paused on hidden tab, static gradient fallback when WebGL is unavailable or `prefers-reduced-motion: reduce`).
- **CSS 3D Depth (`TiltCard`, `GlassCard`):** Perspective container (`perspective: 1100px`), multi-layer soft elevation shadows, max 6° pointer tilt with subtle specular sheen; automatically disabled on coarse pointers and reduced motion.
- **3D Mood Picker (`MoodPicker3D`):** 5 tactile 3D gradient buttons with hover lift, press squish, and explicit text labels.
- **Flip Reason Cards (`FlipReasonCard`):** 3D `rotateY(180deg)` flip revealing supporting evidence on the back, paired with an accessible inline-expand toggle.
- **Transitions & Parallax:** Sub-250 ms depth+fade transitions; subtle multi-layer blurred gradient parallax.
