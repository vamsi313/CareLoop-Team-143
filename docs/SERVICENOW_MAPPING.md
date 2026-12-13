# CareLoop — Conceptual ServiceNow Platform Mapping

> **Status:** Conceptual alignment only. **Not connected to a ServiceNow instance in this prototype.** Includes a clearly labelled mock adapter in `backend/app/integrations/servicenow_adapter.py`.

| CareLoop Concept | ServiceNow Equivalent | Purpose |
|---|---|---|
| `students` & `weekly_signals` | Custom Scoped Tables (`u_student_profile`, `u_student_signal`) | Normalized student & multi-channel signal storage |
| Pure Scoring Engine (`classic` + rules) | Script Include + Scheduled / Async Business Rule | Deterministic rule evaluation & explainable reason generation |
| `flags` & `cases` | Case Management extending `task` (`sn_customerservice_case` / custom `u_care_case`) | Structured human triage, assignment & lifecycle |
| `routing_rules` | Flow Designer Decision Table & Assignment Rules | Reason-based routing (Mentor, Counsellor, Financial Aid, Hostel Warden) |
| Response Timers (24h / 72h / 7d) | SLA Definitions (`contract_sla`) with 50% warning & 100% breach escalation | Time-to-first-contact tracking & auto-escalation |
| `notifications` & `email_outbox` | Notification Engine + Generic Email Templates (PHI-free) | Non-sensitive alerts & daily digests |
| `dashboards` & `analytics` | Performance Analytics (PA) Widgets & Reports | Department heatmaps, SLA compliance, closed-loop rate |
| RBAC & Sensitive Tables | Access Control Lists (ACLs) & Scoped Data Separation | Row/field-level isolation for counselling notes & peer reporters |
