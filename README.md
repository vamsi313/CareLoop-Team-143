# CareLoop — Early Warning & Closed-Loop Student Care Platform

## Test the live demo

**Open:** [CareLoop — Team 143](https://careloop-team143.vercel.app)

**Start here:** Username: `admin` · Password: `CareLoopDemo!2026`

| Role | Username | Password |
|---|---|---|
| Administrator | `admin` | `CareLoopDemo!2026` |
| Counsellor Lead | `dr.lakshmi` | `CareLoopDemo!2026` |
| Faculty Mentor | `prof.rao` | `CareLoopDemo!2026` |
| Financial Aid Officer | `mr.sharma` | `CareLoopDemo!2026` |
| Hostel Warden | `ms.priya` | `CareLoopDemo!2026` |
| Student (Arjun) | `s001` | `CareLoopDemo!2026` |

Enter the credentials and click **Sign in**, or use a demo role button to
fill them automatically. All accounts and student records are synthetic.

### Team 143 · ServiceNow Co-Innovation Day · Track 2

**Notice earlier. Reach the right person. Close the loop.**

CareLoop helps trained campus support teams notice changes across academic and
voluntary wellbeing signals, review the reasons, and track a case through first
contact, intervention and follow-up.

[Source code](https://github.com/vamsi313/CareLoop-Team-143) ·
[Demo walkthrough](docs/DEMO.md) ·
[Architecture](docs/SYSTEM_ARCHITECTURE.md) ·
[Privacy & ethics](docs/PRIVACY_AND_ETHICS.md)

**Team:** B. Yatheeswar Reddy, Pavan Polaki, Mounika Chikatla,
Swayam Sattwik, Vamsi, Prasad Tara.

## Try the demo

**Live demo:** https://careloop-team143.vercel.app


Choose a demo role on the sign-in page, then select **Sign in**. The fictional
password for every seeded account is `CareLoopDemo!2026`.

| Explore | Account | What to look for |
|---|---|---|
| Governance | `admin` | Data import, rule versions, synthetic evaluation |
| Care review | `dr.lakshmi` | Evidence, routing and response timers |
| Mentoring | `prof.rao` | Assigned students and approved-leave context |
| Financial support | `mr.sharma` | Fee-related cases |
| Student experience | `s001` | Consent, mood check-in and support a friend |

### Suggested walkthrough

1. Sign in as a mentor and open Arjun's evidence cards.
2. Review Sneha's approved-leave guard and Meera's non-academic signals.
3. Switch to Financial Aid to see Rahul's reason-based routing.
4. Log contact on a case, inspect the follow-up, and re-score.
5. Use Admin to preview and validate the held-back W11–W12 CSV import.

## Vercel deployment

The root `vercel.json` builds the Vite frontend and the FastAPI entry point
`api/index.py` under one origin. `/api/*` reaches FastAPI; other application
routes fall back to the React entry page. Import the repository with the
**Other** application preset and keep the root directory at `./`.

The hosted configuration uses disposable SQLite in `/tmp`, automatically seeded
with synthetic records. Data can reset on a cold start and is not shared between
function instances. Tokens can also reset when an instance restarts. Background
SLA scheduling and SSE are best-effort in a serverless demo. Use a persistent
PostgreSQL database, a stable private `JWT_SECRET_KEY`, and an external scheduler
for an enduring deployment. Never submit real student information to this demo.

The lean serverless dependency list uses the engine's existing NumPy fallbacks
when scikit-learn is unavailable. Install `backend/pyproject.toml` locally for
the complete optional evaluation stack.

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
