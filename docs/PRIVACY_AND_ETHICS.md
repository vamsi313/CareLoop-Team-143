# CareLoop — Privacy, Ethics & Safety

## 1. Deliberate Non-Goals (Built-in Guardrails)
- **No biometric or surveillance monitoring:** No face, voice, camera, microphone, keystroke logging, or screen monitoring.
- **No clinical diagnosis:** Never labels a student as depressed, suicidal, or mentally ill. Flags indicate only *"a human review may be appropriate."*
- **No automated student outreach:** All outreach is performed by trained humans.
- **Missing data is unknown:** Never treated as negative evidence (except explicit Check-in Silence R06 when a consented previously-active student stops checking in for 2 weeks).

## 2. Language Policy
- Allowed staff tier labels: **No current flag** (Green), **Monitoring suggested** (Watch), **Review recommended** (Priority), **Prompt review recommended** (Urgent).
- Students never see numeric scores or tier labels.

## 3. Channel Protections
- **Parent channel:** Opt-in trusted contacts only, one-way only (no student data returned), single-use expiring link (7 days default), honeypot + rate limit, low soft weight, never creates Priority/Urgent alone.
- **Friend concern:** Anonymous to flagged student; reporter identity stored in `friend_reporter_identity` (excluded from normal APIs; admin access requires audited justification); capped at 3/week and 1 per friend/week.
- **Crisis safety net:** Keyword list (English + transliterated Telugu/Hindi basics, admin-editable) is a simple safety net, **not a clinical tool**. Creates immediate Prompt review case, sends generic non-sensitive notification/email, displays calm Tele-MANAS `14416` & KIRAN `1800-599-0019` helpline card without any automated reply.
