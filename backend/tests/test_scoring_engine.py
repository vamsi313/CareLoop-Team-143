import json
from pathlib import Path

from app.scoring.engine import (
    compute_isolation_forest_anomalies,
    compute_lead_time_counterfactual,
    evaluate_student_week,
)
from app.scoring.text_safety import detect_crisis_keywords, score_text_sentiment
from app.scoring.types import (
    CheckinInput,
    FeatureFlags,
    FriendReportInput,
    ParentConcernInput,
    RhythmMetrics,
    StudentSignalHistory,
)

SEED_DIR = Path(__file__).resolve().parents[2] / "seed"


def _load_persona_history(student_code: str) -> StudentSignalHistory:
    data = json.loads((SEED_DIR / "personas.json").read_text(encoding="utf-8"))
    p = next(item for item in data["personas"] if item["id"] == student_code)
    hist = StudentSignalHistory(student_code=p["id"], consent_active=True)
    for idx in range(12):
        w = idx + 1
        hist.logins[w] = float(p["logins"][idx])
        hist.assignments[w] = float(p["assign_ontime"][idx])
        hist.attendance[w] = float(p["attend"][idx])
        hist.fee[w] = str(p["fee"][idx])
        if p["mood"][idx] is not None:
            hist.mood[w] = float(p["mood"][idx])
    for fr in p.get("friend_reports", []):
        hist.friend_reports.append(FriendReportInput(week_no=fr["week"], reason_chip=fr["reason"]))
    for lw in p.get("approved_leave_weeks", []):
        hist.approved_leave_weeks.add(int(lw))
    return hist


def test_acceptance_arjun_s001():
    hist = _load_persona_history("S001")
    w6 = evaluate_student_week(hist, 6)
    w7 = evaluate_student_week(hist, 7)
    assert w6.tier == "green"
    assert w7.tier == "watch"
    for w in range(8, 13):
        res = evaluate_student_week(hist, w)
        assert res.tier == "urgent", f"Expected urgent at W{w}, got {res.tier} ({res.score})"

    cf = compute_lead_time_counterfactual(hist, 12)
    assert cf["first_flagged_week"] == 7
    assert cf["conventional_week"] == 12
    assert cf["lead_time_weeks"] == 5


def test_acceptance_meera_s002():
    hist = _load_persona_history("S002")
    for w in range(1, 10):
        assert evaluate_student_week(hist, w).tier == "green"
    assert evaluate_student_week(hist, 10).tier == "watch"
    assert evaluate_student_week(hist, 11).tier == "watch"
    assert evaluate_student_week(hist, 12).tier == "urgent"


def test_acceptance_rahul_s003():
    hist = _load_persona_history("S003")
    w9 = evaluate_student_week(hist, 9)
    w12 = evaluate_student_week(hist, 12)
    assert any(e.rule_code == "R04" for e in w9.evidence)
    assert w9.tier == "watch"
    assert w12.tier == "priority"


def test_acceptance_sneha_s004_leave_guard_and_counterfactual():
    hist = _load_persona_history("S004")
    w8 = evaluate_student_week(hist, 8)
    w9 = evaluate_student_week(hist, 9)
    assert w8.tier == "green"
    assert w9.tier == "green"
    assert w8.why_not_flagged and "Approved leave" in w8.why_not_flagged
    assert w9.why_not_flagged and "Approved leave" in w9.why_not_flagged

    # Proof that without the approved-leave guard, Sneha reaches Priority at W9
    w9_unguarded = evaluate_student_week(hist, 9, ignore_leave_guard=True)
    assert w9_unguarded.tier == "priority"
    assert w9.tier_without_guard == "priority"


def test_acceptance_karthik_s005():
    hist = _load_persona_history("S005")
    assert evaluate_student_week(hist, 5).tier == "watch"
    assert evaluate_student_week(hist, 6).tier == "urgent"
    assert evaluate_student_week(hist, 7).tier == "priority"
    for w in range(8, 13):
        assert evaluate_student_week(hist, w).tier == "green"


def test_acceptance_ananya_s006():
    hist = _load_persona_history("S006")
    assert evaluate_student_week(hist, 11).tier == "watch"
    assert evaluate_student_week(hist, 12).tier == "watch"


def test_missing_data_never_penalized_and_diversity_cap():
    hist = StudentSignalHistory(student_code="S999", consent_active=True)
    # Single group only (attendance < 60 = 18 pts, no other signals): cannot exceed green/watch
    hist.attendance[1] = 50.0
    res = evaluate_student_week(hist, 1)
    assert res.tier == "green"
    assert "logins" in res.data_unavailable

    # Single group severe? Even if a single group reached >=60 (impossible except multi-friend soft), diversity guard caps at watch
    hist.friend_reports = [
        FriendReportInput(week_no=1, reason_chip="giving_things_away"),
        FriendReportInput(week_no=1, reason_chip="talking_about_ending_life"),
    ]
    res2 = evaluate_student_week(hist, 1)
    assert res2.score <= 59.0
    assert res2.tier == "watch"


def test_protective_mentor_contact_reduces_score():
    hist = _load_persona_history("S003")
    before = evaluate_student_week(hist, 12)
    hist.mentor_contact_weeks.add(12)
    after = evaluate_student_week(hist, 12)
    assert after.score < before.score


def test_crisis_keywords_and_sentiment():
    matches = detect_crisis_keywords("I just feel like I want to die lately")
    assert "want to die" in matches
    te_matches = detect_crisis_keywords("Sometimes chanipovali anipistundi")
    assert "chanipovali" in te_matches
    neg = score_text_sentiment("I am completely overwhelmed, hopeless, and exhausted")
    assert neg is not None and neg < -0.35

    hist = StudentSignalHistory(student_code="S888", consent_active=True)
    hist.checkins.append(CheckinInput(week_no=1, mood=1.0, text="test crisis phrase"))
    res = evaluate_student_week(hist, 1)
    assert res.is_crisis is True
    assert res.tier == "urgent"


def test_extended_rules_behind_feature_flags():
    hist = _load_persona_history("S002")
    hist.parent_concerns.append(
        ParentConcernInput(week_no=11, chips=["mood_seems_low"], staff_verified=True)
    )
    hist.checkins.extend(
        [
            CheckinInput(week_no=9, mood=2.5, text="Feeling overwhelmed and isolated"),
            CheckinInput(week_no=10, mood=2.0, text="Exhausted and hopeless about everything"),
        ]
    )
    hist.rhythm_metrics[10] = RhythmMetrics(week_no=10, late_night_ratio=0.5, max_idle_hours=60.0, struggle_minutes=150.0, rhythm_js_distance=0.5)
    hist.rhythm_metrics[11] = RhythmMetrics(week_no=11, late_night_ratio=0.55, max_idle_hours=64.0, struggle_minutes=160.0, rhythm_js_distance=0.52)

    classic_res = evaluate_student_week(hist, 11, flags=FeatureFlags())
    ext_res = evaluate_student_week(hist, 11, flags=FeatureFlags(extended_rules=True))
    assert not any(e.rule_code in ("R09", "R10", "R11") for e in classic_res.evidence)
    assert any(e.rule_code == "R09" for e in ext_res.evidence)
    assert any(e.rule_code == "R11" for e in ext_res.evidence)

    anomalies = compute_isolation_forest_anomalies(
        [(f"S{i:03d}", [20.0, 90.0, 90.0, 4.0]) for i in range(40)] + [("S999", [1.0, 5.0, 20.0, 1.0])],
        percentile=97.0,
    )
    assert "S999" in anomalies
