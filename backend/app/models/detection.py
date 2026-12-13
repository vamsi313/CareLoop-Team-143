from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class DetectionRule(Base):
    __tablename__ = "detection_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    config_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DetectionRun(Base):
    __tablename__ = "detection_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ruleset_version: Mapped[str] = mapped_column(String(30), nullable=False)
    week_no: Mapped[int] = mapped_column(Integer, nullable=False)
    trigger_source: Mapped[str] = mapped_column(String(40), nullable=False)  # manual | import | signal | scheduled
    students_evaluated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    flags_created: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Flag(Base):
    __tablename__ = "flags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("detection_runs.id"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    week_no: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    tier: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    previous_tier: Mapped[str | None] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="NEW", nullable=False, index=True)
    ruleset_version: Mapped[str] = mapped_column(String(30), nullable=False)
    active_groups: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    data_considered: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    data_unavailable: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    why_not_flagged: Mapped[str | None] = mapped_column(Text, nullable=True)
    first_flagged_week: Mapped[int | None] = mapped_column(Integer, nullable=True)
    conventional_week: Mapped[int | None] = mapped_column(Integer, nullable=True)
    lead_time_weeks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_crisis: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    dismissed_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    evidence: Mapped[list["FlagEvidence"]] = relationship(back_populates="flag", cascade="all, delete-orphan")


class FlagEvidence(Base):
    __tablename__ = "flag_evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    flag_id: Mapped[int] = mapped_column(ForeignKey("flags.id", ondelete="CASCADE"), nullable=False, index=True)
    rule_code: Mapped[str] = mapped_column(String(20), nullable=False)
    rule_group: Mapped[str] = mapped_column(String(30), nullable=False)
    rule_name: Mapped[str] = mapped_column(String(80), nullable=False)
    points: Mapped[float] = mapped_column(Float, nullable=False)
    evidence_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_soft: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    flag: Mapped["Flag"] = relationship(back_populates="evidence")


class EvalLabel(Base):
    """Synthetic ground-truth labels for the Evaluation Lab only."""

    __tablename__ = "eval_labels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    week_no: Mapped[int] = mapped_column(Integer, nullable=False)
    needed_support: Mapped[bool] = mapped_column(Boolean, nullable=False)
    conventional_flag_week: Mapped[int | None] = mapped_column(Integer, nullable=True)
    archetype: Mapped[str] = mapped_column(String(50), nullable=False)

    __table_args__ = (
        UniqueConstraint("student_id", "week_no", name="uq_eval_student_week"),
    )
