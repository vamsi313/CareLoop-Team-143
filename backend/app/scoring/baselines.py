import math
from collections.abc import Iterable

from app.scoring.types import BaselineIndicator, RhythmMetrics


def compute_metric_baseline(
    series: dict[int, float],
    week_no: int,
    metric_name: str,
    window: int = 4,
    alpha: float = 0.35,
    cusum_k: float = 0.5,
) -> BaselineIndicator:
    """Compute personal rolling mean/std, EWMA, z-score, and downward CUSUM."""
    current = series.get(week_no)
    prior_weeks = sorted(w for w in series if w < week_no)
    recent_prior = prior_weeks[-window:] if prior_weeks else []

    if not recent_prior:
        return BaselineIndicator(
            metric=metric_name,
            current=current,
            baseline_mean=None,
            baseline_std=None,
            ewma=current,
            z_score=None,
            cusum_neg=0.0,
            consecutive_below=0,
        )

    # Personal baseline uses all prior up to week_no-1 for std stability if window has low variance,
    # while reporting the 4-week rolling mean for crisp human-readable comparison.
    window_vals = [series[w] for w in recent_prior]
    mean_4w = sum(window_vals) / len(window_vals)

    all_prior_vals = [series[w] for w in prior_weeks]
    all_mean = sum(all_prior_vals) / len(all_prior_vals)
    var = sum((x - all_mean) ** 2 for x in all_prior_vals) / max(len(all_prior_vals), 1)
    std = max(math.sqrt(var), 1e-3)

    # EWMA across observed weeks up to week_no
    ewma_val: float | None = None
    for w in sorted(w for w in series if w <= week_no):
        val = series[w]
        ewma_val = val if ewma_val is None else alpha * val + (1.0 - alpha) * ewma_val

    z_score: float | None = None
    if current is not None:
        # Use floor on std relative to mean so flat baseline doesn't explode z-scores on tiny noise
        effective_std = max(std, abs(mean_4w) * 0.05, 1.0)
        z_score = round((current - mean_4w) / effective_std, 2)

    # Downward CUSUM over observed weeks up to week_no
    cusum_neg = 0.0
    ref_mean = sum(all_prior_vals[: min(4, len(all_prior_vals))]) / min(4, len(all_prior_vals))
    ref_std = max(std, abs(ref_mean) * 0.05, 1.0)
    for w in sorted(w for w in series if w <= week_no):
        z_t = (series[w] - ref_mean) / ref_std
        cusum_neg = max(0.0, cusum_neg - z_t - cusum_k)

    # Consecutive weeks below personal 4-week rolling baseline
    consec = 0
    for w in reversed(sorted(w for w in series if w <= week_no)):
        prev = [series[pw] for pw in prior_weeks if pw < w][-window:]
        if not prev:
            break
        p_mean = sum(prev) / len(prev)
        if series[w] < p_mean * 0.95:
            consec += 1
        else:
            break

    return BaselineIndicator(
        metric=metric_name,
        current=current,
        baseline_mean=round(mean_4w, 2),
        baseline_std=round(std, 2),
        ewma=round(ewma_val, 2) if ewma_val is not None else None,
        z_score=z_score,
        cusum_neg=round(cusum_neg, 2),
        consecutive_below=consec,
    )


def jensen_shannon_distance(p: Iterable[float], q: Iterable[float]) -> float:
    """Compute bounded [0, 1] Jensen-Shannon distance between two distributions."""
    p_list = [max(float(x), 0.0) for x in p]
    q_list = [max(float(x), 0.0) for x in q]
    sp = sum(p_list)
    sq = sum(q_list)
    if sp <= 0 or sq <= 0:
        return 0.0
    p_norm = [x / sp for x in p_list]
    q_norm = [x / sq for x in q_list]
    m = [0.5 * (pi + qi) for pi, qi in zip(p_norm, q_norm, strict=True)]

    def _kl(a: list[float], b: list[float]) -> float:
        total = 0.0
        for ai, bi in zip(a, b, strict=True):
            if ai > 1e-12 and bi > 1e-12:
                total += ai * math.log2(ai / bi)
        return total

    js_div = 0.5 * _kl(p_norm, m) + 0.5 * _kl(q_norm, m)
    return round(math.sqrt(max(0.0, min(1.0, js_div))), 4)


def compute_rhythm_metrics_from_events(
    events_by_week: dict[int, list[dict]],
) -> dict[int, RhythmMetrics]:
    """Derive non-biometric LMS behaviour rhythm metrics per week from timestamps only."""
    weeks = sorted(events_by_week.keys())
    if not weeks:
        return {}

    # Baseline distribution across 4 time-of-day buckets (0-6, 6-12, 12-18, 18-24) from early weeks
    baseline_hist = [1.0, 1.0, 1.0, 1.0]
    for w in weeks[:4]:
        for ev in events_by_week.get(w, []):
            hour = int(ev["hour"])
            baseline_hist[min(3, hour // 6)] += 1.0

    results: dict[int, RhythmMetrics] = {}
    for w in weeks:
        evs = sorted(events_by_week.get(w, []), key=lambda e: e["timestamp"])
        if not evs:
            continue
        late_count = sum(1 for e in evs if 0 <= int(e["hour"]) < 5)
        late_ratio = round(late_count / len(evs), 3)

        max_idle = 0.0
        for prev, curr in zip(evs, evs[1:], strict=False):
            gap_h = (curr["timestamp"] - prev["timestamp"]).total_seconds() / 3600.0
            if gap_h > max_idle:
                max_idle = gap_h

        # Struggle-time: minutes spent on assignment_view when no assignment_submit in that week
        has_submit = any(e["event_type"] == "assignment_submit" for e in evs)
        assign_view_mins = sum(
            float(e.get("duration_minutes", 0))
            for e in evs
            if e["event_type"] == "assignment_view"
        )
        struggle_mins = assign_view_mins if not has_submit else max(0.0, assign_view_mins - 60.0)

        week_hist = [0.5, 0.5, 0.5, 0.5]
        for e in evs:
            week_hist[min(3, int(e["hour"]) // 6)] += 1.0
        js_dist = jensen_shannon_distance(week_hist, baseline_hist)

        results[w] = RhythmMetrics(
            week_no=w,
            late_night_ratio=late_ratio,
            max_idle_hours=round(max_idle, 1),
            struggle_minutes=round(struggle_mins, 1),
            rhythm_js_distance=js_dist,
        )
    return results
