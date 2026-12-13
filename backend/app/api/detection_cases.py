from collections import Counter
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.deps import CARE_ROLES, STAFF_ROLES, require_roles
from app.db.session import get_db
from app.models.care import Case, Followup, Intervention, InterventionNote
from app.models.detection import DetectionRun, Flag
from app.models.enums import AlertStatus, FollowupOutcome, InterventionStatus, RoleName
from app.models.student import Student
from app.models.user import Department, User
from app.scoring.engine import compute_lead_time_counterfactual, evaluate_student_week
from app.services.audit import write_audit
from app.services.care_service import TIER_RANK, check_and_escalate_slas, notify_user
from app.services.detection_service import (
    build_student_history,
    get_active_rule_config,
    get_crisis_keywords,
    get_feature_flags,
    get_latest_week,
    run_detection_pipeline,
)

router = APIRouter(tags=["detection_and_cases"])


class RunDetectionIn(BaseModel):
    week_no: int | None = None


class ReassignIn(BaseModel):
    assigned_to_id: int
    routed_role: str | None = None


class DismissIn(BaseModel):
    reason: str = Field(..., min_length=5, max_length=500)


class OverrideTierIn(BaseModel):
    tier: str = Field(..., pattern="^(green|watch|priority|urgent)$")
    reason: str = Field(..., min_length=5, max_length=500)


class InterventionCreateIn(BaseModel):
    category: str = Field(..., min_length=3, max_length=60)
    action_plan: str = Field(..., min_length=5, max_length=2000)
    next_followup_days: int = Field(7, ge=1, le=30)


class InterventionPatchIn(BaseModel):
    status: str | None = None
    action_plan: str | None = None
    outcome_notes: str | None = None


class InterventionNoteIn(BaseModel):
    note: str = Field(..., min_length=3, max_length=2000)
    is_counselling_restricted: bool = False


class FollowupCompleteIn(BaseModel):
    outcome: str
    notes: str | None = Field(None, max_length=1200)
    schedule_next_days: int | None = Field(7, ge=1, le=30)


def _filter_cases_for_user(db: Session, user: User, stmt):
    if user.role in (RoleName.COUNSELLOR.value, RoleName.ADMIN.value):
        return stmt
    if user.role == RoleName.MENTOR.value:
        mentee_ids = select(Student.id).where(Student.mentor_id == user.id)
        return stmt.where(or_(Case.assigned_to_id == user.id, Case.student_id.in_(mentee_ids)))
    if user.role == RoleName.FINANCIAL_AID.value:
        return stmt.where(
            or_(
                Case.routed_role == RoleName.FINANCIAL_AID.value,
                Case.secondary_role == RoleName.FINANCIAL_AID.value,
            )
        )
    if user.role == RoleName.HOSTEL_WARDEN.value:
        cond = or_(
            Case.routed_role == RoleName.HOSTEL_WARDEN.value,
            Case.secondary_role == RoleName.HOSTEL_WARDEN.value,
        )
        if user.hostel_scope:
            hostel_ids = select(Student.id).where(Student.hostel == user.hostel_scope)
            return stmt.where(or_(cond, Case.student_id.in_(hostel_ids)))
        return stmt.where(cond)
    return stmt.where(Case.id == -1)


def _ensure_case_access(db: Session, user: User, case: Case, student: Student) -> None:
    if user.role in (RoleName.COUNSELLOR.value, RoleName.ADMIN.value):
        return
    if user.role == RoleName.MENTOR.value:
        if case.assigned_to_id == user.id or student.mentor_id == user.id:
            return
    elif user.role == RoleName.FINANCIAL_AID.value:
        if RoleName.FINANCIAL_AID.value in (case.routed_role, case.secondary_role):
            return
    elif user.role == RoleName.HOSTEL_WARDEN.value:
        if RoleName.HOSTEL_WARDEN.value in (case.routed_role, case.secondary_role) or (
            user.hostel_scope and student.hostel == user.hostel_scope
        ):
            return
    raise HTTPException(status_code=403, detail="You do not have access to this case")


def _sla_remaining_info(case: Case) -> dict:
    now = datetime.now(UTC)
    started = case.sla_started_at if case.sla_started_at.tzinfo else case.sla_started_at.replace(tzinfo=UTC)
    due = case.sla_due_at if case.sla_due_at.tzinfo else case.sla_due_at.replace(tzinfo=UTC)
    total_sec = max((due - started).total_seconds(), 1.0)
    elapsed_sec = max(0.0, (now - started).total_seconds())
    remaining_sec = (due - now).total_seconds()
    pct = round(min(100.0, (elapsed_sec / total_sec) * 100.0), 1)
    return {
        "sla_hours": case.sla_hours,
        "sla_due_at": due.isoformat(),
        "remaining_hours": round(remaining_sec / 3600.0, 1),
        "elapsed_pct": pct,
        "warning": pct >= 50.0 and case.first_contact_at is None,
        "overdue": remaining_sec <= 0 and case.first_contact_at is None,
        "escalated": case.sla_escalated,
        "stopped": case.first_contact_at is not None,
    }


@router.post("/detection/run")
def trigger_detection(
    payload: RunDetectionIn,
    admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    run = run_detection_pipeline(db, week_no=payload.week_no, trigger_source="manual", actor=admin, notify=True)
    sla_res = check_and_escalate_slas(db, actor=admin)
    db.commit()
    return {
        "run_id": run.id,
        "week_no": run.week_no,
        "ruleset_version": run.ruleset_version,
        "students_evaluated": run.students_evaluated,
        "flags_created": run.flags_created,
        "summary": run.summary_json,
        "sla": sla_res,
    }


@router.get("/detection/runs")
def list_detection_runs(
    _user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
) -> list[dict]:
    runs = db.scalars(select(DetectionRun).order_by(DetectionRun.id.desc()).limit(25)).all()
    return [
        {
            "id": r.id,
            "week_no": r.week_no,
            "ruleset_version": r.ruleset_version,
            "trigger_source": r.trigger_source,
            "students_evaluated": r.students_evaluated,
            "flags_created": r.flags_created,
            "summary": r.summary_json,
            "created_at": r.created_at.isoformat(),
        }
        for r in runs
    ]


@router.get("/cases")
def list_cases(
    tier: str = Query("", max_length=20),
    status: str = Query("", max_length=30),
    department: str = Query("", max_length=20),
    reason: str = Query("", max_length=40),
    q: str = Query("", max_length=80),
    user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = (
        select(Case, Flag, Student, Department)
        .join(Flag, Case.flag_id == Flag.id)
        .join(Student, Case.student_id == Student.id)
        .join(Department, Student.department_id == Department.id)
    )
    stmt = _filter_cases_for_user(db, user, stmt)

    if tier:
        stmt = stmt.where(Case.tier == tier.lower())
    if status:
        stmt = stmt.where(Case.status == status.upper())
    if department:
        stmt = stmt.where(Department.code == department.upper())
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Student.name.ilike(like), Student.student_code.ilike(like)))

    rows = db.execute(stmt.order_by(Case.created_at.desc())).all()
    users = {u.id: u.full_name for u in db.scalars(select(User)).all()}

    results = []
    for case, flag, student, dept in rows:
        if reason and reason.lower() not in [g.lower() for g in (flag.active_groups or [])]:
            continue
        results.append(
            {
                "id": case.id,
                "flag_id": flag.id,
                "student_id": student.id,
                "student_code": student.student_code,
                "student_name": student.name,
                "department": dept.code,
                "hostel": student.hostel,
                "tier": case.tier,
                "score": flag.score,
                "status": case.status,
                "routed_role": case.routed_role,
                "assigned_to_id": case.assigned_to_id,
                "assigned_to_name": users.get(case.assigned_to_id, "Unassigned"),
                "active_groups": flag.active_groups,
                "top_reasons": [e.rule_name for e in flag.evidence[:2]],
                "lead_time_weeks": flag.lead_time_weeks,
                "is_crisis": flag.is_crisis,
                "first_contact_hours": case.first_contact_hours,
                "sla": _sla_remaining_info(case),
                "created_at": case.created_at.isoformat(),
            }
        )
    # Sort urgent first, then priority, then watch
    results.sort(key=lambda r: (-TIER_RANK.get(r["tier"], 0), r["status"] == "RESOLVED"))
    return results


@router.get("/cases/{case_id}")
def get_case_detail(
    case_id: int,
    user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    flag = db.get(Flag, case.flag_id)
    student = db.get(Student, case.student_id)
    if not flag or not student:
        raise HTTPException(status_code=404, detail="Related flag or student not found")
    _ensure_case_access(db, user, case, student)

    dept = db.get(Department, student.department_id)
    users = {u.id: u.full_name for u in db.scalars(select(User)).all()}

    # Counterfactual replay
    hist = build_student_history(db, student)
    cfg = get_active_rule_config(db)
    ff = get_feature_flags(db)
    cf = compute_lead_time_counterfactual(hist, get_latest_week(db), cfg=cfg, flags=ff)

    # Next-best-support suggestion from historical closed/completed interventions in dataset
    past_completed = db.scalars(
        select(Intervention).where(Intervention.status == InterventionStatus.COMPLETED.value)
    ).all()
    cat_counts = Counter(i.category for i in past_completed)
    total_past = len(past_completed)
    suggestions = [
        {
            "category": cat,
            "recovery_count": cnt,
            "label": f"Based on {total_past} past completed cases in this dataset (synthetic in demo)",
        }
        for cat, cnt in cat_counts.most_common(3)
    ]

    interventions_out = []
    for iv in db.scalars(
        select(Intervention).where(Intervention.case_id == case.id).order_by(Intervention.created_at.desc())
    ).all():
        visible_notes = []
        for n in iv.notes:
            if n.is_counselling_restricted and user.role != RoleName.COUNSELLOR.value:
                continue
            visible_notes.append(
                {
                    "id": n.id,
                    "author_name": users.get(n.author_id, "Staff"),
                    "note": n.note,
                    "is_counselling_restricted": n.is_counselling_restricted,
                    "created_at": n.created_at.isoformat(),
                }
            )
        followups_out = [
            {
                "id": fu.id,
                "due_at": fu.due_at.isoformat(),
                "completed_at": fu.completed_at.isoformat() if fu.completed_at else None,
                "outcome": fu.outcome,
                "notes": fu.notes,
                "rescore_tier_before": fu.rescore_tier_before,
                "rescore_tier_after": fu.rescore_tier_after,
                "loop_closed": fu.loop_closed,
            }
            for fu in iv.followups
        ]
        interventions_out.append(
            {
                "id": iv.id,
                "category": iv.category,
                "action_plan": iv.action_plan,
                "status": iv.status,
                "outcome_notes": iv.outcome_notes,
                "assigned_to_name": users.get(iv.assigned_to_id, "Staff"),
                "next_followup_at": iv.next_followup_at.isoformat() if iv.next_followup_at else None,
                "notes": visible_notes,
                "followups": followups_out,
                "created_at": iv.created_at.isoformat(),
            }
        )

    staff_list = [
        {"id": u.id, "full_name": u.full_name, "role": u.role}
        for u in db.scalars(select(User).where(User.role.in_([r.value for r in CARE_ROLES]))).all()
    ]

    return {
        "case": {
            "id": case.id,
            "status": case.status,
            "tier": case.tier,
            "routed_role": case.routed_role,
            "secondary_role": case.secondary_role,
            "assigned_to_id": case.assigned_to_id,
            "assigned_to_name": users.get(case.assigned_to_id, "Unassigned"),
            "first_contact_at": case.first_contact_at.isoformat() if case.first_contact_at else None,
            "first_contact_hours": case.first_contact_hours,
            "acknowledged_at": case.acknowledged_at.isoformat() if case.acknowledged_at else None,
            "closed_at": case.closed_at.isoformat() if case.closed_at else None,
            "sla": _sla_remaining_info(case),
            "created_at": case.created_at.isoformat(),
        },
        "student": {
            "id": student.id,
            "student_code": student.student_code,
            "name": student.name,
            "department": dept.code if dept else "",
            "year": student.year,
            "hostel": student.hostel,
            "consent_active": student.consent_active,
        },
        "flag": {
            "id": flag.id,
            "week_no": flag.week_no,
            "score": flag.score,
            "tier": flag.tier,
            "previous_tier": flag.previous_tier,
            "ruleset_version": flag.ruleset_version,
            "active_groups": flag.active_groups,
            "data_considered": flag.data_considered,
            "data_unavailable": flag.data_unavailable,
            "why_not_flagged": flag.why_not_flagged,
            "is_crisis": flag.is_crisis,
            "override_reason": flag.override_reason,
            "dismissed_reason": flag.dismissed_reason,
            "evidence": [
                {
                    "id": ev.id,
                    "rule_code": ev.rule_code,
                    "rule_group": ev.rule_group,
                    "rule_name": ev.rule_name,
                    "points": ev.points,
                    "evidence_text": ev.evidence_text,
                    "is_soft": ev.is_soft,
                }
                for ev in flag.evidence
            ],
        },
        "counterfactual": cf,
        "next_best_support": suggestions,
        "interventions": interventions_out,
        "care_staff": staff_list,
    }


@router.post("/cases/{case_id}/acknowledge")
def acknowledge_case(
    case_id: int,
    user: User = Depends(require_roles(*CARE_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    student = db.get(Student, case.student_id)
    _ensure_case_access(db, user, case, student)

    if case.status == AlertStatus.NEW.value:
        case.status = AlertStatus.UNDER_REVIEW.value
    case.acknowledged_at = case.acknowledged_at or datetime.now(UTC)
    flag = db.get(Flag, case.flag_id)
    if flag and flag.status == AlertStatus.NEW.value:
        flag.status = AlertStatus.UNDER_REVIEW.value
    write_audit(db, actor=user, action="CASE_ACKNOWLEDGED", target_type="case", target_id=case.id)
    db.commit()
    return {"status": case.status}


@router.post("/cases/{case_id}/reassign")
def reassign_case(
    case_id: int,
    payload: ReassignIn,
    user: User = Depends(require_roles(RoleName.COUNSELLOR, RoleName.ADMIN, RoleName.MENTOR)),
    db: Session = Depends(get_db),
) -> dict:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    assignee = db.get(User, payload.assigned_to_id)
    if not assignee:
        raise HTTPException(status_code=404, detail="Target staff user not found")

    case.assigned_to_id = assignee.id
    if payload.routed_role:
        case.routed_role = payload.routed_role
    notify_user(
        db,
        user_id=assignee.id,
        title="Case assigned to you",
        message=f"Case #{case.id} has been assigned to you for review.",
        link=f"/app/cases/{case.id}",
        severity="info",
    )
    write_audit(
        db,
        actor=user,
        action="CASE_REASSIGNED",
        target_type="case",
        target_id=case.id,
        details={"assigned_to": assignee.username},
    )
    db.commit()
    return {"assigned_to_id": assignee.id, "assigned_to_name": assignee.full_name}


@router.post("/cases/{case_id}/dismiss")
def dismiss_case(
    case_id: int,
    payload: DismissIn,
    user: User = Depends(require_roles(*CARE_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    student = db.get(Student, case.student_id)
    _ensure_case_access(db, user, case, student)

    case.status = AlertStatus.DISMISSED.value
    case.closed_at = datetime.now(UTC)
    flag = db.get(Flag, case.flag_id)
    if flag:
        flag.status = AlertStatus.DISMISSED.value
        flag.is_active = False
        flag.dismissed_reason = payload.reason
    student.current_tier = "green"
    write_audit(
        db,
        actor=user,
        action="FLAG_DISMISSED",
        target_type="case",
        target_id=case.id,
        purpose=payload.reason,
    )
    db.commit()
    return {"status": case.status}


@router.post("/cases/{case_id}/override-tier")
def override_case_tier(
    case_id: int,
    payload: OverrideTierIn,
    user: User = Depends(require_roles(*CARE_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    student = db.get(Student, case.student_id)
    _ensure_case_access(db, user, case, student)

    old_tier = case.tier
    case.tier = payload.tier
    student.current_tier = payload.tier
    flag = db.get(Flag, case.flag_id)
    if flag:
        flag.previous_tier = old_tier
        flag.tier = payload.tier
        flag.override_reason = payload.reason
    write_audit(
        db,
        actor=user,
        action="TIER_OVERRIDDEN",
        target_type="case",
        target_id=case.id,
        purpose=payload.reason,
        details={"from": old_tier, "to": payload.tier},
    )
    db.commit()
    return {"tier": case.tier}


@router.post("/cases/{case_id}/interventions")
def create_intervention(
    case_id: int,
    payload: InterventionCreateIn,
    user: User = Depends(require_roles(*CARE_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    student = db.get(Student, case.student_id)
    _ensure_case_access(db, user, case, student)

    now = datetime.now(UTC)
    if case.first_contact_at is None:
        started = case.sla_started_at if case.sla_started_at.tzinfo else case.sla_started_at.replace(tzinfo=UTC)
        case.first_contact_at = now
        case.first_contact_hours = round(max(0.1, (now - started).total_seconds() / 3600.0), 2)
    case.status = AlertStatus.INTERVENTION_CREATED.value
    flag = db.get(Flag, case.flag_id)
    if flag:
        flag.status = AlertStatus.INTERVENTION_CREATED.value

    followup_due = now + timedelta(days=payload.next_followup_days)
    iv = Intervention(
        case_id=case.id,
        student_id=student.id,
        assigned_to_id=user.id,
        category=payload.category,
        action_plan=payload.action_plan,
        status=InterventionStatus.IN_PROGRESS.value,
        next_followup_at=followup_due,
    )
    db.add(iv)
    db.flush()

    fu = Followup(
        intervention_id=iv.id,
        due_at=followup_due,
        rescore_tier_before=case.tier,
    )
    db.add(fu)

    write_audit(
        db,
        actor=user,
        action="INTERVENTION_CREATED",
        target_type="intervention",
        target_id=iv.id,
        details={"case_id": case.id, "category": payload.category, "first_contact_hours": case.first_contact_hours},
    )
    db.commit()
    return {"intervention_id": iv.id, "first_contact_hours": case.first_contact_hours, "followup_id": fu.id}


@router.patch("/interventions/{intervention_id}")
def update_intervention(
    intervention_id: int,
    payload: InterventionPatchIn,
    user: User = Depends(require_roles(*CARE_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    iv = db.get(Intervention, intervention_id)
    if not iv:
        raise HTTPException(status_code=404, detail="Intervention not found")
    case = db.get(Case, iv.case_id)
    student = db.get(Student, iv.student_id)
    _ensure_case_access(db, user, case, student)

    if payload.status:
        iv.status = payload.status
        if payload.status == InterventionStatus.COMPLETED.value:
            case.status = AlertStatus.RESOLVED.value
            case.closed_at = datetime.now(UTC)
            flag = db.get(Flag, case.flag_id)
            if flag:
                flag.status = AlertStatus.RESOLVED.value
                flag.is_active = False
    if payload.action_plan:
        iv.action_plan = payload.action_plan
    if payload.outcome_notes is not None:
        iv.outcome_notes = payload.outcome_notes

    write_audit(db, actor=user, action="INTERVENTION_UPDATED", target_type="intervention", target_id=iv.id)
    db.commit()
    return {"id": iv.id, "status": iv.status}


@router.post("/interventions/{intervention_id}/notes")
def add_intervention_note(
    intervention_id: int,
    payload: InterventionNoteIn,
    user: User = Depends(require_roles(*CARE_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    iv = db.get(Intervention, intervention_id)
    if not iv:
        raise HTTPException(status_code=404, detail="Intervention not found")
    if payload.is_counselling_restricted and user.role != RoleName.COUNSELLOR.value:
        raise HTTPException(status_code=403, detail="Only counsellors can write counselling-restricted notes")

    note = InterventionNote(
        intervention_id=iv.id,
        author_id=user.id,
        note=payload.note,
        is_counselling_restricted=payload.is_counselling_restricted,
    )
    db.add(note)
    write_audit(
        db,
        actor=user,
        action="INTERVENTION_NOTE_ADDED",
        target_type="intervention",
        target_id=iv.id,
        details={"restricted": payload.is_counselling_restricted},
    )
    db.commit()
    return {"id": note.id}


@router.get("/followups")
def list_followups(
    user: User = Depends(require_roles(*CARE_ROLES)),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = (
        select(Followup, Intervention, Case, Student)
        .join(Intervention, Followup.intervention_id == Intervention.id)
        .join(Case, Intervention.case_id == Case.id)
        .join(Student, Intervention.student_id == Student.id)
    )
    stmt = _filter_cases_for_user(db, user, stmt)
    rows = db.execute(stmt.order_by(Followup.due_at.asc())).all()
    now = datetime.now(UTC)

    out = []
    for fu, iv, case, st in rows:
        due = fu.due_at if fu.due_at.tzinfo else fu.due_at.replace(tzinfo=UTC)
        state = "completed" if fu.completed_at else ("overdue" if due < now else "upcoming")
        out.append(
            {
                "id": fu.id,
                "intervention_id": iv.id,
                "case_id": case.id,
                "student_id": st.id,
                "student_code": st.student_code,
                "student_name": st.name,
                "category": iv.category,
                "due_at": due.isoformat(),
                "completed_at": fu.completed_at.isoformat() if fu.completed_at else None,
                "outcome": fu.outcome,
                "notes": fu.notes,
                "rescore_tier_before": fu.rescore_tier_before,
                "rescore_tier_after": fu.rescore_tier_after,
                "loop_closed": fu.loop_closed,
                "state": state,
            }
        )
    return out


@router.patch("/followups/{followup_id}")
def complete_followup(
    followup_id: int,
    payload: FollowupCompleteIn,
    user: User = Depends(require_roles(*CARE_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    fu = db.get(Followup, followup_id)
    if not fu:
        raise HTTPException(status_code=404, detail="Follow-up not found")
    iv = db.get(Intervention, fu.intervention_id)
    case = db.get(Case, iv.case_id)
    student = db.get(Student, iv.student_id)
    _ensure_case_access(db, user, case, student)

    now = datetime.now(UTC)
    fu.completed_at = now
    fu.outcome = payload.outcome
    fu.notes = payload.notes

    # Re-score the student using the pure engine and check whether flag cleared
    latest_w = get_latest_week(db)
    hist = build_student_history(db, student)
    if payload.outcome in (FollowupOutcome.STUDENT_CONTACTED.value, FollowupOutcome.SUPPORT_ACCEPTED.value):
        hist.mentor_contact_weeks.add(latest_w)
    rescore = evaluate_student_week(
        hist,
        latest_w,
        cfg=get_active_rule_config(db),
        flags=get_feature_flags(db),
        crisis_keywords=get_crisis_keywords(db),
    )
    fu.rescore_tier_after = rescore.tier

    # Never treat no response / unable to contact as safe or recovered!
    no_contact = payload.outcome in (
        FollowupOutcome.UNABLE_TO_CONTACT.value,
        FollowupOutcome.CONTACT_ATTEMPTED.value,
    )
    if not no_contact and TIER_RANK.get(rescore.tier, 0) < TIER_RANK.get(fu.rescore_tier_before or "watch", 1):
        fu.loop_closed = True
        iv.status = InterventionStatus.COMPLETED.value
        case.status = AlertStatus.RESOLVED.value
        case.closed_at = now
        flag = db.get(Flag, case.flag_id)
        if flag:
            flag.status = AlertStatus.RESOLVED.value
            flag.is_active = False
        student.current_tier = rescore.tier
        student.current_score = rescore.score
    else:
        fu.loop_closed = False
        case.status = AlertStatus.FOLLOW_UP.value
        iv.status = InterventionStatus.FOLLOW_UP_REQUIRED.value
        # Auto-schedule a 7-day follow-up task
        next_due = now + timedelta(days=payload.schedule_next_days or 7)
        iv.next_followup_at = next_due
        db.add(
            Followup(
                intervention_id=iv.id,
                due_at=next_due,
                rescore_tier_before=rescore.tier,
            )
        )

    write_audit(
        db,
        actor=user,
        action="FOLLOWUP_RECORDED",
        target_type="followup",
        target_id=fu.id,
        details={"outcome": payload.outcome, "loop_closed": fu.loop_closed, "rescore_tier": rescore.tier},
    )
    db.commit()
    return {
        "followup_id": fu.id,
        "outcome": fu.outcome,
        "rescore_tier_before": fu.rescore_tier_before,
        "rescore_tier_after": fu.rescore_tier_after,
        "loop_closed": fu.loop_closed,
    }
