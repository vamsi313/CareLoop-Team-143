from dataclasses import dataclass, field

DEFAULT_CRISIS_KEYWORDS: list[str] = [
    "end my life",
    "kill myself",
    "want to die",
    "no reason to live",
    "better off dead",
    "hurt myself",
    "self harm",
    "suicide",
    "chanipovali",
    "brathakalani ledu",
    "mar jana chahta",
    "marne ka man",
    "jeena nahi",
    "test crisis phrase",
]

SERIOUS_FRIEND_CHIPS: set[str] = {
    "giving_things_away",
    "talking_about_ending_life",
    "self_harm_concern",
    "crisis_concern",
    "severe_distress",
}


@dataclass(frozen=True)
class FeatureFlags:
    extended_rules: bool = False
    parent_signal: bool = False
    behaviour_rhythm: bool = False
    text_sentiment: bool = False
    baseline_deviation: bool = False
    isolation_forest: bool = False


@dataclass(frozen=True)
class RuleConfig:
    version: str = "classic-v1"
    r01_drop_mild_pct: float = 40.0
    r01_drop_severe_pct: float = 65.0
    r01_pts_mild: float = 15.0
    r01_pts_severe: float = 25.0

    r02_assign_mild_lt: float = 60.0
    r02_assign_severe_lt: float = 30.0
    r02_pts_mild: float = 12.0
    r02_pts_severe: float = 20.0
    r02_pts_falling3: float = 8.0

    r03_attend_mild_lt: float = 75.0
    r03_attend_severe_lt: float = 60.0
    r03_pts_mild: float = 10.0
    r03_pts_severe: float = 18.0

    r04_pts_due: float = 6.0
    r04_pts_overdue: float = 18.0

    r05_mood_drop_mild: float = 1.0
    r05_mood_drop_severe: float = 2.0
    r05_pts_mild: float = 18.0
    r05_pts_severe: float = 24.0

    r06_silence_weeks: int = 2
    r06_pts: float = 15.0

    r07_pts_standard: float = 12.0
    r07_cap_standard: float = 24.0
    r07_pts_serious: float = 20.0
    r07_cap_total: float = 32.0

    r08_min_groups: int = 3
    r08_multiplier: float = 1.25

    protective_mentor_pts: float = -10.0

    tier_watch_min: float = 30.0
    tier_priority_min: float = 60.0
    tier_urgent_min: float = 80.0


@dataclass
class FriendReportInput:
    week_no: int
    reason_chip: str
    note: str | None = None


@dataclass
class ParentConcernInput:
    week_no: int
    chips: list[str]
    staff_verified: bool
    note: str | None = None


@dataclass
class CheckinInput:
    week_no: int
    mood: float
    text: str | None = None
    chips: list[str] = field(default_factory=list)


@dataclass
class RhythmMetrics:
    week_no: int
    late_night_ratio: float | None = None
    max_idle_hours: float | None = None
    struggle_minutes: float | None = None
    rhythm_js_distance: float | None = None


@dataclass
class StudentSignalHistory:
    student_code: str
    consent_active: bool = True
    logins: dict[int, float] = field(default_factory=dict)
    assignments: dict[int, float] = field(default_factory=dict)
    attendance: dict[int, float] = field(default_factory=dict)
    marks: dict[int, float] = field(default_factory=dict)
    fee: dict[int, str] = field(default_factory=dict)  # "ok" | "due" | "overdue"
    mood: dict[int, float] = field(default_factory=dict)
    checkins: list[CheckinInput] = field(default_factory=list)
    friend_reports: list[FriendReportInput] = field(default_factory=list)
    parent_concerns: list[ParentConcernInput] = field(default_factory=list)
    staff_notes_texts: list[tuple[int, str]] = field(default_factory=list)
    approved_leave_weeks: set[int] = field(default_factory=set)
    mentor_contact_weeks: set[int] = field(default_factory=set)
    rhythm_metrics: dict[int, RhythmMetrics] = field(default_factory=dict)


@dataclass
class EvidenceItem:
    rule_code: str
    rule_group: str
    rule_name: str
    points: float
    evidence_text: str
    is_soft: bool = False


@dataclass
class BaselineIndicator:
    metric: str
    current: float | None
    baseline_mean: float | None
    baseline_std: float | None
    ewma: float | None
    z_score: float | None
    cusum_neg: float
    consecutive_below: int


@dataclass
class ScoringResult:
    student_code: str
    week_no: int
    score: float
    tier: str
    ruleset_version: str
    evidence: list[EvidenceItem]
    active_groups: list[str]
    data_considered: list[str]
    data_unavailable: list[str]
    why_not_flagged: str | None
    is_crisis: bool
    crisis_matches: list[str]
    baselines: dict[str, BaselineIndicator]
    raw_score_without_guard: float | None = None
    tier_without_guard: str | None = None
