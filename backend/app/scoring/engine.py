from typing import Any

import numpy as np

from app.scoring.baselines import compute_metric_baseline
from app.scoring.text_safety import detect_crisis_keywords, score_text_sentiment
from app.scoring.types import (
    DEFAULT_CRISIS_KEYWORDS,
    SERIOUS_FRIEND_CHIPS,
    EvidenceItem,
    FeatureFlags,
    RuleConfig,
    ScoringResult,
    StudentSignalHistory,
)

SOFT_GROUPS = {"peer", "parent", "rhythm", "anomaly"}


def score_to_tier(score: float, cfg: RuleConfig, *, is_crisis: bool = False) -> str:
    if is_crisis or score >= cfg.tier_urgent_min:
        return "urgent"
    if score >= cfg.tier_priority_min:
        return "priority"
    if score >= cfg.tier_watch_min:
        return "watch"
    return "green"


def _apply_diversity_and_soft_caps(
    tier: str,
    score: float,
    active_groups: list[str],
    evidence: list[EvidenceItem],
    is_crisis: bool,
) -> tuple[str, float, list[str]]:
    notes: list[str] = []
    if is_crisis:
        return "urgent", score, notes

    non_protective = [e for e in evidence if e.points > 0]
    all_soft = bool(non_protective) and all(e.is_soft for e in non_protective)

    # Soft signals alone cap at watch
    if all_soft and tier in ("priority", "urgent"):
        notes.append("Soft signals alone are capped at Monitoring suggested pending human context.")
        return "watch", min(score, 59.0), notes

    # Source diversity cap: Priority or Urgent requires >= 2 distinct active groups
    if tier in ("priority", "urgent") and len(set(active_groups)) < 2:
        notes.append("Source diversity guard: tier above Monitoring suggested requires >= 2 distinct signal groups.")
        return "watch", min(score, 59.0), notes

    return tier, score, notes


def evaluate_student_week(
    history: StudentSignalHistory,
    week_no: int,
    *,
    cfg: RuleConfig | None = None,
    flags: FeatureFlags | None = None,
    crisis_keywords: list[str] | None = None,
    isolation_anomaly_flag: bool = False,
    ignore_leave_guard: bool = False,
) -> ScoringResult:
    """Pure, deterministic scoring function with zero database access."""
    cfg = cfg or RuleConfig()
    flags = flags or FeatureFlags()
    kw_list = crisis_keywords if crisis_keywords is not None else DEFAULT_CRISIS_KEYWORDS

    data_considered: list[str] = []
    data_unavailable: list[str] = []

    baselines = {
        "logins": compute_metric_baseline(history.logins, week_no, "logins"),
        "assignments": compute_metric_baseline(history.assignments, week_no, "assignments"),
        "attendance": compute_metric_baseline(history.attendance, week_no, "attendance"),
        "marks": compute_metric_baseline(history.marks, week_no, "marks"),
        "mood": compute_metric_baseline(history.mood, week_no, "mood"),
    }

    if not history.consent_active:
        return ScoringResult(
            student_code=history.student_code,
            week_no=week_no,
            score=0.0,
            tier="green",
            ruleset_version=cfg.version,
            evidence=[],
            active_groups=[],
            data_considered=[],
            data_unavailable=["consent_withdrawn"],
            why_not_flagged="Care-outreach consent is withdrawn; scoring and outreach are paused.",
            is_crisis=False,
            crisis_matches=[],
            baselines=baselines,
        )

    evidence: list[EvidenceItem] = []
    suppressed_evidence: list[EvidenceItem] = []
    leave_active = (
        not ignore_leave_guard
        and ((week_no in history.approved_leave_weeks) or ((week_no - 1) in history.approved_leave_weeks))
    )

    # 1. R01 Disengagement (engagement)
    login_curr = history.logins.get(week_no)
    prior_logins = [history.logins[w] for w in range(max(1, week_no - 4), week_no) if w in history.logins]
    if login_curr is not None:
        data_considered.append("logins")
        if prior_logins:
            mean_4w = sum(prior_logins) / len(prior_logins)
            if mean_4w > 0:
                drop_pct = ((mean_4w - login_curr) / mean_4w) * 100.0
                pts = 0.0
                if drop_pct > cfg.r01_drop_severe_pct:
                    pts = cfg.r01_pts_severe
                elif drop_pct > cfg.r01_drop_mild_pct:
                    pts = cfg.r01_pts_mild
                if pts > 0:
                    item = EvidenceItem(
                        rule_code="R01",
                        rule_group="engagement",
                        rule_name="LMS disengagement",
                        points=pts,
                        evidence_text=f"Logins {login_curr:g} vs own 4-week average {mean_4w:.1f} (-{drop_pct:.0f}%)",
                    )
                    (suppressed_evidence if leave_active else evidence).append(item)
    else:
        data_unavailable.append("logins")

    # 2. R02 Assignment slide (academic)
    assign_curr = history.assignments.get(week_no)
    if assign_curr is not None:
        data_considered.append("assignments")
        pts = 0.0
        parts: list[str] = []
        if assign_curr < cfg.r02_assign_severe_lt:
            pts += cfg.r02_pts_severe
            parts.append(f"on-time submissions {assign_curr:g}% (< {cfg.r02_assign_severe_lt:g}%)")
        elif assign_curr < cfg.r02_assign_mild_lt:
            pts += cfg.r02_pts_mild
            parts.append(f"on-time submissions {assign_curr:g}% (< {cfg.r02_assign_mild_lt:g}%)")

        # 3 consecutive falling weeks: w-3 > w-2 > w-1 > w
        w_vals = [history.assignments.get(k) for k in (week_no - 3, week_no - 2, week_no - 1, week_no)]
        if all(v is not None for v in w_vals):
            v0, v1, v2, v3 = w_vals  # type: ignore[misc]
            if v3 < v2 < v1 < v0:  # type: ignore[operator]
                pts += cfg.r02_pts_falling3
                parts.append(f"3 consecutive falling weeks ({v0:g}% -> {v1:g}% -> {v2:g}% -> {v3:g}%)")

        if pts > 0:
            item = EvidenceItem(
                rule_code="R02",
                rule_group="academic",
                rule_name="Assignment slide",
                points=pts,
                evidence_text="Assignment " + "; ".join(parts),
            )
            (suppressed_evidence if leave_active else evidence).append(item)
    else:
        data_unavailable.append("assignments")

    # 3. R03 Attendance skipping (attendance)
    attend_curr = history.attendance.get(week_no)
    if attend_curr is not None:
        data_considered.append("attendance")
        pts = 0.0
        if attend_curr < cfg.r03_attend_severe_lt:
            pts = cfg.r03_pts_severe
        elif attend_curr < cfg.r03_attend_mild_lt:
            pts = cfg.r03_pts_mild
        if pts > 0:
            z_txt = (
                f" (z = {baselines['attendance'].z_score})"
                if baselines["attendance"].z_score is not None
                else ""
            )
            item = EvidenceItem(
                rule_code="R03",
                rule_group="attendance",
                rule_name="Attendance drop",
                points=pts,
                evidence_text=f"Attendance {attend_curr:g}%{z_txt}",
            )
            (suppressed_evidence if leave_active else evidence).append(item)
    else:
        data_unavailable.append("attendance")

    # 4. R04 Financial stress (finance)
    fee_curr = history.fee.get(week_no)
    if fee_curr is not None:
        data_considered.append("fee")
        if fee_curr == "overdue":
            evidence.append(
                EvidenceItem(
                    rule_code="R04",
                    rule_group="finance",
                    rule_name="Fee status overdue",
                    points=cfg.r04_pts_overdue,
                    evidence_text="Tuition/hostel fee status is marked overdue",
                )
            )
        elif fee_curr == "due":
            evidence.append(
                EvidenceItem(
                    rule_code="R04",
                    rule_group="finance",
                    rule_name="Fee payment due",
                    points=cfg.r04_pts_due,
                    evidence_text="Tuition/hostel fee payment is currently due",
                )
            )
    else:
        data_unavailable.append("fee")

    # 5. R05 Mood decline (mood)
    recent_moods = [
        (w, history.mood[w])
        for w in range(max(1, week_no - 4), week_no + 1)
        if w in history.mood
    ]
    baseline_moods = [
        history.mood[w]
        for w in range(max(1, week_no - 8), max(1, week_no - 4))
        if w in history.mood and w <= week_no - 5
    ]
    if recent_moods:
        data_considered.append("mood")
        latest_w, latest_mood = recent_moods[-1]
        if baseline_moods:
            base_mood_avg = sum(baseline_moods) / len(baseline_moods)
            mood_drop = base_mood_avg - latest_mood
            pts = 0.0
            if mood_drop >= cfg.r05_mood_drop_severe:
                pts = cfg.r05_pts_severe
            elif mood_drop >= cfg.r05_mood_drop_mild:
                pts = cfg.r05_pts_mild
            if pts > 0:
                evidence.append(
                    EvidenceItem(
                        rule_code="R05",
                        rule_group="mood",
                        rule_name="Check-in mood decline",
                        points=pts,
                        evidence_text=(
                            f"Latest mood {latest_mood:g} (week {latest_w}) vs baseline {base_mood_avg:.2f} "
                            f"(fell {mood_drop:.2f} points)"
                        ),
                    )
                )
    else:
        data_unavailable.append("mood_recent")

    # 6. R06 Check-in silence (silence)
    prior_mood_weeks = [w for w in history.mood if w < week_no - (cfg.r06_silence_weeks - 1)]
    recent_silence_window = [
        w for w in range(max(1, week_no - cfg.r06_silence_weeks + 1), week_no + 1) if w in history.mood
    ]
    if history.consent_active and prior_mood_weeks and not recent_silence_window:
        evidence.append(
            EvidenceItem(
                rule_code="R06",
                rule_group="silence",
                rule_name="Check-in silence",
                points=cfg.r06_pts,
                evidence_text=f"No check-in in the last {cfg.r06_silence_weeks} weeks after regular prior check-ins",
            )
        )

    # 7. R07 Peer concern (peer)
    recent_friends = [
        fr for fr in history.friend_reports if max(1, week_no - 2) <= fr.week_no <= week_no
    ]
    if recent_friends:
        data_considered.append("friend_reports")
        std_pts = 0.0
        serious_pts = 0.0
        reasons_txt: list[str] = []
        for fr in recent_friends:
            reasons_txt.append(f"{fr.reason_chip.replace('_', ' ')} (W{fr.week_no})")
            if fr.reason_chip in SERIOUS_FRIEND_CHIPS:
                serious_pts += cfg.r07_pts_serious
            else:
                std_pts += cfg.r07_pts_standard
        std_pts = min(std_pts, cfg.r07_cap_standard)
        total_r07 = min(std_pts + serious_pts, cfg.r07_cap_total)
        has_serious = serious_pts > 0
        evidence.append(
            EvidenceItem(
                rule_code="R07",
                rule_group="peer",
                rule_name="Peer concern reported",
                points=total_r07,
                evidence_text=f"{len(recent_friends)} anonymous peer concern(s): {', '.join(reasons_txt)}",
                is_soft=not has_serious,
            )
        )

    # Crisis keyword check across check-ins, friend notes, parent notes, staff notes up to week_no
    crisis_matches: list[str] = []
    for ci in history.checkins:
        if ci.week_no == week_no and ci.text:
            crisis_matches.extend(detect_crisis_keywords(ci.text, kw_list))
    for fr in history.friend_reports:
        if fr.week_no == week_no and fr.note:
            crisis_matches.extend(detect_crisis_keywords(fr.note, kw_list))
    for pc in history.parent_concerns:
        if pc.week_no == week_no and pc.note:
            crisis_matches.extend(detect_crisis_keywords(pc.note, kw_list))
    for w, st in history.staff_notes_texts:
        if w == week_no:
            crisis_matches.extend(detect_crisis_keywords(st, kw_list))
    crisis_matches = list(dict.fromkeys(crisis_matches))
    is_crisis = len(crisis_matches) > 0

    # Extended rules (only when feature-flagged ON)
    if flags.extended_rules or flags.parent_signal:
        verified_parents = [
            pc
            for pc in history.parent_concerns
            if pc.staff_verified and max(1, week_no - 2) <= pc.week_no <= week_no
        ]
        if verified_parents:
            data_considered.append("parent_concerns")
            p_pts = min(len(verified_parents) * 10.0, 20.0)
            evidence.append(
                EvidenceItem(
                    rule_code="R09",
                    rule_group="parent",
                    rule_name="Guardian concern (staff-verified)",
                    points=p_pts,
                    evidence_text=f"Staff-verified parent/guardian observation ({', '.join(verified_parents[-1].chips[:3])})",
                    is_soft=True,
                )
            )

    if flags.extended_rules or flags.behaviour_rhythm:
        rm_curr = history.rhythm_metrics.get(week_no)
        rm_prev = history.rhythm_metrics.get(week_no - 1)
        if rm_curr and rm_prev:
            data_considered.append("lms_rhythm")
            # Compare against student's own early weeks
            early = [history.rhythm_metrics[w] for w in sorted(history.rhythm_metrics) if w < week_no - 1][:4]
            if early:
                avg_late = sum(r.late_night_ratio or 0.0 for r in early) / len(early)
                avg_idle = sum(r.max_idle_hours or 0.0 for r in early) / len(early)
                curr_shifted = (
                    ((rm_curr.late_night_ratio or 0.0) > max(0.35, avg_late * 2.2))
                    or ((rm_curr.max_idle_hours or 0.0) > max(48.0, avg_idle * 1.8))
                    or ((rm_curr.rhythm_js_distance or 0.0) >= 0.42)
                )
                prev_shifted = (
                    ((rm_prev.late_night_ratio or 0.0) > max(0.35, avg_late * 2.2))
                    or ((rm_prev.max_idle_hours or 0.0) > max(48.0, avg_idle * 1.8))
                    or ((rm_prev.rhythm_js_distance or 0.0) >= 0.42)
                )
                if curr_shifted and prev_shifted:
                    pts = 14.0 if (rm_curr.struggle_minutes or 0.0) > 120.0 else 8.0
                    evidence.append(
                        EvidenceItem(
                            rule_code="R10",
                            rule_group="rhythm",
                            rule_name="LMS behaviour rhythm shift",
                            points=pts,
                            evidence_text=(
                                f"2-week portal rhythm shift (late-night share {((rm_curr.late_night_ratio or 0)*100):.0f}%, "
                                f"max idle {rm_curr.max_idle_hours or 0:.0f}h, JS dist {rm_curr.rhythm_js_distance or 0:.2f})"
                            ),
                            is_soft=True,
                        )
                    )

    if flags.extended_rules or flags.text_sentiment:
        recent_texts = [
            ci for ci in history.checkins if max(1, week_no - 3) <= ci.week_no <= week_no and ci.text
        ]
        neg_scores = [s for ci in recent_texts if (s := score_text_sentiment(ci.text)) is not None and s <= -0.35]
        if len(neg_scores) >= 2:
            pts = 12.0 if min(neg_scores) <= -0.6 else 8.0
            evidence.append(
                EvidenceItem(
                    rule_code="R11",
                    rule_group="mood",
                    rule_name="Sustained distress language in check-ins",
                    points=pts,
                    evidence_text=f"Sustained negative sentiment across {len(neg_scores)} recent check-ins",
                    is_soft=True,
                )
            )

    if flags.extended_rules or flags.baseline_deviation:
        # Only fires where classic thresholds R01..R03 have not yet fired
        classic_fired_codes = {e.rule_code for e in evidence}
        dev_metrics: list[str] = []
        for metric_key, rule_code in (("logins", "R01"), ("assignments", "R02"), ("attendance", "R03"), ("marks", "R02M")):
            if rule_code in classic_fired_codes:
                continue
            ind = baselines.get(metric_key)
            if ind and ((ind.z_score is not None and ind.z_score <= -2.0 and ind.consecutive_below >= 2) or ind.cusum_neg >= 3.0):
                dev_metrics.append(metric_key)
        if len(dev_metrics) >= 2:
            pts = 16.0 if len(dev_metrics) >= 3 else 10.0
            evidence.append(
                EvidenceItem(
                    rule_code="R12",
                    rule_group="baseline",
                    rule_name="Personal baseline deviation (CUSUM/z-score)",
                    points=pts,
                    evidence_text=f"Sustained personal deviation on {', '.join(dev_metrics)} before static thresholds",
                )
            )

    # R08 Compounding across active groups (before R13)
    active_groups = sorted({e.rule_group for e in evidence if e.points > 0})
    subtotal = sum(e.points for e in evidence)

    if (flags.extended_rules or flags.isolation_forest) and isolation_anomaly_flag and len(active_groups) >= 2:
        evidence.append(
            EvidenceItem(
                rule_code="R13",
                rule_group="anomaly",
                rule_name="Multi-feature anomaly corroboration",
                points=6.0,
                evidence_text="Isolation Forest >= 97th percentile corroborating active pattern",
                is_soft=True,
            )
        )
        subtotal += 6.0
        active_groups = sorted({e.rule_group for e in evidence if e.points > 0})

    if len(active_groups) >= cfg.r08_min_groups:
        bonus = round(subtotal * (cfg.r08_multiplier - 1.0), 2)
        evidence.append(
            EvidenceItem(
                rule_code="R08",
                rule_group="compounding",
                rule_name="Multi-signal compounding",
                points=bonus,
                evidence_text=f"{len(active_groups)} distinct signal groups active ({', '.join(active_groups)}); applied {cfg.r08_multiplier}x multiplier",
            )
        )
        subtotal = round(subtotal * cfg.r08_multiplier, 2)

    # Protective factor: mentor contact logged in last 7 days (current week)
    if week_no in history.mentor_contact_weeks:
        evidence.append(
            EvidenceItem(
                rule_code="PROT",
                rule_group="protective",
                rule_name="Recent mentor contact",
                points=cfg.protective_mentor_pts,
                evidence_text="Supportive mentor contact logged within last 7 days (-10 pts)",
            )
        )
        subtotal = max(0.0, subtotal + cfg.protective_mentor_pts)

    score = round(subtotal, 2)
    tier = score_to_tier(score, cfg, is_crisis=is_crisis)
    tier, score, cap_notes = _apply_diversity_and_soft_caps(tier, score, active_groups, evidence, is_crisis)

    why_not_parts: list[str] = list(cap_notes)
    raw_without_guard: float | None = None
    tier_without_guard: str | None = None

    if leave_active and suppressed_evidence:
        un_res = evaluate_student_week(
            history,
            week_no,
            cfg=cfg,
            flags=flags,
            crisis_keywords=kw_list,
            isolation_anomaly_flag=isolation_anomaly_flag,
            ignore_leave_guard=True,
        )
        raw_without_guard = un_res.score
        tier_without_guard = un_res.tier
        sup_codes = ", ".join(s.rule_code for s in suppressed_evidence)
        why_not_parts.append(
            f"Approved leave active in week {week_no} (or prior week): suppressed {sup_codes}. "
            f"Without this guard, score would be {un_res.score:.1f} ({un_res.tier})."
        )
    elif tier == "green":
        if not evidence:
            why_not_parts.append("All observed signals remain within personal baseline and thresholds.")
        else:
            why_not_parts.append(f"Composite score {score:.1f} is below the Monitoring threshold ({cfg.tier_watch_min:g}).")

    return ScoringResult(
        student_code=history.student_code,
        week_no=week_no,
        score=score,
        tier=tier,
        ruleset_version=cfg.version,
        evidence=evidence,
        active_groups=active_groups,
        data_considered=data_considered,
        data_unavailable=data_unavailable,
        why_not_flagged=" ".join(why_not_parts) if why_not_parts else None,
        is_crisis=is_crisis,
        crisis_matches=crisis_matches,
        baselines=baselines,
        raw_score_without_guard=raw_without_guard,
        tier_without_guard=tier_without_guard,
    )


def compute_lead_time_counterfactual(
    history: StudentSignalHistory,
    current_week: int,
    *,
    cfg: RuleConfig | None = None,
    flags: FeatureFlags | None = None,
) -> dict[str, Any]:
    """Replay weeks 1..current_week to compute CareLoop first-flag week vs conventional detection."""
    cfg = cfg or RuleConfig()
    flags = flags or FeatureFlags()

    timeline: list[dict[str, Any]] = []
    first_careloop_week: int | None = None
    conventional_week: int | None = None

    for w in range(1, current_week + 1):
        res = evaluate_student_week(history, w, cfg=cfg, flags=flags)
        timeline.append({"week_no": w, "score": res.score, "tier": res.tier})
        if first_careloop_week is None and res.tier != "green":
            first_careloop_week = w

        # Conventional threshold: end-of-term severe academic failure / attendance detention (< 40% attendance or <= 5% assignments)
        a_val = history.assignments.get(w)
        att_val = history.attendance.get(w)
        if conventional_week is None and ((a_val is not None and a_val <= 5) or (att_val is not None and att_val < 40)):
            conventional_week = w

    if first_careloop_week is not None and conventional_week is None:
        # Academic-only conventional systems typically catch hidden or gradual cases at end-of-term review (W12)
        conventional_week = max(current_week, 12)

    lead_time = (
        max(0, conventional_week - first_careloop_week)
        if (first_careloop_week is not None and conventional_week is not None)
        else 0
    )

    summary = (
        f"Conventional detection: Week {conventional_week}. CareLoop first flagged: Week {first_careloop_week}. "
        f"Lead time gained: {lead_time} week(s)."
        if first_careloop_week is not None
        else "Not flagged across evaluated weeks."
    )

    return {
        "first_flagged_week": first_careloop_week,
        "conventional_week": conventional_week,
        "lead_time_weeks": lead_time,
        "summary": summary,
        "timeline": timeline,
    }


def compute_isolation_forest_anomalies(
    feature_rows: list[tuple[str, list[float]]],
    percentile: float = 97.0,
) -> set[str]:
    """Run Isolation Forest on cohort feature matrix, with pure-numpy robust fallback if sklearn DLL is blocked."""
    if len(feature_rows) < 10:
        return set()

    codes = [r[0] for r in feature_rows]
    matrix = np.array([r[1] for r in feature_rows], dtype=float)
    # Replace NaNs with column medians
    col_medians = np.nanmedian(matrix, axis=0)
    inds = np.where(np.isnan(matrix))
    matrix[inds] = np.take(col_medians, inds[1])

    try:
        from sklearn.ensemble import IsolationForest  # type: ignore

        clf = IsolationForest(n_estimators=100, random_state=2026, contamination="auto")
        clf.fit(matrix)
        anomaly_scores = -clf.score_samples(matrix)
    except (ImportError, OSError):
        # Deterministic pure-numpy random-split isolation depth fallback (seeded 2026)
        rng = np.random.default_rng(2026)
        n_samples, n_features = matrix.shape
        depths = np.zeros(n_samples, dtype=float)
        n_trees = 64
        for _ in range(n_trees):
            # Random projection + split depth proxy via standardized distance across random subspaces
            feat_idx = rng.integers(0, n_features, size=max(2, n_features // 2))
            sub = matrix[:, feat_idx]
            med = np.median(sub, axis=0)
            mad = np.maximum(np.median(np.abs(sub - med), axis=0), 1e-3)
            depths += np.mean(np.abs(sub - med) / mad, axis=1)
        anomaly_scores = depths / n_trees

    threshold = float(np.percentile(anomaly_scores, percentile))
    return {code for code, s in zip(codes, anomaly_scores, strict=True) if s >= threshold}
