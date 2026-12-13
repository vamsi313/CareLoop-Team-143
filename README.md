# CareLoop — Early Warning & Closed-Loop Student Care Platform

> *Notice earlier. Reach the right person. Close the loop.*
>
> **Important Notice (Synthetic Data):** All student profiles, weekly signals, interventions, and evaluation metrics in this repository are **100% synthetic** (deterministic seed `2026`). CareLoop is an assistive triage and workflow platform for trained humans — it never diagnoses, never labels a student as depressed or unsafe, and never performs automated outreach. Crisis keyword matching is a simple safety net, **not a clinical tool**.

---

## Key Capabilities
- **Multi-Signal Personal Baselines:** Combines LMS engagement, assignment timeliness, attendance, fee status, voluntary 3D mood check-ins, anonymous peer concerns, one-way parent observations, and staff notes. Compares each student against their own rolling 4-week baseline, EWMA, z-scores, and CUSUM.
- **Rules-First Explainability:** Deterministic `classic-v1` fusion with human-readable evidence strings, 3D flip reason cards, **Why NOT flagged** approved-leave guards, and **Lead-time counterfactuals** (*e.g., CareLoop Week 7 vs Conventional Week 12 = 5 weeks lead time*).
- **Closed-Loop Care Management:** Reason-based routing (`finance -> Financial Aid`, `mood/silence/peer -> Counsellor`, `attendance/academic -> Mentor / Hostel Warden`), SLA response clocks (24h / 72h / 7d) with 50% warnings and 100% auto-escalation, intervention tracking, 7-day follow-up scheduling, and automatic re-scoring.
- **Privacy & Safety by Design:** Zero face/voice/camera/microphone/keystroke emotion tracking. Strict backend RBAC & row-level filtering. Separate restricted storage for counselling notes and peer reporter identities.
- **Conceptual ServiceNow Alignment:** Includes a clearly labelled mock adapter (`backend/app/integrations/servicenow_adapter.py`) and in-app Platform Mapping documentation. **Not connected to a ServiceNow instance in this prototype.**

---

## Quick Start (Local Windows / Dev)

### 1. Prerequisites
- Python 3.11+ (tested on Python 3.14.7 with `uv`)
- Node.js 20+ and npm (tested on Node v24.15.0)
- Optional: Docker & Docker Compose (for PostgreSQL 16 + MailHog)

### 2. One-Command Start
```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1
```
Or with Docker Compose:
```bash
cp .env.example .env
docker compose up --build
```
Then open **http://localhost:5173**.

### 3. Seed & Reset Demo
```powershell
cd backend
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m app.services.seed_cli reset
```

---

## Demo Accounts (Synthetic Demo Only)
All demo accounts use the fictional password: `CareLoopDemo!2026`

| Username | Role | Purpose |
|---|---|---|
| `admin` | Administrator | CSV import, Demo Controls, Rules, Audit Log, Aggregate Analytics |
| `dr.lakshmi` | Counsellor Lead | Emotional wellbeing queue, Crisis review, Counselling-restricted notes |
| `prof.rao` | Faculty Mentor | Assigned mentees (Arjun S001, Sneha S004), Who to Check On Today |
| `prof.devi` | Faculty Mentor | Assigned mentees (Meera S002, Karthik S005) |
| `prof.khan` | Faculty Mentor | Assigned mentees (Rahul S003, Ananya S006) |
| `mr.sharma` | Financial Aid Officer | Sees only finance-routed cases (Rahul S003) |
| `ms.priya` | Hostel Warden | Sees hostel-scoped & attendance-routed cases |
| `s001` .. `s015` | Student | Onboarding consent, 3D Mood Check-in, Support a Friend, Privacy controls |

---

## Testing & Verification
```powershell
# Backend unit, acceptance (Section 8.5), and API RBAC integration tests
cd backend
.venv\Scripts\python.exe -m pytest -v
.venv\Scripts\python.exe -m ruff check app tests

# Frontend typecheck, build, and Vitest component tests
cd frontend
npm run build
npm test
```

## Documentation Index
- [Project Overview](docs/PROJECT_OVERVIEW.md)
- [System Architecture](docs/SYSTEM_ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md) & [ER Diagram](docs/ER_DIAGRAM.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [UI Design System](docs/UI_DESIGN_SYSTEM.md)
- [Privacy & Ethics](docs/PRIVACY_AND_ETHICS.md)
- [Demo Script (3-minute walkthrough)](docs/DEMO.md)
- [Control Audit](docs/CONTROL_AUDIT.md)
- [Conceptual ServiceNow Mapping](docs/SERVICENOW_MAPPING.md)
