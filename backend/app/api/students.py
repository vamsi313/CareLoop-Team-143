import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import STAFF_ROLES, get_current_user, require_roles
from app.db.session import get_db
from app.models.care import Case, Intervention
from app.models.detection import Flag
from app.models.enums import RoleName
from app.models.signal import (
    Checkin,
    FriendConcern,
    ParentConcern,
    ParentInvite,
    StaffNote,
)
from app.models.student import Student, TrustedContact
from app.models.user import Department, User
from app.scoring.engine import compute_lead_time_counterfactual, evaluate_student_week
from app.services.audit import write_audit
from app.services.detection_service import (
    build_student_history,
    get_active_rule_config,
    get_crisis_keywords,
    get_feature_flags,
    get_latest_week,
    run_detection_pipeline,
)

router = APIRouter(prefix="/students", tags=["students"])


class StaffNoteIn(BaseModel):
    category: str = Field(..., min_length=2, max_length=60)
    note: str = Field(..., min_length=3, max_length=2000)
    is_counselling_restricted: bool = False


class ParentInviteIn(BaseModel):
    trusted_contact_id: int


def _accessible_student_ids(db: Session, user: User) -> set[int] | None:
    """Return None for full directory visibility, or scoped set of student IDs per role."""
    if user.role in (RoleName.ADMIN.value, RoleName.COUNSELLOR.value):
        return None
    if user.role == RoleName.MENTOR.value:
        mentee_ids = set(db.scalars(select(Student.id).where(Student.mentor_id == user.id)).all())
        case_ids = set(db.scalars(select(Case.student_id).where(Case.assigned_to_id == user.id)).all())
        return mentee_ids | case_ids
    if user.role == RoleName.FINANCIAL_AID.value:
        return set(
            db.scalars(
                select(Case.student_id).where(
                    or_(
                        Case.routed_role == RoleName.FINANCIAL_AID.value,
                        Case.secondary_role == RoleName.FINANCIAL_AID.value,
                    )
                )
            ).all()
        )
    if user.role == RoleName.HOSTEL_WARDEN.value:
        hostel_ids = set()
        if user.hostel_scope:
            hostel_ids = set(db.scalars(select(Student.id).where(Student.hostel == user.hostel_scope)).all())
        routed_ids = set(
            db.scalars(
                select(Case.student_id).where(
                    or_(
                        Case.routed_role == RoleName.HOSTEL_WARDEN.value,
                        Case.secondary_role == RoleName.HOSTEL_WARDEN.value,
                    )
                )
            ).all()
        )
        return hostel_ids | routed_ids
    return set()


@router.get("")
def list_students(
    q: str = Query("", max_length=80),
    department: str = Query("", max_length=20),
    year: int | None = Query(None),
    tier: str = Query("", max_length=20),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    scoped_ids = _accessible_student_ids(db, user)
    stmt = select(Student, Department).join(Department, Student.department_id == Department.id)
    if scoped_ids is not None:
        if not scoped_ids:
            return {"items": [], "total": 0, "page": page, "page_size": page_size}
        stmt = stmt.where(Student.id.in_(scoped_ids))

    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Student.name.ilike(like), Student.student_code.ilike(like)))
    if department:
        stmt = stmt.where(Department.code == department.upper())
    if year:
        stmt = stmt.where(Student.year == year)
    if tier:
        stmt = stmt.where(Student.current_tier == tier.lower())

    rows = db.execute(stmt.order_by(Student.student_code)).all()
    total = len(rows)
    start = (page - 1) * page_size
    sliced = rows[start : start + page_size]

    mentors = {u.id: u.full_name for u in db.scalars(select(User)).all()}
    items = [
        {
            "id": st.id,
            "student_code": st.student_code,
            "name": st.name,
            "department": dept.code,
            "department_name": dept.name,
            "year": st.year,
            "hostel": st.hostel,
            "mentor_name": mentors.get(st.mentor_id, "Unassigned"),
            "consent_active": st.consent_active,
            "current_tier": st.current_tier,
            "current_score": st.current_score,
        }
        for st, dept in sliced
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/{student_id}/360")
def get_student_360(
    student_id: int,
    purpose: str = Query("Care review", max_length=160),
    user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    scoped_ids = _accessible_student_ids(db, user)
    if scoped_ids is not None and student.id not in scoped_ids:
        raise HTTPException(status_code=403, detail="Access restricted for this student")

    # Audit every staff view of Student 360
    write_audit(
        db,
        actor=user,
        action="VIEW_STUDENT_360",
        target_type="student",
        target_id=student.id,
        purpose=purpose,
        details={"student_code": student.student_code},
    )

    dept = db.get(Department, student.department_id)
    mentor = db.get(User, student.mentor_id) if student.mentor_id else None

    latest_w = get_latest_week(db)
    hist = build_student_history(db, student)
    cfg = get_active_rule_config(db)
    ff = get_feature_flags(db)
    kw = get_crisis_keywords(db)
    scoring = evaluate_student_week(hist, latest_w, cfg=cfg, flags=ff, crisis_keywords=kw)
    counterfactual = compute_lead_time_counterfactual(hist, latest_w, cfg=cfg, flags=ff)

    sparklines = []
    for w in range(1, max(12, latest_w) + 1):
        sparklines.append(
            {
                "week_no": w,
                "logins": hist.logins.get(w),
                "assignments": hist.assignments.get(w),
                "attendance": hist.attendance.get(w),
                "mood": hist.mood.get(w),
                "fee": hist.fee.get(w),
                "leave": w in hist.approved_leave_weeks,
            }
        )

    active_flag = db.scalar(
        select(Flag).where(Flag.student_id == student.id, Flag.is_active.is_(True)).order_by(Flag.id.desc())
    )
    latest_flag = active_flag or db.scalar(
        select(Flag).where(Flag.student_id == student.id).order_by(Flag.id.desc())
    )

    # Role-filtered notes: counselling_restricted notes ONLY visible to counsellor; admin cannot read crisis text
    notes_rows = db.scalars(
        select(StaffNote).where(StaffNote.student_id == student.id).order_by(StaffNote.created_at.desc())
    ).all()
    authors = {u.id: u.full_name for u in db.scalars(select(User)).all()}
    visible_notes = []
    for n in notes_rows:
        if n.is_counselling_restricted and user.role != RoleName.COUNSELLOR.value:
            continue
        if n.crisis_flag and user.role == RoleName.ADMIN.value:
            continue
        visible_notes.append(
            {
                "id": n.id,
                "category": n.category,
                "note": n.note,
                "author_name": authors.get(n.author_id, "Staff"),
                "is_counselling_restricted": n.is_counselling_restricted,
                "week_no": n.week_no,
                "created_at": n.created_at.isoformat(),
            }
        )

    # Friend concerns: NEVER return reporter identity!
    fc_rows = db.scalars(
        select(FriendConcern).where(FriendConcern.student_id == student.id).order_by(FriendConcern.week_no.desc())
    ).all()
    peer_events = [
        {
            "id": f.id,
            "week_no": f.week_no,
            "source": "A peer",
            "reason_chip": f.reason_chip,
            "note": None if (f.crisis_flag and user.role == RoleName.ADMIN.value) else f.note,
            "is_serious": f.is_serious,
            "created_at": f.created_at.isoformat(),
        }
        for f in fc_rows
    ]

    # Parent invites & concerns (no response is never treated as evidence)
    invites = db.scalars(
        select(ParentInvite).where(ParentInvite.student_id == student.id).order_by(ParentInvite.created_at.desc())
    ).all()
    trusted = db.scalars(
        select(TrustedContact).where(TrustedContact.student_id == student.id, TrustedContact.is_active.is_(True))
    ).all()
    parent_concerns = db.scalars(
        select(ParentConcern).where(ParentConcern.student_id == student.id).order_by(ParentConcern.created_at.desc())
    ).all()

    cases = db.scalars(
        select(Case).where(Case.student_id == student.id).order_by(Case.created_at.desc())
    ).all()
    interventions = db.scalars(
        select(Intervention).where(Intervention.student_id == student.id).order_by(Intervention.created_at.desc())
    ).all()

    # Check-ins (hide crisis text from admin)
    checkins = db.scalars(
        select(Checkin).where(Checkin.student_id == student.id).order_by(Checkin.week_no.desc())
    ).all()

    db.commit()
    return {
        "student": {
            "id": student.id,
            "student_code": student.student_code,
            "name": student.name,
            "department": dept.code if dept else "",
            "department_name": dept.name if dept else "",
            "year": student.year,
            "hostel": student.hostel,
            "mentor_name": mentor.full_name if mentor else "Unassigned",
            "consent_active": student.consent_active,
            "current_tier": student.current_tier,
            "current_score": student.current_score,
        },
        "current_evaluation": {
            "week_no": latest_w,
            "score": scoring.score,
            "tier": scoring.tier,
            "ruleset_version": scoring.ruleset_version,
            "active_groups": scoring.active_groups,
            "data_considered": scoring.data_considered,
            "data_unavailable": scoring.data_unavailable,
            "why_not_flagged": (latest_flag.why_not_flagged if latest_flag and latest_flag.why_not_flagged else scoring.why_not_flagged),
            "evidence": [
                {
                    "rule_code": e.rule_code,
                    "rule_group": e.rule_group,
                    "rule_name": e.rule_name,
                    "points": e.points,
                    "evidence_text": e.evidence_text,
                    "is_soft": e.is_soft,
                }
                for e in scoring.evidence
            ],
        },
        "baselines": {
            k: {
                "current": b.current,
                "baseline_mean": b.baseline_mean,
                "ewma": b.ewma,
                "z_score": b.z_score,
                "cusum_neg": b.cusum_neg,
                "consecutive_below": b.consecutive_below,
            }
            for k, b in scoring.baselines.items()
        },
        "counterfactual": counterfactual,
        "sparklines": sparklines,
        "peer_concerns": peer_events,
        "trusted_contacts": [
            {"id": t.id, "name": t.name, "relationship": t.relationship_label, "contact_hint": t.contact_hint}
            for t in trusted
        ],
        "parent_invites": [
            {
                "id": inv.id,
                "status": inv.status,
                "token_preview": inv.token_preview,
                "expires_at": inv.expires_at.isoformat(),
                "used_at": inv.used_at.isoformat() if inv.used_at else None,
            }
            for inv in invites
        ],
        "parent_concerns": [
            {
                "id": pc.id,
                "week_no": pc.week_no,
                "chips": pc.chips,
                "frequency": pc.frequency,
                "since_when": pc.since_when,
                "note": None if (pc.crisis_flag and user.role == RoleName.ADMIN.value) else pc.note,
                "staff_verified": pc.staff_verified,
                "created_at": pc.created_at.isoformat(),
            }
            for pc in parent_concerns
        ],
        "staff_notes": visible_notes,
        "checkins": [
            {
                "id": c.id,
                "week_no": c.week_no,
                "mood": c.mood,
                "chips": c.chips,
                "text": None if (c.crisis_flag and user.role == RoleName.ADMIN.value) else c.text,
                "created_at": c.created_at.isoformat(),
            }
            for c in checkins
        ],
        "cases": [
            {
                "id": c.id,
                "status": c.status,
                "tier": c.tier,
                "routed_role": c.routed_role,
                "sla_hours": c.sla_hours,
                "first_contact_hours": c.first_contact_hours,
                "created_at": c.created_at.isoformat(),
            }
            for c in cases
        ],
        "interventions": [
            {
                "id": i.id,
                "case_id": i.case_id,
                "category": i.category,
                "action_plan": i.action_plan,
                "status": i.status,
                "outcome_notes": i.outcome_notes,
                "created_at": i.created_at.isoformat(),
            }
            for i in interventions
        ],
    }


@router.post("/{student_id}/notes")
def add_staff_note(
    student_id: int,
    payload: StaffNoteIn,
    user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    if payload.is_counselling_restricted and user.role != RoleName.COUNSELLOR.value:
        raise HTTPException(status_code=403, detail="Only counsellors can create counselling-restricted notes")

    from app.scoring.text_safety import detect_crisis_keywords

    kw = get_crisis_keywords(db)
    matches = detect_crisis_keywords(payload.note, kw)
    w = get_latest_week(db)
    note = StaffNote(
        student_id=student.id,
        author_id=user.id,
        category=payload.category,
        note=payload.note,
        is_counselling_restricted=payload.is_counselling_restricted,
        crisis_flag=bool(matches),
        week_no=w,
    )
    db.add(note)
    write_audit(
        db,
        actor=user,
        action="STAFF_NOTE_ADDED",
        target_type="student",
        target_id=student.id,
        details={"category": payload.category, "restricted": payload.is_counselling_restricted},
    )
    if matches:
        run_detection_pipeline(db, week_no=w, trigger_source="signal", actor=user, notify=True, student_ids=[student.id])
    db.commit()
    return {"id": note.id, "crisis_triggered": bool(matches)}


@router.post("/{student_id}/parent-invite")
def create_parent_invite(
    student_id: int,
    payload: ParentInviteIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    if user.role == RoleName.STUDENT.value and student.user_id != user.id:
        raise HTTPException(status_code=403, detail="Students can only invite their own trusted contacts")
    elif user.role not in (*[r.value for r in STAFF_ROLES], RoleName.STUDENT.value):
        raise HTTPException(status_code=403, detail="Not authorized")

    tc = db.get(TrustedContact, payload.trusted_contact_id)
    if not tc or tc.student_id != student.id or not tc.is_active:
        raise HTTPException(status_code=400, detail="Trusted contact not active or not opted in")

    raw_token = secrets.token_urlsafe(24)
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    settings = get_settings()
    invite = ParentInvite(
        student_id=student.id,
        trusted_contact_id=tc.id,
        token_hash=token_hash,
        token_preview=raw_token[:8] + "...",
        status="pending",
        expires_at=datetime.now(UTC) + timedelta(days=settings.PARENT_INVITE_EXPIRY_DAYS),
        created_by_id=user.id,
    )
    db.add(invite)
    write_audit(db, actor=user, action="PARENT_INVITE_CREATED", target_type="student", target_id=student.id)
    db.commit()
    return {
        "invite_id": invite.id,
        "token": raw_token,
        "link_path": f"/parent-concern/{raw_token}",
        "expires_at": invite.expires_at.isoformat(),
    }


@router.post("/{student_id}/parent-invite/{invite_id}/revoke")
def revoke_parent_invite(
    student_id: int,
    invite_id: int,
    user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    inv = db.get(ParentInvite, invite_id)
    if not inv or inv.student_id != student_id:
        raise HTTPException(status_code=404, detail="Invite not found")
    inv.status = "revoked"
    write_audit(db, actor=user, action="PARENT_INVITE_REVOKED", target_type="parent_invite", target_id=inv.id)
    db.commit()
    return {"status": "revoked"}


@router.post("/{student_id}/parent-concerns/{concern_id}/verify")
def verify_parent_concern(
    student_id: int,
    concern_id: int,
    user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    pc = db.get(ParentConcern, concern_id)
    if not pc or pc.student_id != student_id:
        raise HTTPException(status_code=404, detail="Parent concern not found")
    pc.staff_verified = True
    pc.verified_by_id = user.id
    write_audit(db, actor=user, action="PARENT_CONCERN_VERIFIED", target_type="parent_concern", target_id=pc.id)
    run_detection_pipeline(
        db, week_no=get_latest_week(db), trigger_source="signal", actor=user, notify=True, student_ids=[student_id]
    )
    db.commit()
    return {"status": "verified"}
