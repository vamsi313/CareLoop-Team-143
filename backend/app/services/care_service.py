from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.care import Case, RoutingRule
from app.models.detection import Flag
from app.models.enums import AlertStatus, RoleName, Tier
from app.models.student import Student
from app.models.system import Notification
from app.models.user import User
from app.services.audit import write_audit
from app.services.email_service import queue_and_send_email
from app.services.sse_bus import sse_bus

TIER_RANK = {"green": 0, "watch": 1, "priority": 2, "urgent": 3}
SLA_HOURS_BY_TIER = {
    Tier.URGENT.value: 24,
    Tier.PRIORITY.value: 72,
    Tier.WATCH.value: 168,
}


def notify_user(
    db: Session,
    *,
    user_id: int,
    title: str,
    message: str,
    link: str = "/app/alerts",
    severity: str = "info",
) -> Notification:
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        link=link,
        severity=severity,
    )
    db.add(notif)
    db.flush()
    sse_bus.publish(
        user_id,
        "notification",
        {
            "id": notif.id,
            "title": title,
            "message": message,
            "link": link,
            "severity": severity,
            "created_at": notif.created_at.isoformat() if notif.created_at else datetime.now(UTC).isoformat(),
        },
    )
    return notif


def determine_routing(
    db: Session,
    student: Student,
    active_groups: list[str],
    is_crisis: bool,
) -> tuple[str, str | None, int | None]:
    """Choose primary routed role, secondary visibility role, and default assignee user_id."""
    if is_crisis:
        lead = db.scalar(select(User).where(User.role == RoleName.COUNSELLOR, User.is_counsellor_lead.is_(True)))
        if not lead:
            lead = db.scalar(select(User).where(User.role == RoleName.COUNSELLOR))
        return RoleName.COUNSELLOR.value, None, lead.id if lead else None

    rules = db.scalars(select(RoutingRule).where(RoutingRule.is_active.is_(True)).order_by(RoutingRule.priority)).all()
    group_set = set(active_groups)

    routed_role = RoleName.MENTOR.value
    secondary_role: str | None = None

    for r in rules:
        if r.reason_group in group_set:
            routed_role = r.target_role
            secondary_role = r.secondary_role
            break

    assignee_id: int | None = None
    if routed_role == RoleName.MENTOR.value:
        assignee_id = student.mentor_id
    elif routed_role == RoleName.COUNSELLOR.value:
        c = db.scalar(select(User).where(User.role == RoleName.COUNSELLOR, User.is_counsellor_lead.is_(True)))
        if not c:
            c = db.scalar(select(User).where(User.role == RoleName.COUNSELLOR))
        assignee_id = c.id if c else None
    elif routed_role == RoleName.FINANCIAL_AID.value:
        fa = db.scalar(select(User).where(User.role == RoleName.FINANCIAL_AID))
        assignee_id = fa.id if fa else None
    elif routed_role == RoleName.HOSTEL_WARDEN.value:
        hw = db.scalar(select(User).where(User.role == RoleName.HOSTEL_WARDEN))
        assignee_id = hw.id if hw else None

    return routed_role, secondary_role, assignee_id


def open_or_update_case_for_flag(
    db: Session,
    *,
    flag: Flag,
    student: Student,
    existing_case: Case | None,
    notify: bool = True,
) -> Case:
    routed_role, secondary_role, assignee_id = determine_routing(
        db, student, flag.active_groups, flag.is_crisis
    )
    sla_hours = SLA_HOURS_BY_TIER.get(flag.tier, 168)
    now = datetime.now(UTC)

    if existing_case is not None:
        prev_tier = existing_case.tier
        existing_case.flag_id = flag.id
        existing_case.tier = flag.tier
        existing_case.routed_role = routed_role
        existing_case.secondary_role = secondary_role
        if existing_case.assigned_to_id is None:
            existing_case.assigned_to_id = assignee_id
        if TIER_RANK.get(flag.tier, 0) > TIER_RANK.get(prev_tier, 0):
            existing_case.sla_hours = sla_hours
            existing_case.sla_due_at = existing_case.sla_started_at + timedelta(hours=sla_hours)
            if notify and existing_case.assigned_to_id:
                notify_user(
                    db,
                    user_id=existing_case.assigned_to_id,
                    title="Case priority updated",
                    message=f"A student care review case ({student.student_code}) requires updated review.",
                    link=f"/app/cases/{existing_case.id}",
                    severity="warning" if flag.tier != "urgent" else "urgent",
                )
        db.flush()
        return existing_case

    case = Case(
        flag_id=flag.id,
        student_id=student.id,
        assigned_to_id=assignee_id,
        routed_role=routed_role,
        secondary_role=secondary_role,
        status=AlertStatus.NEW.value,
        tier=flag.tier,
        sla_hours=sla_hours,
        sla_started_at=now,
        sla_due_at=now + timedelta(hours=sla_hours),
    )
    db.add(case)
    db.flush()

    if notify and assignee_id:
        assignee = db.get(User, assignee_id)
        notify_user(
            db,
            user_id=assignee_id,
            title="New student review recommended" if not flag.is_crisis else "Prompt outreach requested",
            message=f"Case #{case.id} ({student.student_code}) is ready for human review.",
            link=f"/app/cases/{case.id}",
            severity="urgent" if flag.tier == "urgent" else "warning",
        )
        if assignee:
            queue_and_send_email(
                db,
                recipient_email=assignee.email,
                subject="CareLoop: A student needs outreach",
                body=(
                    f"Hello {assignee.full_name},\n\n"
                    f"A student support review case (#{case.id}) has been routed to your queue. "
                    "Please open CareLoop to review the context and reach out.\n"
                    "(No sensitive details are included in notifications.)"
                ),
                category="alert",
            )

    return case


def check_and_escalate_slas(db: Session, *, actor: User | None = None) -> dict:
    """Evaluate active case SLA timers: 50% warning, 100% overdue -> auto-escalate to counsellor lead."""
    now = datetime.now(UTC)
    open_cases = db.scalars(
        select(Case).where(
            Case.status.in_([AlertStatus.NEW.value, AlertStatus.UNDER_REVIEW.value]),
            Case.first_contact_at.is_(None),
        )
    ).all()

    counsellor_lead = db.scalar(
        select(User).where(User.role == RoleName.COUNSELLOR, User.is_counsellor_lead.is_(True))
    )
    warnings_sent = 0
    escalations = 0

    for c in open_cases:
        started = c.sla_started_at if c.sla_started_at.tzinfo else c.sla_started_at.replace(tzinfo=UTC)
        due = c.sla_due_at if c.sla_due_at.tzinfo else c.sla_due_at.replace(tzinfo=UTC)
        total_sec = max((due - started).total_seconds(), 1.0)
        elapsed_sec = (now - started).total_seconds()
        pct = elapsed_sec / total_sec

        if pct >= 1.0 and not c.sla_escalated:
            c.sla_escalated = True
            c.routed_role = RoleName.COUNSELLOR.value
            if counsellor_lead:
                c.assigned_to_id = counsellor_lead.id
                notify_user(
                    db,
                    user_id=counsellor_lead.id,
                    title="Overdue review escalated",
                    message=f"Case #{c.id} exceeded its response window and was escalated for prompt outreach.",
                    link=f"/app/cases/{c.id}",
                    severity="urgent",
                )
                queue_and_send_email(
                    db,
                    recipient_email=counsellor_lead.email,
                    subject="CareLoop Escalation: Case overdue for first contact",
                    body=f"Case #{c.id} exceeded its response timer and has been escalated to Counsellor Lead.",
                    category="escalation",
                )
            write_audit(
                db,
                actor=actor,
                actor_role="system" if actor is None else actor.role,
                action="SLA_ESCALATED",
                target_type="case",
                target_id=c.id,
                details={"sla_hours": c.sla_hours},
            )
            escalations += 1
        elif pct >= 0.5 and not c.sla_warning_sent:
            c.sla_warning_sent = True
            if c.assigned_to_id:
                notify_user(
                    db,
                    user_id=c.assigned_to_id,
                    title="Response timer at 50%",
                    message=f"Case #{c.id} is halfway through its response window.",
                    link=f"/app/cases/{c.id}",
                    severity="warning",
                )
            warnings_sent += 1

    db.flush()
    return {"checked": len(open_cases), "warnings_sent": warnings_sent, "escalations": escalations}
