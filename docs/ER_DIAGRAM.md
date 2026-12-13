# CareLoop — Entity Relationship Diagram

```mermaid
erDiagram
    DEPARTMENTS ||--o{ STUDENTS : belongs_to
    USERS ||--o{ STUDENTS : mentors
    STUDENTS ||--o{ CONSENTS : has
    STUDENTS ||--o{ TRUSTED_CONTACTS : nominates
    STUDENTS ||--o{ WEEKLY_SIGNALS : generates
    STUDENTS ||--o{ LMS_EVENTS : logs
    STUDENTS ||--o{ CHECKINS : submits
    STUDENTS ||--o{ LEAVE_RECORDS : takes
    STUDENTS ||--o{ FRIEND_CONCERNS : about
    FRIEND_CONCERNS ||--|| FRIEND_REPORTER_IDENTITY : restricted_reporter
    STUDENTS ||--o{ PARENT_INVITES : triggers
    PARENT_INVITES ||--o| PARENT_CONCERNS : receives
    STUDENTS ||--o{ STAFF_NOTES : receives
    DETECTION_RUNS ||--o{ FLAGS : produces
    STUDENTS ||--o{ FLAGS : triggers
    FLAGS ||--o{ FLAG_EVIDENCE : explains
    FLAGS ||--o| CASES : opens
    CASES ||--o{ INTERVENTIONS : contains
    INTERVENTIONS ||--o{ INTERVENTION_NOTES : records
    INTERVENTIONS ||--o{ FOLLOWUPS : schedules
    USERS ||--o{ INTERVENTIONS : assigned_to
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ AUDIT_LOGS : performs
```
