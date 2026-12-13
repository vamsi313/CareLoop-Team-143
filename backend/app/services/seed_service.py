import csv
import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.care import Case, Followup, Intervention, InterventionNote, RoutingRule
from app.models.detection import DetectionRule, DetectionRun, EvalLabel, Flag, FlagEvidence
from app.models.enums import (
    AlertStatus,
    FollowupOutcome,
    InterventionCategory,
    InterventionStatus,
    RoleName,
)
from app.models.signal import (
    Checkin,
    FriendConcern,
    FriendReporterIdentity,
    LmsEvent,
    ParentConcern,
    ParentInvite,
    StaffNote,
    WeeklySignal,
)
from app.models.student import Consent, LeaveRecord, Student, TrustedContact
from app.models.system import (
    AuditLog,
    EmailOutbox,
    ImportBatch,
    ImportError,
    Notification,
    SystemSetting,
)
from app.models.user import Department, Role, User
from app.scoring.types import DEFAULT_CRISIS_KEYWORDS, RuleConfig
from app.services.detection_service import run_detection_pipeline

DEMO_PASSWORD = "CareLoopDemo!2026"

FIRST_NAMES = [
    "Aarav", "Aditi", "Akshay", "Anjali", "Arvind", "Bhavya", "Chaitanya", "Deepika",
    "Dev", "Divya", "Esha", "Gaurav", "Harini", "Ishaan", "Jahnvi", "Karan",
    "Kavya", "Kiran", "Krish", "Manasa", "Meghana", "Nikhil", "Nisha", "Pradeep",
    "Priyanka", "Raghav", "Rajesh", "Rhea", "Rishabh", "Roshni", "Sahil", "Sanya",
    "Shreya", "Siddharth", "Snehal", "Surya", "Tarun", "Uday", "Vaishnavi", "Varun",
    "Vidya", "Vikram", "Yash", "Zoya",
]
LAST_NAMES = [
    "Agarwal", "Bhat", "Choudhary", "Deshmukh", "Garg", "Iyer", "Jain", "Joshi",
    "Kapoor", "Kulkarni", "Malhotra", "Menon", "Mishra", "Mukherjee", "Naidu", "Nair",
    "Pandey", "Patel", "Pillai", "Prasad", "Raju", "Rao", "Reddy", "Saxena",
    "Sen", "Sharma", "Shetty", "Singh", "Srinivasan", "Subramanian", "Tiwari", "Varma",
]
DEPT_CODES = ["CSE", "ECE", "MECH", "IT", "CIVIL", "BIO"]
DEPT_NAMES = {
    "CSE": "Computer Science & Engineering",
    "ECE": "Electronics & Communication",
    "MECH": "Mechanical Engineering",
    "IT": "Information Technology",
    "CIVIL": "Civil Engineering",
    "BIO": "Biotechnology",
}
HOSTELS = ["A", "B", "C", "G"]


def clear_all_data(db: Session) -> None:
    """Truncate tables in dependency-safe order for deterministic reset."""
    for model in (
        Followup,
        InterventionNote,
        Intervention,
        Case,
        FlagEvidence,
        Flag,
        DetectionRun,
        EvalLabel,
        FriendReporterIdentity,
        FriendConcern,
        ParentConcern,
        ParentInvite,
        StaffNote,
        Checkin,
        LmsEvent,
        WeeklySignal,
        LeaveRecord,
        TrustedContact,
        Consent,
        Notification,
        EmailOutbox,
        ImportError,
        ImportBatch,
        AuditLog,
        Student,
        DetectionRule,
        User,
        Department,
        Role,
        RoutingRule,
        SystemSetting,
    ):
        db.execute(delete(model))
    db.flush()


def _seed_lms_events_for_student(
    db: Session,
    *,
    student_id: int,
    week_no: int,
    login_count: int,
    assign_pct: float,
    rng: random.Random,
    late_shift: bool = False,
) -> None:
    base_day = datetime(2026, 9, 1, 9, 0, tzinfo=UTC) + timedelta(days=(week_no - 1) * 7)
    n_events = max(2, min(14, int(round(login_count / 2))))
    for idx in range(n_events):
        day_offset = rng.randint(0, 6)
        if late_shift and idx % 2 == 0:
            hour = rng.randint(0, 4)
        else:
            hour = rng.randint(9, 21)
        ts = base_day + timedelta(days=day_offset, hours=hour - 9, minutes=rng.randint(0, 55))
        ev_type = "assignment_view" if idx % 3 == 0 else "portal_view"
        db.add(
            LmsEvent(
                student_id=student_id,
                week_no=week_no,
                timestamp=ts,
                event_type=ev_type,
                resource=f"course_module_{(idx % 4) + 1}",
                duration_minutes=rng.randint(15, 55),
            )
        )
    if assign_pct >= 50:
        ts = base_day + timedelta(days=5, hours=8)
        db.add(
            LmsEvent(
                student_id=student_id,
                week_no=week_no,
                timestamp=ts,
                event_type="assignment_submit",
                resource=f"week_{week_no}_lab",
                duration_minutes=25,
            )
        )


def seed_database(db: Session, *, reset: bool = False) -> dict:
    existing = db.scalar(select(Student).limit(1))
    if existing and not reset:
        return {"status": "already_seeded"}
    if reset:
        clear_all_data(db)

    settings = get_settings()
    seed_dir = Path(settings.SEED_DIR)
    rng = random.Random(2026)

    # 1. Roles & Departments
    role_map: dict[str, Role] = {}
    for rname, desc in [
        (RoleName.STUDENT, "Student self-service portal & consent"),
        (RoleName.MENTOR, "Faculty mentor / academic advisor"),
        (RoleName.COUNSELLOR, "Campus counsellor & emotional wellbeing team"),
        (RoleName.FINANCIAL_AID, "Financial aid support officer"),
        (RoleName.HOSTEL_WARDEN, "Hostel residential warden"),
        (RoleName.ADMIN, "Platform administrator (aggregates & governance only)"),
    ]:
        r = Role(name=rname.value, description=desc)
        db.add(r)
        role_map[rname.value] = r

    dept_map: dict[str, Department] = {}
    for code in DEPT_CODES:
        d = Department(code=code, name=DEPT_NAMES[code])
        db.add(d)
        dept_map[code] = d
    db.flush()

    # 2. Staff Users (Section 12.2 / Appendix A)
    pw_hash = hash_password(DEMO_PASSWORD)
    staff_specs = [
        ("admin", "admin@careloop.edu.example", "System Administrator", RoleName.ADMIN.value, False, None),
        ("dr.lakshmi", "lakshmi@careloop.edu.example", "Dr. Lakshmi Narayanan", RoleName.COUNSELLOR.value, True, None),
        ("prof.rao", "rao@careloop.edu.example", "Prof. Venkatesh Rao", RoleName.MENTOR.value, False, None),
        ("prof.devi", "devi@careloop.edu.example", "Prof. Aruna Devi", RoleName.MENTOR.value, False, None),
        ("prof.khan", "khan@careloop.edu.example", "Prof. Imran Khan", RoleName.MENTOR.value, False, None),
        ("mr.sharma", "sharma@careloop.edu.example", "Mr. Arvind Sharma", RoleName.FINANCIAL_AID.value, False, None),
        ("ms.priya", "priya@careloop.edu.example", "Ms. Priya Sundaram", RoleName.HOSTEL_WARDEN.value, False, "G"),
    ]
    staff_by_username: dict[str, User] = {}
    for uname, email, fname, rname, is_lead, hostel_scope in staff_specs:
        u = User(
            username=uname,
            email=email,
            full_name=fname,
            password_hash=pw_hash,
            role_id=role_map[rname].id,
            role=rname,
            is_counsellor_lead=is_lead,
            hostel_scope=hostel_scope,
            is_active=True,
        )
        db.add(u)
        staff_by_username[uname] = u
    db.flush()

    # 3. Default Rules, Routing Rules, Settings
    cfg = RuleConfig()
    db.add(
        DetectionRule(
            version="classic-v1",
            name="Classic Explainable Ruleset (Default)",
            config_json={k: getattr(cfg, k) for k in RuleConfig.__dataclass_fields__ if k != "version"},
            is_active=True,
            created_by_id=staff_by_username["admin"].id,
        )
    )

    routing_specs = [
        ("finance", RoleName.FINANCIAL_AID.value, RoleName.MENTOR.value, 1, "Financial stress routes to Financial Aid officer"),
        ("mood", RoleName.COUNSELLOR.value, RoleName.MENTOR.value, 2, "Mood decline routes to Counsellor team"),
        ("silence", RoleName.COUNSELLOR.value, RoleName.MENTOR.value, 3, "Check-in silence routes to Counsellor team"),
        ("peer", RoleName.COUNSELLOR.value, RoleName.MENTOR.value, 4, "Peer concern routes to Counsellor team"),
        ("parent", RoleName.COUNSELLOR.value, RoleName.MENTOR.value, 5, "Parent observation routes to Counsellor team"),
        ("attendance", RoleName.MENTOR.value, RoleName.HOSTEL_WARDEN.value, 6, "Attendance drops route to Mentor with Warden visibility"),
        ("academic", RoleName.MENTOR.value, None, 7, "Academic slide routes to Mentor"),
        ("engagement", RoleName.MENTOR.value, None, 8, "Engagement drops route to Mentor"),
    ]
    for rg, tr, sr, prio, desc in routing_specs:
        db.add(
            RoutingRule(
                reason_group=rg,
                target_role=tr,
                secondary_role=sr,
                priority=prio,
                description=desc,
                is_active=True,
            )
        )

    db.add(SystemSetting(key="crisis_keywords", value_json={"keywords": DEFAULT_CRISIS_KEYWORDS}))
    db.add(SystemSetting(key="data_retention_months", value_json={"months": 12}))
    db.add(
        SystemSetting(
            key="feature_flags",
            value_json={
                "extended_rules": False,
                "parent_signal": False,
                "behaviour_rhythm": False,
                "text_sentiment": False,
                "baseline_deviation": False,
                "isolation_forest": False,
            },
        )
    )
    db.flush()

    # 4. Load S001..S040 from seed/students.csv + personas.json
    personas_data = json.loads((seed_dir / "personas.json").read_text(encoding="utf-8"))
    persona_by_id = {p["id"]: p for p in personas_data["personas"]}

    students_by_code: dict[str, Student] = {}
    used_names: set[str] = set()

    with (seed_dir / "students.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            code = row["student_id"].strip()
            name = row["name"].strip()
            used_names.add(name)
            mentor_user = staff_by_username.get(row["mentor"].strip(), staff_by_username["prof.rao"])
            consent = row["consent"].strip().lower() == "true"

            student_user: User | None = None
            if int(code[1:]) <= 15:
                student_user = User(
                    username=code.lower(),
                    email=f"{code.lower()}@student.careloop.edu.example",
                    full_name=name,
                    password_hash=pw_hash,
                    role_id=role_map[RoleName.STUDENT.value].id,
                    role=RoleName.STUDENT.value,
                    is_active=True,
                )
                db.add(student_user)
                db.flush()

            p_meta = persona_by_id.get(code)
            st = Student(
                student_code=code,
                name=name,
                department_id=dept_map[row["department"].strip()].id,
                year=int(row["year"]),
                hostel=row["hostel"].strip(),
                mentor_id=mentor_user.id,
                user_id=student_user.id if student_user else None,
                consent_active=consent,
                onboarding_completed=True,
                archetype=p_meta["archetype"] if p_meta else "cohort_seed",
            )
            db.add(st)
            db.flush()
            students_by_code[code] = st

            db.add(
                Consent(
                    student_id=st.id,
                    care_outreach_consent=consent,
                    parent_channel_opt_in=(code in ("S001", "S002", "S003")),
                    status="granted" if consent else "withdrawn",
                    reason="Onboarding seed consent",
                )
            )
            if code in ("S001", "S002", "S003"):
                db.add(
                    TrustedContact(
                        student_id=st.id,
                        name=f"Guardian of {name.split()[0]}",
                        relationship_label="Parent",
                        contact_hint=f"parent.{code.lower()}@family.example",
                    )
                )

    # 5. Load signals_w01_w10.csv for S001..S040
    with (seed_dir / "signals_w01_w10.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            code = row["student_id"].strip()
            st = students_by_code.get(code)
            if not st:
                continue
            sig_type = row["type"].strip()
            week_no = int(row["week_no"])
            val_raw = row["value"].strip()
            text_val = row["text_value"].strip() or None
            rep_code = row["reporter_student_id"].strip()

            if sig_type == "leave":
                db.add(
                    LeaveRecord(
                        student_id=st.id,
                        week_no=week_no,
                        reason="Approved medical leave",
                        approved=True,
                        approved_by="Dean of Academics",
                    )
                )
            elif sig_type == "friend":
                fc = FriendConcern(
                    student_id=st.id,
                    week_no=week_no,
                    reason_chip=text_val or "worried_about_friend",
                    note="Submitted in W1-W10 seed dataset",
                    is_serious=(text_val in ("giving_things_away", "talking_about_ending_life")),
                )
                db.add(fc)
                db.flush()
                rep_st = students_by_code.get(rep_code)
                if rep_st:
                    db.add(
                        FriendReporterIdentity(
                            concern_id=fc.id,
                            reporter_student_id=rep_st.id,
                            week_no=week_no,
                        )
                    )
            else:
                val = float(val_raw) if val_raw != "" else None
                db.add(
                    WeeklySignal(
                        student_id=st.id,
                        type=sig_type,
                        week_no=week_no,
                        value=val,
                        text_value=text_val,
                        source="seed_w01_w10",
                    )
                )
                if sig_type == "mood" and val is not None:
                    db.add(
                        Checkin(
                            student_id=st.id,
                            week_no=week_no,
                            mood=val,
                            chips=["Studies"] if val <= 2.5 else [],
                            text="Feeling stretched this week." if val <= 2.5 else "Doing alright.",
                            sentiment_score=-0.3 if val <= 2.5 else 0.35,
                        )
                    )

    # 6. Generate S041..S120 (80 additional seeded students -> 120 total)
    mentors = [staff_by_username["prof.rao"], staff_by_username["prof.devi"], staff_by_username["prof.khan"]]
    for idx in range(41, 121):
        code = f"S{idx:03d}"
        # Unique Indian name
        for _ in range(50):
            candidate = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            if candidate not in used_names:
                used_names.add(candidate)
                break
        dept_code = DEPT_CODES[(idx - 1) % len(DEPT_CODES)]
        hostel = HOSTELS[(idx - 1) % len(HOSTELS)]
        mentor = mentors[(idx - 1) % len(mentors)]

        # Archetype distribution: 80% stable, 12% mildly noisy, 8% mild dips
        roll = rng.random()
        if idx == 41:
            archetype = "incomplete_data"
        elif idx == 42:
            archetype = "dismissed_scenario"
        elif idx == 43:
            archetype = "active_intervention_scenario"
        elif idx == 44:
            archetype = "completed_intervention_scenario"
        elif roll < 0.80:
            archetype = "stable"
        elif roll < 0.92:
            archetype = "mildly_noisy"
        else:
            archetype = "mild_dip"

        st = Student(
            student_code=code,
            name=candidate,
            department_id=dept_map[dept_code].id,
            year=((idx - 1) % 4) + 1,
            hostel=hostel,
            mentor_id=mentor.id,
            consent_active=True,
            onboarding_completed=True,
            archetype=archetype,
        )
        db.add(st)
        db.flush()
        students_by_code[code] = st
        db.add(
            Consent(
                student_id=st.id,
                care_outreach_consent=True,
                parent_channel_opt_in=False,
                status="granted",
                reason="Cohort seed consent",
            )
        )

        base_logins = rng.randint(18, 28)
        base_assign = rng.uniform(82, 96)
        base_attend = rng.uniform(84, 96)
        base_mood = rng.choice([3.5, 4.0, 4.5])

        for w in range(1, 11):
            if archetype == "incomplete_data" and w in (7, 8, 9, 10):
                # Missing attendance & mood to demonstrate "unknown != negative"
                db.add(WeeklySignal(student_id=st.id, type="logins", week_no=w, value=base_logins, source="cohort_seed"))
                db.add(WeeklySignal(student_id=st.id, type="assignments", week_no=w, value=round(base_assign, 1), source="cohort_seed"))
                db.add(WeeklySignal(student_id=st.id, type="fee", week_no=w, value=0, text_value="ok", source="cohort_seed"))
                continue

            if archetype in ("mild_dip", "active_intervention_scenario", "completed_intervention_scenario") and w >= 7:
                login_w = max(5, int(base_logins * (0.52 if w >= 9 else 0.72)))
                assign_w = round(max(45.0, base_assign - (w - 6) * 8.5), 1)
                attend_w = round(max(58.0, base_attend - (w - 6) * 6.5), 1)
                mood_w = max(2.0, round(base_mood - (1.0 if w >= 9 else 0.5), 1))
                needed = True
            elif archetype == "dismissed_scenario" and w in (9, 10):
                login_w = max(8, int(base_logins * 0.55))
                assign_w = 55.0
                attend_w = 68.0
                mood_w = 3.5
                needed = False
            elif archetype == "mildly_noisy":
                login_w = max(10, base_logins + rng.randint(-4, 4))
                assign_w = round(min(100.0, max(65.0, base_assign + rng.uniform(-10, 5))), 1)
                attend_w = round(min(100.0, max(76.0, base_attend + rng.uniform(-7, 4))), 1)
                mood_w = base_mood
                needed = False
            else:
                login_w = max(12, base_logins + rng.randint(-2, 2))
                assign_w = round(min(100.0, max(75.0, base_assign + rng.uniform(-4, 3))), 1)
                attend_w = round(min(100.0, max(80.0, base_attend + rng.uniform(-3, 3))), 1)
                mood_w = base_mood
                needed = False

            db.add(WeeklySignal(student_id=st.id, type="logins", week_no=w, value=login_w, source="cohort_seed"))
            db.add(WeeklySignal(student_id=st.id, type="assignments", week_no=w, value=assign_w, source="cohort_seed"))
            db.add(WeeklySignal(student_id=st.id, type="attendance", week_no=w, value=attend_w, source="cohort_seed"))
            db.add(WeeklySignal(student_id=st.id, type="fee", week_no=w, value=0, text_value="ok", source="cohort_seed"))
            if rng.random() > 0.25:
                db.add(WeeklySignal(student_id=st.id, type="mood", week_no=w, value=mood_w, source="cohort_seed"))

            if w <= 10:
                _seed_lms_events_for_student(
                    db,
                    student_id=st.id,
                    week_no=w,
                    login_count=int(login_w),
                    assign_pct=float(assign_w),
                    rng=rng,
                    late_shift=(archetype == "mild_dip" and w >= 8),
                )

    # 7. Seed synthetic Evaluation Lab ground truth across W1..W12 for all 120 students
    for code, st in students_by_code.items():
        p_meta = persona_by_id.get(code)
        for w in range(1, 13):
            if code == "S001":
                needed = w >= 7
                conv_w = 12
            elif code == "S002":
                needed = w >= 10
                conv_w = 12
            elif code == "S003":
                needed = w >= 9
                conv_w = 12
            elif code == "S004":
                needed = False
                conv_w = None
            elif code == "S005":
                needed = w in (5, 6, 7)
                conv_w = 11
            elif code == "S006":
                needed = w >= 10
                conv_w = 12
            elif st.archetype in ("mild_dip", "active_intervention_scenario"):
                needed = w >= 8
                conv_w = 12
            else:
                needed = False
                conv_w = None
            db.add(
                EvalLabel(
                    student_id=st.id,
                    week_no=w,
                    needed_support=needed,
                    conventional_flag_week=conv_w,
                    archetype=p_meta["archetype"] if p_meta else (st.archetype or "stable"),
                )
            )

    # Also seed LMS events for S001..S040 for W1..W10
    for code in [f"S{i:03d}" for i in range(1, 41)]:
        st = students_by_code[code]
        sigs = db.scalars(select(WeeklySignal).where(WeeklySignal.student_id == st.id, WeeklySignal.week_no <= 10)).all()
        by_w: dict[int, dict[str, float]] = {}
        for s in sigs:
            if s.value is not None:
                by_w.setdefault(s.week_no, {})[s.type] = s.value
        for w, m in by_w.items():
            _seed_lms_events_for_student(
                db,
                student_id=st.id,
                week_no=w,
                login_count=int(m.get("logins", 15)),
                assign_pct=float(m.get("assignments", 85)),
                rng=rng,
                late_shift=(code in ("S001", "S002") and w >= 8),
            )

    db.flush()

    # 8. Seed Karthik Rao (S005) W6 closed-loop historical intervention (first_contact_hours=18, resolved -> Green by W8)
    karthik = students_by_code["S005"]
    run_w6 = run_detection_pipeline(db, week_no=6, trigger_source="seed_history", notify=False, student_ids=[karthik.id])
    k_flag = db.scalar(select(Flag).where(Flag.run_id == run_w6.id, Flag.student_id == karthik.id))
    if k_flag:
        k_flag.status = AlertStatus.RESOLVED.value
        k_flag.is_active = False
        k_case = db.scalar(select(Case).where(Case.flag_id == k_flag.id))
        if k_case:
            k_case.status = AlertStatus.RESOLVED.value
            k_case.first_contact_hours = 18.0
            k_case.first_contact_at = k_case.sla_started_at + timedelta(hours=18)
            k_case.acknowledged_at = k_case.sla_started_at + timedelta(hours=4)
            k_case.closed_at = k_case.sla_started_at + timedelta(days=10)
            k_int = Intervention(
                case_id=k_case.id,
                student_id=karthik.id,
                assigned_to_id=staff_by_username["prof.devi"].id,
                category=InterventionCategory.ACADEMIC_SUPPORT.value,
                action_plan="1-on-1 lab schedule catch-up plan & peer study group pairing.",
                status=InterventionStatus.COMPLETED.value,
                outcome_notes="Student contacted within 18 hours; engaged well and recovered by Week 8.",
            )
            db.add(k_int)
            db.flush()
            db.add(
                InterventionNote(
                    intervention_id=k_int.id,
                    author_id=staff_by_username["prof.devi"].id,
                    note="Initial check-in completed; student felt overwhelmed after missing 2 labs.",
                    is_counselling_restricted=False,
                )
            )
            db.add(
                Followup(
                    intervention_id=k_int.id,
                    due_at=k_case.sla_started_at + timedelta(days=7),
                    completed_at=k_case.sla_started_at + timedelta(days=8),
                    outcome=FollowupOutcome.SUPPORT_ACCEPTED.value,
                    notes="Attendance back to 85%+, assignments 82%.",
                    rescore_tier_before="urgent",
                    rescore_tier_after="green",
                    loop_closed=True,
                )
            )

    # 9. Run baseline W10 detection across all 120 students
    run_detection_pipeline(db, week_no=10, trigger_source="seed", notify=False)

    # 10. Seed demo scenarios for S042 (dismissed flag), S043 (active intervention), S044 (completed)
    s042 = students_by_code["S042"]
    f42 = db.scalar(select(Flag).where(Flag.student_id == s042.id, Flag.is_active.is_(True)))
    if f42:
        f42.status = AlertStatus.DISMISSED.value
        f42.is_active = False
        f42.dismissed_reason = "Verified family travel week; student met mentor and confirmed all is well."
        c42 = db.scalar(select(Case).where(Case.flag_id == f42.id))
        if c42:
            c42.status = AlertStatus.DISMISSED.value
            c42.closed_at = datetime.now(UTC)

    s043 = students_by_code["S043"]
    f43 = db.scalar(select(Flag).where(Flag.student_id == s043.id, Flag.is_active.is_(True)))
    if f43:
        f43.status = AlertStatus.INTERVENTION_CREATED.value
        c43 = db.scalar(select(Case).where(Case.flag_id == f43.id))
        if c43:
            c43.status = AlertStatus.INTERVENTION_CREATED.value
            c43.first_contact_hours = 14.5
            c43.first_contact_at = datetime.now(UTC) - timedelta(days=2)
            i43 = Intervention(
                case_id=c43.id,
                student_id=s043.id,
                assigned_to_id=c43.assigned_to_id or staff_by_username["prof.rao"].id,
                category=InterventionCategory.ACADEMIC_SUPPORT.value,
                action_plan="Weekly assignment check-in & office hours scheduling.",
                status=InterventionStatus.IN_PROGRESS.value,
                next_followup_at=datetime.now(UTC) + timedelta(days=4),
            )
            db.add(i43)
            db.flush()
            db.add(
                Followup(
                    intervention_id=i43.id,
                    due_at=datetime.now(UTC) + timedelta(days=4),
                    rescore_tier_before=f43.tier,
                )
            )

    s044 = students_by_code["S044"]
    f44 = db.scalar(select(Flag).where(Flag.student_id == s044.id, Flag.is_active.is_(True)))
    if f44:
        f44.status = AlertStatus.RESOLVED.value
        f44.is_active = False
        c44 = db.scalar(select(Case).where(Case.flag_id == f44.id))
        if c44:
            c44.status = AlertStatus.RESOLVED.value
            c44.first_contact_hours = 22.0
            c44.first_contact_at = datetime.now(UTC) - timedelta(days=9)
            c44.closed_at = datetime.now(UTC) - timedelta(days=1)
            i44 = Intervention(
                case_id=c44.id,
                student_id=s044.id,
                assigned_to_id=c44.assigned_to_id or staff_by_username["prof.devi"].id,
                category=InterventionCategory.GENERAL_SUPPORT.value,
                action_plan="Connected with peer tutoring and checked hostel adjustment.",
                status=InterventionStatus.COMPLETED.value,
                outcome_notes="Support accepted; student stabilized.",
            )
            db.add(i44)
            db.flush()
            db.add(
                Followup(
                    intervention_id=i44.id,
                    due_at=datetime.now(UTC) - timedelta(days=2),
                    completed_at=datetime.now(UTC) - timedelta(days=1),
                    outcome=FollowupOutcome.SUPPORT_ACCEPTED.value,
                    rescore_tier_before=f44.tier,
                    rescore_tier_after="green",
                    loop_closed=True,
                )
            )

    db.commit()
    return {"status": "seeded", "students": len(students_by_code), "baseline_week": 10}
