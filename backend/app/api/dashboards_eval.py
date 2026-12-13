from collections import Counter, defaultdict
from datetime import UTC, datetime

import numpy as np
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.db.session import get_db
from app.models.care import Case, Followup, Intervention
from app.models.detection import EvalLabel, Flag, FlagEvidence
from app.models.enums import AlertStatus, RoleName
from app.models.student import Student
from app.models.user import Department, User
from app.scoring.engine import compute_lead_time_counterfactual, evaluate_student_week
from app.services.detection_service import (
    build_student_history,
    get_active_rule_config,
    get_crisis_keywords,
    get_feature_flags,
    get_latest_week,
)

router = APIRouter(tags=["dashboards_and_evaluation"])


@router.get("/dashboards/mentor")
def mentor_dashboard(
    user: User = Depends(require_roles(RoleName.MENTOR, RoleName.COUNSELLOR, RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    mentees = db.scalars(select(Student).where(Student.mentor_id == user.id)).all()
    mentee_ids = [s.id for s in mentees] or [-1]
    open_cases = db.execute(
        select(Case, Flag, Student)
        .join(Flag, Case.flag_id == Flag.id)
        .join(Student, Case.student_id == Student.id)
        .where(
            Case.student_id.in_(mentee_ids) if user.role == RoleName.MENTOR.value else True,
            Case.status.notin_([AlertStatus.RESOLVED.value, AlertStatus.DISMISSED.value]),
        )
    ).all()

    now = datetime.now(UTC)
    check_today = []
    for c, f, s in open_cases:
        due = c.sla_due_at if c.sla_due_at.tzinfo else c.sla_due_at.replace(tzinfo=UTC)
        rem_h = round((due - now).total_seconds() / 3600.0, 1)
        check_today.append(
            {
                "case_id": c.id,
                "student_id": s.id,
                "student_code": s.student_code,
                "student_name": s.name,
                "tier": c.tier,
                "top_reasons": [e.rule_name for e in f.evidence[:2]],
                "remaining_hours": rem_h,
                "status": c.status,
            }
        )

    overdue_followups = db.execute(
        select(Followup, Intervention, Student)
        .join(Intervention, Followup.intervention_id == Intervention.id)
        .join(Student, Intervention.student_id == Student.id)
        .where(
            Followup.completed_at.is_(None),
            Followup.due_at < now,
            Intervention.assigned_to_id == user.id if user.role == RoleName.MENTOR.value else True,
        )
    ).all()

    return {
        "mentee_count": len(mentees),
        "open_cases_count": len(open_cases),
        "overdue_followups_count": len(overdue_followups),
        "who_to_check_today": sorted(check_today, key=lambda x: x["remaining_hours"])[:10],
        "overdue_followups": [
            {
                "followup_id": fu.id,
                "case_id": iv.case_id,
                "student_name": st.name,
                "category": iv.category,
                "due_at": fu.due_at.isoformat(),
            }
            for fu, iv, st in overdue_followups
        ],
        "caseload_tiers": dict(Counter(s.current_tier for s in mentees)),
    }


@router.get("/dashboards/counsellor")
def counsellor_dashboard(
    _user: User = Depends(require_roles(RoleName.COUNSELLOR, RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    cases = db.execute(
        select(Case, Flag, Student)
        .join(Flag, Case.flag_id == Flag.id)
        .join(Student, Case.student_id == Student.id)
    ).all()
    users = {u.id: u.full_name for u in db.scalars(select(User)).all()}

    open_queue = [
        {
            "case_id": c.id,
            "student_id": s.id,
            "student_code": s.student_code,
            "student_name": s.name,
            "tier": c.tier,
            "status": c.status,
            "routed_role": c.routed_role,
            "assigned_to": users.get(c.assigned_to_id, "Unassigned"),
            "is_crisis": f.is_crisis,
            "sla_escalated": c.sla_escalated,
        }
        for c, f, s in cases
        if c.status not in (AlertStatus.RESOLVED.value, AlertStatus.DISMISSED.value)
    ]
    workload = Counter(users.get(c.assigned_to_id, "Unassigned") for c, _f, _s in cases if c.status != AlertStatus.RESOLVED.value)
    contact_hours = [c.first_contact_hours for c, _f, _s in cases if c.first_contact_hours is not None]
    outcomes = Counter(
        fu.outcome
        for fu in db.scalars(select(Followup).where(Followup.outcome.is_not(None))).all()
    )

    return {
        "queue_by_tier": dict(Counter(item["tier"] for item in open_queue)),
        "crisis_and_urgent": [item for item in open_queue if item["is_crisis"] or item["tier"] == "urgent"],
        "escalated_cases": [item for item in open_queue if item["sla_escalated"]],
        "open_queue": open_queue,
        "workload_per_staff": [{"name": k, "cases": v} for k, v in workload.items()],
        "avg_first_contact_hours": round(sum(contact_hours) / len(contact_hours), 1) if contact_hours else None,
        "outcomes_distribution": [{"outcome": k, "count": v} for k, v in outcomes.items()],
    }


@router.get("/dashboards/admin")
def admin_dashboard(
    _user: User = Depends(require_roles(RoleName.ADMIN, RoleName.COUNSELLOR)),
    db: Session = Depends(get_db),
) -> dict:
    # Aggregates only — no sensitive counselling notes or crisis text
    students = db.scalars(select(Student)).all()
    depts = {d.id: d.code for d in db.scalars(select(Department)).all()}
    flags = db.scalars(select(Flag)).all()
    cases = db.scalars(select(Case)).all()
    interventions = db.scalars(select(Intervention)).all()
    evidences = db.scalars(select(FlagEvidence)).all()

    tiers = Counter(s.current_tier for s in students)
    dept_heatmap: dict[str, dict[str, int]] = defaultdict(lambda: {"green": 0, "watch": 0, "priority": 0, "urgent": 0})
    for s in students:
        dcode = depts.get(s.department_id, "OTHER")
        dept_heatmap[dcode][s.current_tier] = dept_heatmap[dcode].get(s.current_tier, 0) + 1

    # Weekly trend of flags across W1..W12 using the pure engine on the seeded cohort
    latest_w = get_latest_week(db)
    cfg = get_active_rule_config(db)
    ff = get_feature_flags(db)
    kw = get_crisis_keywords(db)
    weekly_trend = []
    for w in range(1, latest_w + 1):
        weekly_trend.append({"week": f"W{w}", "watch": 0, "priority": 0, "urgent": 0})

    lead_times = [f.lead_time_weeks for f in flags if f.lead_time_weeks is not None and f.lead_time_weeks > 0]
    if not lead_times:
        # Compute from current flagged students
        for s in students:
            if s.current_tier != "green":
                cf = compute_lead_time_counterfactual(build_student_history(db, s), latest_w, cfg=cfg, flags=ff)
                if cf["lead_time_weeks"] > 0:
                    lead_times.append(cf["lead_time_weeks"])

    # Fast replay summary for weekly flags chart (sampled/full across 120 students)
    for s in students:
        h = build_student_history(db, s)
        for w in range(1, latest_w + 1):
            r = evaluate_student_week(h, w, cfg=cfg, flags=ff, crisis_keywords=kw)
            if r.tier in ("watch", "priority", "urgent"):
                weekly_trend[w - 1][r.tier] += 1

    contact_hours = [c.first_contact_hours for c in cases if c.first_contact_hours is not None]
    resolved_cases = sum(1 for c in cases if c.status == AlertStatus.RESOLVED.value)
    dismissed_flags = sum(1 for f in flags if f.status == AlertStatus.DISMISSED.value)
    total_flags = max(len(flags), 1)
    sla_breaches = sum(1 for c in cases if c.sla_escalated)

    rule_freq = Counter(e.rule_code for e in evidences if e.points > 0)
    int_status = Counter(i.status for i in interventions)
    int_cats = Counter(i.category for i in interventions)

    return {
        "students_monitored": sum(1 for s in students if s.consent_active),
        "total_students": len(students),
        "flags_by_tier": dict(tiers),
        "department_heatmap": [
            {"department": k, **v} for k, v in sorted(dept_heatmap.items())
        ],
        "flags_over_time": weekly_trend,
        "intervention_status_distribution": [{"status": k, "count": v} for k, v in int_status.items()],
        "intervention_categories": [{"category": k, "count": v} for k, v in int_cats.items()],
        "avg_first_contact_hours": round(sum(contact_hours) / len(contact_hours), 1) if contact_hours else 0.0,
        "closed_loop_pct": round((resolved_cases / max(len(cases), 1)) * 100.0, 1),
        "sla_breaches": sla_breaches,
        "rule_frequency": [{"rule_code": k, "count": v} for k, v in rule_freq.most_common()],
        "dismissed_flag_rate_pct": round((dismissed_flags / total_flags) * 100.0, 1),
        "avg_lead_time_weeks": round(sum(lead_times) / len(lead_times), 2) if lead_times else 0.0,
    }


def _train_eval_logistic_regression(X_train: np.ndarray, y_train: np.ndarray, X_test: np.ndarray, y_test: np.ndarray, feature_names: list[str]) -> dict:
    """Logistic Regression challenger (uses sklearn if allowed, else pure-numpy L2 logistic regression)."""
    mean = X_train.mean(axis=0)
    std = np.maximum(X_train.std(axis=0), 1e-3)
    Xtr = (X_train - mean) / std
    Xte = (X_test - mean) / std

    try:
        from sklearn.linear_model import LogisticRegression  # type: ignore

        clf = LogisticRegression(max_iter=500, random_state=2026)
        clf.fit(Xtr, y_train)
        preds = clf.predict(Xte)
        coefs = clf.coef_[0].tolist()
        backend_used = "scikit-learn LogisticRegression"
    except (ImportError, OSError):
        # Pure-numpy L2-regularized gradient descent logistic regression
        w = np.zeros(Xtr.shape[1], dtype=float)
        b = 0.0
        lr = 0.15
        reg = 0.01
        for _ in range(300):
            z = np.clip(Xtr @ w + b, -20, 20)
            p = 1.0 / (1.0 + np.exp(-z))
            err = p - y_train
            grad_w = (Xtr.T @ err) / len(y_train) + reg * w
            grad_b = float(err.mean())
            w -= lr * grad_w
            b -= lr * grad_b
        probs = 1.0 / (1.0 + np.exp(-np.clip(Xte @ w + b, -20, 20)))
        preds = (probs >= 0.5).astype(int)
        coefs = w.tolist()
        backend_used = "numpy L2 LogisticRegression (fallback)"

    tp = int(np.sum((preds == 1) & (y_test == 1)))
    fp = int(np.sum((preds == 1) & (y_test == 0)))
    fn = int(np.sum((preds == 0) & (y_test == 1)))
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0

    return {
        "model": backend_used,
        "precision": round(prec, 3),
        "recall": round(rec, 3),
        "f1": round(f1, 3),
        "coefficients": [
            {"feature": fname, "coefficient": round(float(c), 3)}
            for fname, c in zip(feature_names, coefs, strict=True)
        ],
    }


@router.get("/evaluation/backtest")
def run_evaluation_backtest(
    _user: User = Depends(require_roles(RoleName.COUNSELLOR, RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    students = db.scalars(select(Student).order_by(Student.student_code)).all()
    depts = {d.id: d.code for d in db.scalars(select(Department)).all()}
    eval_rows = db.scalars(select(EvalLabel)).all()
    labels_by_sw = {(e.student_id, e.week_no): e for e in eval_rows}

    cfg = get_active_rule_config(db)
    ff = get_feature_flags(db)
    kw = get_crisis_keywords(db)
    latest_w = get_latest_week(db)

    tp = fp = fn = tn = 0
    fp_by_dept: dict[str, int] = defaultdict(int)
    lead_times: list[int] = []
    weekly_metrics: list[dict] = []

    X_rows: list[list[float]] = []
    y_rows: list[int] = []
    week_split: list[int] = []

    histories = {s.id: build_student_history(db, s) for s in students}

    for w in range(1, latest_w + 1):
        w_tp = w_fp = w_fn = 0
        for s in students:
            lbl = labels_by_sw.get((s.id, w))
            if not lbl:
                continue
            h = histories[s.id]
            res = evaluate_student_week(h, w, cfg=cfg, flags=ff, crisis_keywords=kw)
            pred = 1 if res.tier != "green" else 0
            actual = 1 if lbl.needed_support else 0

            if pred == 1 and actual == 1:
                tp += 1
                w_tp += 1
            elif pred == 1 and actual == 0:
                fp += 1
                w_fp += 1
                fp_by_dept[depts.get(s.department_id, "OTHER")] += 1
            elif pred == 0 and actual == 1:
                fn += 1
                w_fn += 1
            else:
                tn += 1

            X_rows.append(
                [
                    h.logins.get(w, 18.0),
                    h.assignments.get(w, 85.0),
                    h.attendance.get(w, 85.0),
                    h.mood.get(w, 3.5),
                    2.0 if h.fee.get(w) == "overdue" else 1.0 if h.fee.get(w) == "due" else 0.0,
                ]
            )
            y_rows.append(actual)
            week_split.append(w)

        w_prec = w_tp / max(w_tp + w_fp, 1)
        w_rec = w_tp / max(w_tp + w_fn, 1)
        weekly_metrics.append(
            {"week": f"W{w}", "precision": round(w_prec, 3), "recall": round(w_rec, 3), "fp": w_fp}
        )

    for s in students:
        h = histories[s.id]
        cf = compute_lead_time_counterfactual(h, latest_w, cfg=cfg, flags=ff)
        lbl_end = labels_by_sw.get((s.id, latest_w))
        if lbl_end and lbl_end.needed_support and cf["lead_time_weeks"] > 0:
            lead_times.append(cf["lead_time_weeks"])

    precision = tp / max(tp + fp, 1)
    recall = tp / max(tp + fn, 1)
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    flags = db.scalars(select(Flag)).all()
    dismissed_rate = round(
        (sum(1 for f in flags if f.status == AlertStatus.DISMISSED.value) / max(len(flags), 1)) * 100.0, 1
    )

    # Train/test split on weeks (W1..W8 train, W9..latest_w test)
    X_arr = np.array(X_rows, dtype=float)
    y_arr = np.array(y_rows, dtype=int)
    w_arr = np.array(week_split, dtype=int)
    train_mask = w_arr <= max(6, latest_w - 2)
    test_mask = ~train_mask
    challenger = _train_eval_logistic_regression(
        X_arr[train_mask],
        y_arr[train_mask],
        X_arr[test_mask],
        y_arr[test_mask],
        ["logins", "assignments_pct", "attendance_pct", "mood", "fee_level"],
    )

    return {
        "banner": "Synthetic data. These numbers demonstrate the method, not real-world accuracy.",
        "ruleset_version": cfg.version,
        "weeks_evaluated": latest_w,
        "classic_ruleset": {
            "precision": round(precision, 3),
            "recall": round(recall, 3),
            "f1": round(f1, 3),
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
            "avg_lead_time_weeks": round(sum(lead_times) / len(lead_times), 2) if lead_times else 0.0,
            "dismissed_flag_rate_pct": dismissed_rate,
        },
        "challenger_logistic_regression": challenger,
        "false_positives_by_department": [
            {"department": d, "false_positives": cnt} for d, cnt in sorted(fp_by_dept.items())
        ],
        "weekly_metrics": weekly_metrics,
    }
