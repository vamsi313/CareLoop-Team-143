import asyncio
import csv
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import STAFF_ROLES, get_current_user, require_roles
from app.core.security import decode_token
from app.db.session import get_db
from app.models.care import Case, RoutingRule
from app.models.detection import DetectionRule
from app.models.enums import AlertStatus, RoleName
from app.models.signal import FriendConcern, FriendReporterIdentity, WeeklySignal
from app.models.student import Consent, Student
from app.models.system import AuditLog, EmailOutbox, Notification, SystemSetting
from app.models.user import Role, User
from app.services.audit import write_audit
from app.services.care_service import check_and_escalate_slas
from app.services.detection_service import run_detection_pipeline
from app.services.seed_service import seed_database
from app.services.sse_bus import sse_bus

router = APIRouter(tags=["admin_and_notifications"])


class RulesUpdateIn(BaseModel):
    name: str = Field(..., min_length=3, max_length=80)
    config_json: dict


class RoutingRuleIn(BaseModel):
    reason_group: str
    target_role: str
    secondary_role: str | None = None
    priority: int = 10
    description: str = ""
    is_active: bool = True


class CrisisKeywordsIn(BaseModel):
    keywords: list[str] = Field(..., min_length=1)


class UserRoleUpdateIn(BaseModel):
    role: str
    is_active: bool = True


class SettingsUpdateIn(BaseModel):
    data_retention_months: int = Field(12, ge=1, le=60)
    feature_flags: dict[str, bool]


class ReporterIdentityAccessIn(BaseModel):
    purpose: str = Field(..., min_length=10, max_length=300)


# --- Rules, Routing, Crisis Keywords ---
@router.get("/rules")
def get_rules(
    _user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.scalars(select(DetectionRule).order_by(DetectionRule.id.desc())).all()
    return [
        {
            "id": r.id,
            "version": r.version,
            "name": r.name,
            "config_json": r.config_json,
            "is_active": r.is_active,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.put("/rules")
def update_rules(
    payload: RulesUpdateIn,
    admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    existing = db.scalars(select(DetectionRule)).all()
    for r in existing:
        r.is_active = False
    next_ver = f"classic-v{len(existing) + 1}"
    new_rule = DetectionRule(
        version=next_ver,
        name=payload.name,
        config_json=payload.config_json,
        is_active=True,
        created_by_id=admin.id,
    )
    db.add(new_rule)
    write_audit(db, actor=admin, action="RULESET_UPDATED", target_type="detection_rule", target_id=next_ver)
    db.commit()
    return {"version": new_rule.version, "name": new_rule.name}


@router.get("/routing-rules")
def get_routing_rules(
    _user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.scalars(select(RoutingRule).order_by(RoutingRule.priority)).all()
    return [
        {
            "id": r.id,
            "reason_group": r.reason_group,
            "target_role": r.target_role,
            "secondary_role": r.secondary_role,
            "priority": r.priority,
            "description": r.description,
            "is_active": r.is_active,
        }
        for r in rows
    ]


@router.put("/routing-rules")
def update_routing_rules(
    payload: list[RoutingRuleIn],
    admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    for item in payload:
        existing = db.scalar(select(RoutingRule).where(RoutingRule.reason_group == item.reason_group))
        if existing:
            existing.target_role = item.target_role
            existing.secondary_role = item.secondary_role
            existing.priority = item.priority
            existing.description = item.description
            existing.is_active = item.is_active
        else:
            db.add(RoutingRule(**item.model_dump()))
    write_audit(db, actor=admin, action="ROUTING_RULES_UPDATED", target_type="routing_rule", target_id="batch")
    db.commit()
    return {"updated": len(payload)}


@router.get("/crisis-keywords")
def get_crisis_keywords_endpoint(
    _admin: User = Depends(require_roles(RoleName.ADMIN, RoleName.COUNSELLOR)),
    db: Session = Depends(get_db),
) -> dict:
    row = db.get(SystemSetting, "crisis_keywords")
    return {"keywords": row.value_json.get("keywords", []) if row else []}


@router.put("/crisis-keywords")
def update_crisis_keywords(
    payload: CrisisKeywordsIn,
    admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    cleaned = [k.strip() for k in payload.keywords if k.strip()]
    row = db.get(SystemSetting, "crisis_keywords")
    if row:
        row.value_json = {"keywords": cleaned}
    else:
        db.add(SystemSetting(key="crisis_keywords", value_json={"keywords": cleaned}))
    write_audit(
        db,
        actor=admin,
        action="CRISIS_KEYWORDS_UPDATED",
        target_type="system_setting",
        target_id="crisis_keywords",
        details={"count": len(cleaned)},
    )
    db.commit()
    return {"keywords": cleaned}


# --- Admin Users, Consents, Audit Logs, Restricted Reporter Identity ---
@router.get("/admin/users")
def list_users(
    _admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.scalars(select(User).order_by(User.id)).all()
    return [
        {
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "hostel_scope": u.hostel_scope,
            "is_counsellor_lead": u.is_counsellor_lead,
            "is_active": u.is_active,
        }
        for u in rows
    ]


@router.patch("/admin/users/{user_id}/role")
def update_user_role(
    user_id: int,
    payload: UserRoleUpdateIn,
    admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    target = db.get(User, user_id)
    role_obj = db.scalar(select(Role).where(Role.name == payload.role))
    if not target or not role_obj:
        raise HTTPException(status_code=404, detail="User or role not found")
    old_role = target.role
    target.role = role_obj.name
    target.role_id = role_obj.id
    target.is_active = payload.is_active
    write_audit(
        db,
        actor=admin,
        action="PERMISSION_CHANGED",
        target_type="user",
        target_id=target.id,
        details={"from": old_role, "to": role_obj.name, "is_active": payload.is_active},
    )
    db.commit()
    return {"id": target.id, "role": target.role, "is_active": target.is_active}


@router.get("/admin/consents")
def list_consents(
    _admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.execute(
        select(Consent, Student)
        .join(Student, Consent.student_id == Student.id)
        .order_by(Consent.created_at.desc())
        .limit(100)
    ).all()
    return [
        {
            "id": c.id,
            "student_code": st.student_code,
            "student_name": st.name,
            "status": c.status,
            "care_outreach_consent": c.care_outreach_consent,
            "parent_channel_opt_in": c.parent_channel_opt_in,
            "reason": c.reason,
            "created_at": c.created_at.isoformat(),
        }
        for c, st in rows
    ]


@router.get("/audit-logs")
def get_audit_logs(
    action: str = Query("", max_length=60),
    limit: int = Query(100, ge=1, le=500),
    _admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(AuditLog).order_by(AuditLog.id.desc())
    if action:
        stmt = stmt.where(AuditLog.action == action)
    rows = db.scalars(stmt.limit(limit)).all()
    users = {u.id: u.username for u in db.scalars(select(User)).all()}
    return [
        {
            "id": a.id,
            "actor_username": users.get(a.actor_id, "system"),
            "actor_role": a.actor_role,
            "action": a.action,
            "target_type": a.target_type,
            "target_id": a.target_id,
            "purpose": a.purpose,
            "details": a.details_json,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


@router.post("/admin/reporter-identity/{concern_id}")
def admin_abuse_investigation_reporter_identity(
    concern_id: int,
    payload: ReporterIdentityAccessIn,
    admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    """Strictly audited admin-only action for abuse investigation."""
    rec = db.scalar(select(FriendReporterIdentity).where(FriendReporterIdentity.concern_id == concern_id))
    if not rec:
        raise HTTPException(status_code=404, detail="Reporter identity record not found")
    rep = db.get(Student, rec.reporter_student_id)
    write_audit(
        db,
        actor=admin,
        action="ADMIN_REPORTER_IDENTITY_ACCESS",
        target_type="friend_concern",
        target_id=concern_id,
        purpose=payload.purpose,
        details={"reporter_student_code": rep.student_code if rep else "unknown"},
    )
    db.commit()
    return {
        "concern_id": concern_id,
        "reporter_student_code": rep.student_code if rep else None,
        "reporter_name": rep.name if rep else None,
        "audited": True,
    }


@router.get("/admin/settings")
def get_admin_settings(
    _admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    ret = db.get(SystemSetting, "data_retention_months")
    ff = db.get(SystemSetting, "feature_flags")
    return {
        "data_retention_months": ret.value_json.get("months", 12) if ret else 12,
        "feature_flags": ff.value_json if ff else {},
    }


@router.put("/admin/settings")
def update_admin_settings(
    payload: SettingsUpdateIn,
    admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    ret = db.get(SystemSetting, "data_retention_months")
    if ret:
        ret.value_json = {"months": payload.data_retention_months}
    else:
        db.add(SystemSetting(key="data_retention_months", value_json={"months": payload.data_retention_months}))

    ff = db.get(SystemSetting, "feature_flags")
    if ff:
        ff.value_json = payload.feature_flags
    else:
        db.add(SystemSetting(key="feature_flags", value_json=payload.feature_flags))

    write_audit(
        db,
        actor=admin,
        action="SETTINGS_UPDATED",
        target_type="system_setting",
        target_id="global",
        details={"retention": payload.data_retention_months, "feature_flags": payload.feature_flags},
    )
    db.commit()
    return {"status": "updated"}


# --- Demo Controls (Admin Only) ---
@router.post("/demo/reset")
def demo_reset(
    admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    res = seed_database(db, reset=True)
    return {"status": "reset_complete", "details": res}


@router.post("/demo/load-live")
def demo_load_live_weeks(
    admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    settings = get_settings()
    live_path = Path(settings.SEED_DIR) / "signals_w11_w12_LIVE.csv"
    if not live_path.exists():
        raise HTTPException(status_code=404, detail="Live demo file signals_w11_w12_LIVE.csv not found")

    students_by_code = {s.student_code: s for s in db.scalars(select(Student)).all()}
    before_tiers = {s.student_code: s.current_tier for s in students_by_code.values()}
    loaded = 0

    with live_path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            st = students_by_code.get(row["student_id"].strip())
            if not st:
                continue
            stype = row["type"].strip()
            w = int(row["week_no"])
            v_raw = row["value"].strip()
            t_raw = row["text_value"].strip() or None
            rep_code = row["reporter_student_id"].strip()
            if stype == "friend":
                existing_fc = db.scalar(
                    select(FriendConcern).where(
                        FriendConcern.student_id == st.id,
                        FriendConcern.week_no == w,
                        FriendConcern.reason_chip == (t_raw or "worried_about_friend"),
                    )
                )
                if not existing_fc:
                    fc = FriendConcern(
                        student_id=st.id,
                        week_no=w,
                        reason_chip=t_raw or "worried_about_friend",
                        note="Imported from signals_w11_w12_LIVE.csv",
                        is_serious=(t_raw in ("giving_things_away", "talking_about_ending_life")),
                    )
                    db.add(fc)
                    db.flush()
                    if rep_code in students_by_code:
                        db.add(
                            FriendReporterIdentity(
                                concern_id=fc.id,
                                reporter_student_id=students_by_code[rep_code].id,
                                week_no=w,
                            )
                        )
            else:
                val = float(v_raw) if v_raw != "" else None
                sig = db.scalar(
                    select(WeeklySignal).where(
                        WeeklySignal.student_id == st.id,
                        WeeklySignal.type == stype,
                        WeeklySignal.week_no == w,
                    )
                )
                if sig:
                    sig.value = val
                    sig.text_value = t_raw
                else:
                    db.add(
                        WeeklySignal(
                            student_id=st.id,
                            type=stype,
                            week_no=w,
                            value=val,
                            text_value=t_raw,
                            source="signals_w11_w12_LIVE.csv",
                        )
                    )
            loaded += 1

    db.flush()
    run = run_detection_pipeline(db, week_no=12, trigger_source="demo_load_live", actor=admin, notify=True)
    transitions = []
    for code, st in students_by_code.items():
        if before_tiers.get(code) != st.current_tier:
            transitions.append(
                {
                    "student_code": code,
                    "name": st.name,
                    "from_tier": before_tiers.get(code),
                    "to_tier": st.current_tier,
                    "score": st.current_score,
                }
            )
    db.commit()
    return {"loaded_rows": loaded, "week_no": run.week_no, "transitions": transitions}


@router.post("/demo/shorten-timers")
def demo_shorten_timers(
    admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    """Demo helper: shift open cases' sla_due_at into the past so overdue escalation can be demonstrated."""
    open_cases = db.scalars(
        select(Case).where(
            Case.status.in_([AlertStatus.NEW.value, AlertStatus.UNDER_REVIEW.value]),
            Case.first_contact_at.is_(None),
        )
    ).all()
    now = datetime.now(UTC)
    for c in open_cases:
        c.sla_started_at = now - timedelta(hours=c.sla_hours + 2)
        c.sla_due_at = now - timedelta(hours=2)
    sla_res = check_and_escalate_slas(db, actor=admin)
    write_audit(db, actor=admin, action="DEMO_SHORTEN_TIMERS", target_type="case", target_id="open_cases", details=sla_res)
    db.commit()
    return {"shortened": len(open_cases), "sla": sla_res}


@router.post("/demo/check-sla")
def trigger_sla_check(
    admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    res = check_and_escalate_slas(db, actor=admin)
    db.commit()
    return res


# --- Notifications, SSE, Digest & Email Outbox ---
@router.get("/notifications")
def list_notifications(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    items = db.scalars(
        select(Notification).where(Notification.user_id == user.id).order_by(Notification.id.desc()).limit(40)
    ).all()
    unread = sum(1 for n in items if not n.is_read)
    return {
        "unread_count": unread,
        "items": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "link": n.link,
                "severity": n.severity,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in items
        ],
    }


@router.post("/notifications/{notif_id}/read")
def mark_notification_read(
    notif_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    n = db.get(Notification, notif_id)
    if not n or n.user_id != user.id:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()
    return {"status": "read"}


@router.post("/notifications/read-all")
def mark_all_read(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    for n in db.scalars(
        select(Notification).where(Notification.user_id == user.id, Notification.is_read.is_(False))
    ).all():
        n.is_read = True
    db.commit()
    return {"status": "ok"}


@router.get("/notifications/digest-preview")
def daily_digest_preview(
    user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    """Preview daily supportive digest listing 'who to check on today' without sensitive details."""
    open_cases = db.execute(
        select(Case, Student)
        .join(Student, Case.student_id == Student.id)
        .where(
            Case.status.notin_([AlertStatus.RESOLVED.value, AlertStatus.DISMISSED.value]),
            Case.assigned_to_id == user.id if user.role != RoleName.ADMIN.value else True,
        )
    ).all()
    emails = db.scalars(select(EmailOutbox).order_by(EmailOutbox.id.desc()).limit(15)).all()
    return {
        "recipient": user.email,
        "subject": "CareLoop Daily Digest: Who to check on today",
        "check_on_today": [
            {
                "case_id": c.id,
                "student_code": s.student_code,
                "student_name": s.name,
                "tier": c.tier,
                "message": "Suggested human check-in (open CareLoop for context).",
            }
            for c, s in open_cases[:10]
        ],
        "recent_email_outbox": [
            {
                "id": e.id,
                "recipient_email": e.recipient_email,
                "subject": e.subject,
                "category": e.category,
                "status": e.status,
                "created_at": e.created_at.isoformat(),
            }
            for e in emails
        ],
    }


@router.get("/notifications/stream")
async def stream_notifications(token: str = Query(...)):
    try:
        payload = decode_token(token)
        user_id = int(payload["sub"])
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid stream token") from None

    q = sse_bus.subscribe(user_id)

    async def event_gen():
        try:
            yield "event: connected\ndata: {}\n\n"
            while True:
                try:
                    msg = await asyncio.wait_for(q.get(), timeout=20.0)
                    yield msg
                except TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            sse_bus.unsubscribe(user_id, q)

    return StreamingResponse(event_gen(), media_type="text/event-stream")
