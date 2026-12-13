# CareLoop — Database Schema

Normalized relational schema managed via Alembic migrations (`DATABASE_URL` supports PostgreSQL 16 in production/Docker and SQLite for local dev).

## Tables
- **Identity & Org:** `departments`, `roles`, `users`, `students`, `consents`, `trusted_contacts`
- **Signals & Events:** `weekly_signals`, `lms_events`, `checkins`, `friend_concerns`, `friend_reporter_identity` (restricted), `parent_invites`, `parent_concerns` (restricted), `staff_notes`, `leave_records`
- **Detection & Rules:** `detection_rules` (versioned JSON config), `detection_runs`, `flags`, `flag_evidence`
- **Care Loop & Routing:** `routing_rules`, `cases`, `interventions`, `intervention_notes` (`is_counselling_restricted`), `followups`
- **Comms & Governance:** `notifications`, `email_outbox`, `audit_logs`, `import_batches`, `import_errors`, `system_settings`, `eval_labels` (synthetic ground truth for Evaluation Lab only)

## Key Constraints & Indexes
- Unique constraints on `users.email`, `students.student_code`, `parent_invites.token_hash`, `(weekly_signals.student_id, type, week_no)`.
- Duplicate open-flag prevention via active-flag checks & unique partial/composite handling per student/ruleset cycle.
- Foreign keys with explicit `ON DELETE` policies and indexes on `student_id`, `week_no`, `tier`, `status`, `created_at`.
