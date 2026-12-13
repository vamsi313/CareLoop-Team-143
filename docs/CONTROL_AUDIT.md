# CareLoop — Interactive Control Audit

Every rendered interactive control is mapped to its handler and observable backend/UI state change. Verified by unit tests, API integration tests, and Playwright E2E smoke tests.

| Screen | Control | Type | Handler / Component | API / State Effect | Verified |
|---|---|---|---|---|---|
| Login (`/login`) | Username/Password & Sign in | Form + Submit | `LoginPage.onSubmit` | `POST /api/v1/auth/login` -> stores JWT, navigates to `/app` or `/app/onboarding` | Yes |
| Login (`/login`) | Demo Role Quick-Fill pills | Buttons | `setValue` | Populates username & demo password for selected role | Yes |
| AppShell | Sidebar NavLinks | Links | `NavLink` | Navigates to role-authorised route | Yes |
| AppShell | Global student search | Search form | `handleSearch` | Navigates to `/app/students?q=...` | Yes |
| AppShell | Theme & Motion toggles | Buttons | `toggleTheme` / `toggleReducedMotion` | Toggles `.dark` / `.reduced-motion` classes & `localStorage` | Yes |
| Student Onboarding | Consent checkboxes & Save | Checkboxes + Button | `updateConsent` | `POST /api/v1/student/consent` -> updates consent ledger & navigates | Yes |
| Student Home | 3D Mood Picker & Submit Check-in | Radio group + Form | `MoodPicker3D` + `checkinMut` | `POST /api/v1/student/checkin` -> stores mood, re-scores, shows helpline card if crisis | Yes |
| Student Home | Support a Friend form | Select + Chips + Submit | `friendMut` | `POST /api/v1/student/friend-concern` -> stores anonymous peer concern & re-scores | Yes |
| Student Home | Trusted Contacts & 1-way Link | Form + Button | `addContactMut` / `inviteMut` | `POST /api/v1/student/trusted-contacts`, `POST /api/v1/students/{id}/parent-invite` | Yes |
| Student Home | Withdraw Consent button | Button | `withdrawMut` | `POST /api/v1/student/consent/withdraw` -> pauses scoring & closes flags | Yes |
| Parent Public Form | Choice chips, frequency & Submit | Chips + Form | `submitMut` | `POST /api/v1/parent/form/{token}` -> single-use submission, zero data returned | Yes |
| Student Directory | Search, Dept, Year, Tier, Pager | Inputs + Buttons | `StudentsDirectoryPage` | `GET /api/v1/students?...` | Yes |
| Student 360 | FlipReasonCards & Expand toggle | 3D Cards + Button | `FlipReasonCard` | Flips 180° or expands inline to show rule evidence | Yes |
| Student 360 | Staff Notes & Restricted toggle | Form + Checkbox | `addNoteMut` | `POST /api/v1/students/{id}/notes` | Yes |
| Student 360 | Parent Invite / Revoke / Verify | Buttons | `inviteMut` / `revokeMut` / `verifyParentMut` | Manages parent invite lifecycle & staff verification | Yes |
| Alert Center | Tier, Status, Dept, Reason filters | Selects + Search | `AlertCenterPage` | `GET /api/v1/cases?...` | Yes |
| Case Detail | Acknowledge / Reassign / Override / Dismiss | Buttons + Select | `ackMut` / `reassignMut` / `overrideMut` / `dismissMut` | `POST /api/v1/cases/{id}/*` with mandatory reason & audit | Yes |
| Case Detail | Log Contact & Create Intervention | Form + Button | `createIntMut` | `POST /api/v1/cases/{id}/interventions` -> stops SLA timer & records first contact | Yes |
| Case Detail / Follow-ups | Support Accepted / Unable to Contact | Buttons | `completeFollowupMut` | `PATCH /api/v1/followups/{id}` -> re-scores & closes loop or schedules 7-day retry | Yes |
| Data Import | Preview & Validate / Confirm Import | File + Buttons | `previewMut` / `confirmMut` | `POST /api/v1/imports/preview` & `/confirm` -> validates, imports, runs detection | Yes |
| Rules & Settings | Save New Version / Toggle Flags / Keywords | Inputs + Buttons | `saveRuleMut` / `toggleFlagMut` / `saveKwMut` | `PUT /api/v1/rules`, `/admin/settings`, `/crisis-keywords` | Yes |
| Users & Consent | Role selector | Select | `roleMut` | `PATCH /api/v1/admin/users/{id}/role` -> updates role & writes audit | Yes |
| Demo Controls | Reset / Load Live / Run Detection / Escalate | Buttons | `resetMut` / `liveMut` / `detectMut` / `timerMut` | `POST /api/v1/demo/*` & `/detection/run` | Yes |
| Notifications | Mark Read / Mark All Read | Buttons | `markReadMut` / `readAllMut` | `POST /api/v1/notifications/*` + live SSE stream | Yes |
