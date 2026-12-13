# CareLoop — System Architecture

## 1. Monorepo Layout
```
CareLoopAI/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers (auth, students, signals, detection, cases, analytics, admin, parent, sse)
│   │   ├── core/           # Config, security (JWT, argon2/bcrypt), RBAC dependencies, audit helper
│   │   ├── db/             # SQLAlchemy base, session, Alembic migrations
│   │   ├── integrations/   # ServiceNow adapter interface + clearly labelled mock
│   │   ├── models/         # Normalized ORM models
│   │   ├── repositories/   # Data-access layer
│   │   ├── schemas/        # Pydantic v2 request/response schemas
│   │   ├── scoring/        # PURE detection engine (no DB dependency)
│   │   └── services/       # Business workflows, routing, SLA timers, SSE, email, seed
│   └── tests/              # Unit, acceptance (8.5), API integration & RBAC tests
├── frontend/
│   ├── src/
│   │   ├── api/            # Typed API client & TanStack Query hooks
│   │   ├── components/     # UI primitives + 3D depth components (Tilt, GlassCard, HeroScene, MoodPicker, FlipCard)
│   │   ├── contexts/       # Auth, Theme, ReducedMotion, SSE Notifications
│   │   ├── pages/          # All 22 role-scoped & public screens
│   │   └── lib/            # Validators (Zod), formatters, language-safety helpers
│   └── tests/              # Vitest + Playwright E2E
├── seed/                   # personas.json, students.csv, signals_w01_w10.csv, signals_w11_w12_LIVE.csv
├── docs/                   # Architecture, schema, API, UI, privacy, ServiceNow, roadmap, demo, control audit
├── docker-compose.yml      # api, db (postgres), web, mailcatcher
└── Makefile                # dev, seed, reset-demo, test, lint
```

## 2. Layering & Purity Rules
- Presentation components contain zero database logic.
- Backend enforces RBAC and row-level filtering in FastAPI dependencies & services.
- `app/scoring/` is a pure Python package with zero DB/ORM imports, shared identically by production detection runs, Evaluation Lab backtests, lead-time counterfactuals, and pytest unit/acceptance suites.
- Sensitive tables (`intervention_notes` with `is_counselling_restricted`, `friend_reporter_identity`, `parent_concerns`) are isolated behind dedicated access paths and audit logs.
