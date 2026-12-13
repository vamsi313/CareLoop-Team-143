from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.db.session import get_db
from app.models.care import Case
from app.models.detection import Flag
from app.models.enums import AlertStatus, RoleName
from app.models.signal import Checkin, FriendConcern, FriendReporterIdentity, WeeklySignal
from app.models.student import Consent, Student, TrustedContact
from app.models.system import SystemSetting
from app.models.user import Department, User
from app.scoring.text_safety import detect_crisis_keywords, score_text_sentiment
from app.scoring.types import SERIOUS_FRIEND_CHIPS
from app.services.audit import write_audit
from app.services.care_service import notify_user
from app.services.detection_service import (
    get_crisis_keywords,
    get_latest_week,
    run_detection_pipeline,
)
from app.services.email_service import queue_and_send_email

router = APIRouter(prefix="/student", tags=["student_portal"])


class ConsentIn(BaseModel):
    care_outreach_consent: bool
    parent_channel_opt_in: bool = False
    reason: str = "Onboarding choice"


class TrustedContactIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    relationship_label: str = Field(..., min_length=2, max_length=40)
    contact_hint: str = Field(..., min_length=4, max_length=160)


class CheckinIn(BaseModel):
    mood: float = Field(..., ge=1, le=5)
    chips: list[str] = Field(default_factory=list, max_length=7)
    text: str | None = Field(None, max_length=1500)


class FriendConcernIn(BaseModel):
    target_student_id: int
    reason_chip: str = Field(..., min_length=2, max_length=80)
    note: str | None = Field(None, max_length=1000)


def _get_student_for_user(db: Session, user: User) -> Student:
    st = db.scalar(select(Student).where(Student.user_id == user.id))
    if not st:
        raise HTTPException(status_code=404, detail="Student profile not linked to this account")
    return st


@router.get("/me")
def get_student_portal_home(
    user: User = Depends(require_roles(RoleName.STUDENT)),
    db: Session = Depends(get_db),
) -> dict:
    st = _get_student_for_user(db, user)
    dept = db.get(Department, st.department_id)
    retention_row = db.get(SystemSetting, "data_retention_months")
    retention_months = int(retention_row.value_json.get("months", 12)) if retention_row else 12

    checkins = db.scalars(
        select(Checkin).where(Checkin.student_id == st.id).order_by(Checkin.created_at.desc()).limit(20)
    ).all()
    contacts = db.scalars(
        select(TrustedContact).where(TrustedContact.student_id == st.id, TrustedContact.is_active.is_(True))
    ).all()
    consents = db.scalars(
        select(Consent).where(Consent.student_id == st.id).order_by(Consent.created_at.desc()).limit(10)
    ).all()

    # IMPORTANT: Students NEVER see risk scores or tiers
    return {
        "profile": {
            "id": st.id,
            "student_code": st.student_code,
            "name": st.name,
            "department": dept.code if dept else "",
            "year": st.year,
            "hostel": st.hostel,
            "consent_active": st.consent_active,
            "onboarding_completed": st.onboarding_completed,
        },
        "privacy": {
            "retention_months": retention_months,
            "signals_collected": [
                "Portal login count",
                "Assignment on-time %",
                "Class attendance %",
                "Fee status",
                "Voluntary mood check-ins",
            ],
            "never_collected": [
                "No camera, face, or voice monitoring",
                "No keystroke logging or screen capture",
                "No social-media scraping or GPS location",
            ],
        },
        "trusted_contacts": [
            {"id": c.id, "name": c.name, "relationship": c.relationship_label, "contact_hint": c.contact_hint}
            for c in contacts
        ],
        "consent_history": [
            {
                "id": c.id,
                "status": c.status,
                "care_outreach_consent": c.care_outreach_consent,
                "parent_channel_opt_in": c.parent_channel_opt_in,
                "reason": c.reason,
                "created_at": c.created_at.isoformat(),
            }
            for c in consents
        ],
        "checkins": [
            {
                "id": ci.id,
                "week_no": ci.week_no,
                "mood": ci.mood,
                "chips": ci.chips,
                "text": ci.text,
                "created_at": ci.created_at.isoformat(),
            }
            for ci in checkins
        ],
        "resources": [
            {"name": "Tele-MANAS (24x7 National Helpline)", "contact": "14416", "type": "24x7 Free & Confidential"},
            {"name": "KIRAN Mental Health Helpline", "contact": "1800-599-0019", "type": "Toll-free"},
            {"name": "Campus Counselling Centre", "contact": "counselling@careloop.edu.example", "type": "Walk-in / Appointment"},
            {"name": "Student Financial Aid Desk", "contact": "finaid@careloop.edu.example", "type": "Emergency Grants & Fee Plans"},
        ],
    }


@router.post("/consent")
def update_consent(
    payload: ConsentIn,
    user: User = Depends(require_roles(RoleName.STUDENT)),
    db: Session = Depends(get_db),
) -> dict:
    st = _get_student_for_user(db, user)
    st.consent_active = payload.care_outreach_consent
    st.onboarding_completed = True
    db.add(
        Consent(
            student_id=st.id,
            care_outreach_consent=payload.care_outreach_consent,
            parent_channel_opt_in=payload.parent_channel_opt_in,
            status="granted" if payload.care_outreach_consent else "withdrawn",
            reason=payload.reason,
        )
    )
    write_audit(
        db,
        actor=user,
        action="CONSENT_UPDATED",
        target_type="student",
        target_id=st.id,
        details={"care_outreach_consent": payload.care_outreach_consent, "parent_opt_in": payload.parent_channel_opt_in},
    )
    db.commit()
    return {"consent_active": st.consent_active, "onboarding_completed": st.onboarding_completed}


@router.post("/consent/withdraw")
def withdraw_consent(
    user: User = Depends(require_roles(RoleName.STUDENT)),
    db: Session = Depends(get_db),
) -> dict:
    st = _get_student_for_user(db, user)
    st.consent_active = False
    st.current_tier = "green"
    st.current_score = 0.0
    db.add(
        Consent(
            student_id=st.id,
            care_outreach_consent=False,
            parent_channel_opt_in=False,
            status="withdrawn",
            reason="Student withdrew care-outreach consent",
        )
    )
    # Pause open flags
    for fl in db.scalars(select(Flag).where(Flag.student_id == st.id, Flag.is_active.is_(True))).all():
        fl.is_active = False
        fl.status = AlertStatus.RESOLVED.value
        fl.why_not_flagged = "Care-outreach consent withdrawn by student."
        case = db.scalar(select(Case).where(Case.flag_id == fl.id))
        if case:
            case.status = AlertStatus.RESOLVED.value
    write_audit(db, actor=user, action="CONSENT_WITHDRAWN", target_type="student", target_id=st.id)
    db.commit()
    return {"consent_active": False}


@router.post("/trusted-contacts")
def add_trusted_contact(
    payload: TrustedContactIn,
    user: User = Depends(require_roles(RoleName.STUDENT)),
    db: Session = Depends(get_db),
) -> dict:
    st = _get_student_for_user(db, user)
    existing = db.scalars(
        select(TrustedContact).where(TrustedContact.student_id == st.id, TrustedContact.is_active.is_(True))
    ).all()
    if len(existing) >= 2:
        raise HTTPException(status_code=400, detail="You can nominate at most 2 trusted contacts")

    tc = TrustedContact(
        student_id=st.id,
        name=payload.name,
        relationship_label=payload.relationship_label,
        contact_hint=payload.contact_hint,
    )
    db.add(tc)
    write_audit(db, actor=user, action="TRUSTED_CONTACT_ADDED", target_type="student", target_id=st.id)
    db.commit()
    return {"id": tc.id, "name": tc.name, "relationship": tc.relationship_label, "contact_hint": tc.contact_hint}


@router.delete("/trusted-contacts/{contact_id}")
def remove_trusted_contact(
    contact_id: int,
    user: User = Depends(require_roles(RoleName.STUDENT)),
    db: Session = Depends(get_db),
) -> dict:
    st = _get_student_for_user(db, user)
    tc = db.get(TrustedContact, contact_id)
    if not tc or tc.student_id != st.id:
        raise HTTPException(status_code=404, detail="Trusted contact not found")
    tc.is_active = False
    write_audit(db, actor=user, action="TRUSTED_CONTACT_REMOVED", target_type="trusted_contact", target_id=tc.id)
    db.commit()
    return {"status": "removed"}


@router.post("/checkin")
def submit_checkin(
    payload: CheckinIn,
    user: User = Depends(require_roles(RoleName.STUDENT)),
    db: Session = Depends(get_db),
) -> dict:
    st = _get_student_for_user(db, user)
    week_no = get_latest_week(db)
    kw = get_crisis_keywords(db)
    matches = detect_crisis_keywords(payload.text, kw)
    sentiment = score_text_sentiment(payload.text)

    ci = Checkin(
        student_id=st.id,
        week_no=week_no,
        mood=payload.mood,
        chips=payload.chips,
        text=payload.text,
        sentiment_score=sentiment,
        crisis_flag=bool(matches),
    )
    db.add(ci)

    # Sync latest mood to weekly_signals for baseline calculations
    sig = db.scalar(
        select(WeeklySignal).where(
            WeeklySignal.student_id == st.id, WeeklySignal.type == "mood", WeeklySignal.week_no == week_no
        )
    )
    if sig:
        sig.value = payload.mood
    else:
        db.add(WeeklySignal(student_id=st.id, type="mood", week_no=week_no, value=payload.mood, source="checkin"))

    db.flush()

    if st.consent_active:
        run_detection_pipeline(db, week_no=week_no, trigger_source="signal", actor=user, notify=True, student_ids=[st.id])

    crisis_support = None
    if matches:
        # Generic non-sensitive alert to on-duty counsellor (no sensitive text in notifications/emails)
        lead = db.scalar(select(User).where(User.role == RoleName.COUNSELLOR, User.is_counsellor_lead.is_(True)))
        if lead:
            notify_user(
                db,
                user_id=lead.id,
                title="Prompt review needed",
                message="A student needs prompt outreach. Open the case in CareLoop.",
                link="/app/alerts",
                severity="urgent",
            )
            queue_and_send_email(
                db,
                recipient_email=lead.email,
                subject="CareLoop: A student needs prompt outreach",
                body="A student needs prompt outreach. Please open CareLoop to review the case.",
                category="alert",
            )
        crisis_support = {
            "show_helplines": True,
            "message": "Thank you for sharing honestly. Someone from the care team will reach out today.",
            "helplines": [
                {"name": "Tele-MANAS (24x7)", "number": "14416"},
                {"name": "KIRAN Helpline", "number": "1800-599-0019"},
            ],
        }

    db.commit()
    return {
        "checkin_id": ci.id,
        "week_no": week_no,
        "crisis_support": crisis_support,
        "message": "Check-in saved. Thank you for taking a moment to check in.",
    }


@router.get("/peers")
def list_peers(
    user: User = Depends(require_roles(RoleName.STUDENT)),
    db: Session = Depends(get_db),
) -> list[dict]:
    me = _get_student_for_user(db, user)
    rows = db.execute(
        select(Student, Department)
        .join(Department, Student.department_id == Department.id)
        .where(Student.id != me.id)
        .order_by(Student.name)
    ).all()
    return [
        {"id": st.id, "student_code": st.student_code, "name": st.name, "department": d.code}
        for st, d in rows
    ]


@router.post("/friend-concern")
def submit_friend_concern(
    payload: FriendConcernIn,
    user: User = Depends(require_roles(RoleName.STUDENT)),
    db: Session = Depends(get_db),
) -> dict:
    reporter = _get_student_for_user(db, user)
    target = db.get(Student, payload.target_student_id)
    if not target:
        raise HTTPException(status_code=404, detail="Selected student not found")
    if target.id == reporter.id:
        raise HTTPException(status_code=400, detail="Use the personal check-in form for yourself")

    week_no = get_latest_week(db)

    # Rate limit: max 3 reports per reporter per week
    weekly_count = db.scalar(
        select(func.count(FriendReporterIdentity.id)).where(
            FriendReporterIdentity.reporter_student_id == reporter.id,
            FriendReporterIdentity.week_no == week_no,
        )
    )
    if (weekly_count or 0) >= 3:
        raise HTTPException(status_code=429, detail="Weekly limit of 3 peer-concern submissions reached")

    # Duplicate guard: 1 per friend per week
    dup = db.scalar(
        select(FriendReporterIdentity)
        .join(FriendConcern, FriendReporterIdentity.concern_id == FriendConcern.id)
        .where(
            FriendReporterIdentity.reporter_student_id == reporter.id,
            FriendReporterIdentity.week_no == week_no,
            FriendConcern.student_id == target.id,
        )
    )
    if dup:
        raise HTTPException(status_code=409, detail="You have already shared a concern about this friend this week")

    kw = get_crisis_keywords(db)
    matches = detect_crisis_keywords(payload.note, kw)

    concern = FriendConcern(
        student_id=target.id,
        week_no=week_no,
        reason_chip=payload.reason_chip,
        note=payload.note,
        is_serious=(payload.reason_chip in SERIOUS_FRIEND_CHIPS),
        crisis_flag=bool(matches),
    )
    db.add(concern)
    db.flush()

    # Reporter identity stored strictly in separate restricted table
    db.add(
        FriendReporterIdentity(
            concern_id=concern.id,
            reporter_student_id=reporter.id,
            week_no=week_no,
        )
    )

    if target.consent_active:
        run_detection_pipeline(db, week_no=week_no, trigger_source="signal", actor=user, notify=True, student_ids=[target.id])

    db.commit()
    return {
        "concern_id": concern.id,
        "message": "Thank you for caring. Your name is never shown to them.",
    }
