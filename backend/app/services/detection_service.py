from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.care import Case
from app.models.detection import DetectionRule, DetectionRun, Flag, FlagEvidence
from app.models.enums import AlertStatus
from app.models.signal import (
    Checkin,
    FriendConcern,
    LmsEvent,
    ParentConcern,
    StaffNote,
    WeeklySignal,
)
from app.models.student import LeaveRecord, Student
from app.models.system import SystemSetting
from app.models.user import User
from app.scoring.baselines import compute_rhythm_metrics_from_events
from app.scoring.engine import (
    compute_isolation_forest_anomalies,
    compute_lead_time_counterfactual,
    evaluate_student_week,
)
from app.scoring.types import (
    DEFAULT_CRISIS_KEYWORDS,
    CheckinInput,
    FeatureFlags,
    FriendReportInput,
    ParentConcernInput,
    RuleConfig,
    StudentSignalHistory,
)
from app.services.audit import write_audit
from app.services.care_service import open_or_update_case_for_flag


def get_active_rule_config(db: Session) -> RuleConfig:
    rule_row = db.scalar(
        select(DetectionRule).where(DetectionRule.is_active.is_(True)).order_by(DetectionRule.id.desc())
    )
    if not rule_row:
        return RuleConfig()
    cfg_dict = rule_row.config_json or {}
    valid_fields = {f for f in RuleConfig.__dataclass_fields__}
    filtered = {k: v for k, v in cfg_dict.items() if k in valid_fields}
    filtered["version"] = rule_row.version
    return RuleConfig(**filtered)


def get_feature_flags(db: Session) -> FeatureFlags:
    settings = get_settings()
    row = db.get(SystemSetting, "feature_flags")
    data = row.value_json if row else {}
    return FeatureFlags(
        extended_rules=bool(data.get("extended_rules", settings.FEATURE_EXTENDED_RULES)),
        parent_signal=bool(data.get("parent_signal", settings.FEATURE_PARENT_SIGNAL)),
        behaviour_rhythm=bool(data.get("behaviour_rhythm", settings.FEATURE_BEHAVIOUR_RHYTHM)),
        text_sentiment=bool(data.get("text_sentiment", settings.FEATURE_TEXT_SENTIMENT)),
        baseline_deviation=bool(data.get("baseline_deviation", settings.FEATURE_BASELINE_DEVIATION)),
        isolation_forest=bool(data.get("isolation_forest", settings.FEATURE_ISOLATION_FOREST)),
    )


def get_crisis_keywords(db: Session) -> list[str]:
    row = db.get(SystemSetting, "crisis_keywords")
    if row and isinstance(row.value_json.get("keywords"), list):
        return [str(x) for x in row.value_json["keywords"]]
    return list(DEFAULT_CRISIS_KEYWORDS)


def build_student_history(db: Session, student: Student) -> StudentSignalHistory:
    hist = StudentSignalHistory(
        student_code=student.student_code,
        consent_active=student.consent_active,
    )
    sigs = db.scalars(select(WeeklySignal).where(WeeklySignal.student_id == student.id)).all()
    for s in sigs:
        if s.type == "logins" and s.value is not None:
            hist.logins[s.week_no] = float(s.value)
        elif s.type == "assignments" and s.value is not None:
            hist.assignments[s.week_no] = float(s.value)
        elif s.type == "attendance" and s.value is not None:
            hist.attendance[s.week_no] = float(s.value)
        elif s.type == "marks" and s.value is not None:
            hist.marks[s.week_no] = float(s.value)
        elif s.type == "mood" and s.value is not None:
            hist.mood[s.week_no] = float(s.value)
        elif s.type == "fee":
            hist.fee[s.week_no] = s.text_value or ("overdue" if s.value == 2 else "due" if s.value == 1 else "ok")

    for ci in db.scalars(select(Checkin).where(Checkin.student_id == student.id)).all():
        hist.mood[ci.week_no] = float(ci.mood)
        hist.checkins.append(CheckinInput(week_no=ci.week_no, mood=float(ci.mood), text=ci.text, chips=ci.chips or []))

    for fr in db.scalars(select(FriendConcern).where(FriendConcern.student_id == student.id)).all():
        hist.friend_reports.append(
            FriendReportInput(week_no=fr.week_no, reason_chip=fr.reason_chip, note=fr.note)
        )

    for pc in db.scalars(select(ParentConcern).where(ParentConcern.student_id == student.id)).all():
        hist.parent_concerns.append(
            ParentConcernInput(
                week_no=pc.week_no,
                chips=pc.chips or [],
                staff_verified=pc.staff_verified,
                note=pc.note,
            )
        )

    for sn in db.scalars(select(StaffNote).where(StaffNote.student_id == student.id)).all():
        hist.staff_notes_texts.append((sn.week_no, sn.note))

    for lr in db.scalars(
        select(LeaveRecord).where(LeaveRecord.student_id == student.id, LeaveRecord.approved.is_(True))
    ).all():
        hist.approved_leave_weeks.add(lr.week_no)

    # LMS events for behaviour rhythm
    lms = db.scalars(select(LmsEvent).where(LmsEvent.student_id == student.id)).all()
    if lms:
        by_week: dict[int, list[dict]] = defaultdict(list)
        for ev in lms:
            ts = ev.timestamp if ev.timestamp.tzinfo else ev.timestamp.replace(tzinfo=UTC)
            by_week[ev.week_no].append(
                {
                    "timestamp": ts,
                    "hour": ts.hour,
                    "event_type": ev.event_type,
                    "duration_minutes": ev.duration_minutes,
                }
            )
        hist.rhythm_metrics = compute_rhythm_metrics_from_events(by_week)

    return hist


def get_latest_week(db: Session) -> int:
    max_sig = db.scalars(select(WeeklySignal.week_no).order_by(WeeklySignal.week_no.desc())).first()
    return int(max_sig) if max_sig else 10


def run_detection_pipeline(
    db: Session,
    *,
    week_no: int | None = None,
    trigger_source: str = "manual",
    actor: User | None = None,
    notify: bool = True,
    student_ids: list[int] | None = None,
) -> DetectionRun:
    target_week = week_no or get_latest_week(db)
    cfg = get_active_rule_config(db)
    ff = get_feature_flags(db)
    keywords = get_crisis_keywords(db)

    query = select(Student)
    if student_ids:
        query = query.where(Student.id.in_(student_ids))
    students = db.scalars(query.order_by(Student.student_code)).all()

    histories = {s.id: build_student_history(db, s) for s in students}

    # Optional Isolation Forest cohort anomaly corroboration
    anomaly_codes: set[str] = set()
    if ff.extended_rules or ff.isolation_forest:
        feat_rows = []
        for s in students:
            h = histories[s.id]
            feat_rows.append(
                (
                    s.student_code,
                    [
                        h.logins.get(target_week, float("nan")),
                        h.assignments.get(target_week, float("nan")),
                        h.attendance.get(target_week, float("nan")),
                        h.mood.get(target_week, float("nan")),
                    ],
                )
            )
        anomaly_codes = compute_isolation_forest_anomalies(feat_rows)

    run = DetectionRun(
        ruleset_version=cfg.version,
        week_no=target_week,
        trigger_source=trigger_source,
        students_evaluated=len(students),
        flags_created=0,
        summary_json={"tiers": {"green": 0, "watch": 0, "priority": 0, "urgent": 0}},
        created_by_id=actor.id if actor else None,
    )
    db.add(run)
    db.flush()

    tier_counts = {"green": 0, "watch": 0, "priority": 0, "urgent": 0}
    flags_created = 0

    for student in students:
        hist = histories[student.id]
        res = evaluate_student_week(
            hist,
            target_week,
            cfg=cfg,
            flags=ff,
            crisis_keywords=keywords,
            isolation_anomaly_flag=(student.student_code in anomaly_codes),
        )
        cf = compute_lead_time_counterfactual(hist, target_week, cfg=cfg, flags=ff)

        prev_tier = student.current_tier
        student.current_tier = res.tier
        student.current_score = res.score
        tier_counts[res.tier] = tier_counts.get(res.tier, 0) + 1

        # Check existing active open flag to prevent duplicates
        existing_active = db.scalar(
            select(Flag)
            .where(Flag.student_id == student.id, Flag.is_active.is_(True))
            .order_by(Flag.id.desc())
        )

        if res.tier == "green":
            # Store why-not-flagged on latest green snapshot / clear active flag if not already resolved
            if existing_active and existing_active.status not in (
                AlertStatus.RESOLVED.value,
                AlertStatus.DISMISSED.value,
            ):
                existing_active.is_active = False
                existing_active.status = AlertStatus.RESOLVED.value
                existing_case = db.scalar(select(Case).where(Case.flag_id == existing_active.id))
                if existing_case and existing_case.status != AlertStatus.RESOLVED.value:
                    existing_case.status = AlertStatus.RESOLVED.value
                    existing_case.closed_at = datetime.now(UTC)

            if res.why_not_flagged and "Approved leave" in res.why_not_flagged:
                # Record a non-active suppressed snapshot so Student 360 shows the Why NOT flagged box
                snap = Flag(
                    run_id=run.id,
                    student_id=student.id,
                    week_no=target_week,
                    score=res.score,
                    tier="green",
                    previous_tier=prev_tier,
                    status=AlertStatus.RESOLVED.value,
                    ruleset_version=res.ruleset_version,
                    active_groups=[],
                    data_considered=res.data_considered,
                    data_unavailable=res.data_unavailable,
                    why_not_flagged=res.why_not_flagged,
                    is_active=False,
                )
                db.add(snap)
            continue

        # Non-green tier: update existing open flag if same/ongoing condition, else create new flag
        if existing_active and existing_active.status not in (
            AlertStatus.RESOLVED.value,
            AlertStatus.DISMISSED.value,
        ):
            existing_active.run_id = run.id
            existing_active.week_no = target_week
            existing_active.score = res.score
            existing_active.previous_tier = existing_active.tier
            existing_active.tier = res.tier
            existing_active.active_groups = res.active_groups
            existing_active.data_considered = res.data_considered
            existing_active.data_unavailable = res.data_unavailable
            existing_active.why_not_flagged = res.why_not_flagged
            existing_active.first_flagged_week = cf["first_flagged_week"]
            existing_active.conventional_week = cf["conventional_week"]
            existing_active.lead_time_weeks = cf["lead_time_weeks"]
            existing_active.is_crisis = res.is_crisis

            # Replace evidence rows with latest week's explanation
            for old_ev in list(existing_active.evidence):
                db.delete(old_ev)
            db.flush()
            for ev in res.evidence:
                db.add(
                    FlagEvidence(
                        flag_id=existing_active.id,
                        rule_code=ev.rule_code,
                        rule_group=ev.rule_group,
                        rule_name=ev.rule_name,
                        points=ev.points,
                        evidence_text=ev.evidence_text,
                        is_soft=ev.is_soft,
                    )
                )
            existing_case = db.scalar(select(Case).where(Case.flag_id == existing_active.id))
            open_or_update_case_for_flag(
                db, flag=existing_active, student=student, existing_case=existing_case, notify=notify
            )
        else:
            flag = Flag(
                run_id=run.id,
                student_id=student.id,
                week_no=target_week,
                score=res.score,
                tier=res.tier,
                previous_tier=prev_tier,
                status=AlertStatus.NEW.value,
                ruleset_version=res.ruleset_version,
                active_groups=res.active_groups,
                data_considered=res.data_considered,
                data_unavailable=res.data_unavailable,
                why_not_flagged=res.why_not_flagged,
                first_flagged_week=cf["first_flagged_week"],
                conventional_week=cf["conventional_week"],
                lead_time_weeks=cf["lead_time_weeks"],
                is_crisis=res.is_crisis,
                is_active=True,
            )
            db.add(flag)
            db.flush()
            for ev in res.evidence:
                db.add(
                    FlagEvidence(
                        flag_id=flag.id,
                        rule_code=ev.rule_code,
                        rule_group=ev.rule_group,
                        rule_name=ev.rule_name,
                        points=ev.points,
                        evidence_text=ev.evidence_text,
                        is_soft=ev.is_soft,
                    )
                )
            open_or_update_case_for_flag(db, flag=flag, student=student, existing_case=None, notify=notify)
            flags_created += 1

    run.flags_created = flags_created
    run.summary_json = {"tiers": tier_counts, "week_no": target_week}
    write_audit(
        db,
        actor=actor,
        actor_role=actor.role if actor else "system",
        action="DETECTION_RUN",
        target_type="detection_run",
        target_id=run.id,
        details={"week_no": target_week, "trigger": trigger_source, "tiers": tier_counts},
    )
    db.flush()
    return run
