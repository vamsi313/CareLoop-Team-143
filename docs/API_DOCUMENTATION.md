# CareLoop — API Documentation

Base URL: `/api/v1` (JSON over HTTP, JWT Bearer auth, SSE stream at `/api/v1/notifications/stream`).

## Endpoint Groups (planned)
- **Auth:** `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`
- **Student Self-Service:** `POST /student/consent`, `POST /student/consent/withdraw`, `GET /student/privacy`, `POST /student/checkin`, `GET /student/checkins`, `POST /student/friend-concern`, `GET /student/trusted-contacts`, `POST /student/trusted-contacts`, `DELETE /student/trusted-contacts/{id}`
- **Parent Public (Token-Gated):** `GET /parent/form/{token}`, `POST /parent/form/{token}`
- **Staff & Student 360:** `GET /students`, `GET /students/{id}/360` (writes `VIEW_360` audit), `POST /students/{id}/notes`, `POST /students/{id}/parent-invite`, `POST /students/{id}/parent-invite/{invite_id}/revoke`
- **Intake (Admin):** `POST /imports/preview`, `POST /imports/confirm`, `GET /imports/history`
- **Detection & Rules:** `POST /detection/run`, `GET /detection/runs`, `GET /rules`, `PUT /rules`, `GET /crisis-keywords`, `PUT /crisis-keywords`
- **Alerts, Cases & Interventions:** `GET /flags`, `GET /cases`, `GET /cases/{id}`, `POST /cases/{id}/acknowledge`, `POST /cases/{id}/reassign`, `POST /cases/{id}/dismiss`, `POST /cases/{id}/override-tier`, `POST /cases/{id}/interventions`, `PATCH /interventions/{id}`, `POST /interventions/{id}/notes`, `POST /interventions/{id}/followups`, `PATCH /followups/{id}`
- **Dashboards & Lab:** `GET /dashboards/mentor`, `GET /dashboards/counsellor`, `GET /dashboards/admin`, `GET /analytics/summary`, `GET /evaluation/backtest`
- **Admin Governance & Demo:** `GET /audit-logs`, `GET /admin/users`, `PATCH /admin/users/{id}/role`, `GET /admin/consents`, `POST /admin/reporter-identity/{concern_id}`, `GET /admin/settings`, `PUT /admin/settings`, `POST /demo/reset`, `POST /demo/load-live`, `POST /demo/shorten-timers`, `POST /demo/check-sla`
- **Notifications:** `GET /notifications`, `POST /notifications/{id}/read`, `GET /notifications/stream` (SSE)
- **System / Docs:** `GET /health`, `GET /servicenow/mapping`
