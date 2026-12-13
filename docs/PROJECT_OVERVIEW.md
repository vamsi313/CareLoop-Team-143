# CareLoop — Project Overview

*Notice earlier. Reach the right person. Close the loop.*

## 1. Context & Problem
- Hackathon context (Track 02: Early Warning System — "Spot students who may need help before crisis"):
  - Given scenario facts: 40% rise in mental-health referrals, 12 departments with fragmented student support, typical 3-week wait for a first appointment.
- CareLoop is a privacy-first, explainable early-warning and closed-loop care-management platform for universities.

## 2. Core Principles
- **Personal baselines:** Each student is compared primarily against their own historical rolling baseline (EWMA, z-scores, CUSUM), not just cohort averages.
- **No diagnosis, no surveillance:** Zero face/voice/camera/microphone/keystroke emotion tracking. Never labels a student as depressed, mentally ill, or unsafe. Missing data is **unknown**, never negative evidence.
- **No automated outreach:** Flags mean only *"a human review may be appropriate."*
- **Closed care loop:** Multi-signal intake → rules-first explainable fusion → reason-based routing → response SLA timers → logged intervention & follow-up → re-scoring to verify recovery → evaluation lab (synthetic cohort).

## 3. Tech Stack Summary
- **Frontend:** React 19, Vite, TypeScript (strict), Tailwind CSS, shadcn/ui-style primitives (Radix), React Router, TanStack Query, React Hook Form + Zod, Recharts, Lucide React, Motion, Three.js (lazy-loaded hero scene) + CSS 3D depth system.
- **Backend:** Python, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, PostgreSQL (with SQLite dev fallback when Docker/Postgres is unavailable), APScheduler, Server-Sent Events (SSE), SMTP / console email outbox.
- **Analytics & Detection (No LLM dependency):** Pure deterministic ruleset (`classic` + feature-flagged extended rules), pandas, numpy, scikit-learn (Isolation Forest corroboration + Eval Lab Logistic Regression challenger), scipy, VADER sentiment + custom lexicon.
- **Testing:** pytest, Vitest + React Testing Library, Playwright, Ruff, ESLint.
