from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.user import Department, User


def utcnow() -> datetime:
    return datetime.now(UTC)


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), nullable=False, index=True)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    hostel: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    mentor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, unique=True)
    consent_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    current_tier: Mapped[str] = mapped_column(String(20), default="green", nullable=False, index=True)
    current_score: Mapped[float] = mapped_column(default=0.0, nullable=False)
    archetype: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    department: Mapped["Department"] = relationship(back_populates="students")
    mentor: Mapped["User | None"] = relationship(back_populates="mentees", foreign_keys=[mentor_id])
    consents: Mapped[list["Consent"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    trusted_contacts: Mapped[list["TrustedContact"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    leave_records: Mapped[list["LeaveRecord"]] = relationship(back_populates="student", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("year >= 1 AND year <= 6", name="ck_student_year_range"),
    )


class Consent(Base):
    __tablename__ = "consents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    care_outreach_consent: Mapped[bool] = mapped_column(Boolean, nullable=False)
    parent_channel_opt_in: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # granted | withdrawn
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    student: Mapped["Student"] = relationship(back_populates="consents")


class TrustedContact(Base):
    __tablename__ = "trusted_contacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    relationship_label: Mapped[str] = mapped_column(String(40), nullable=False)  # Parent / Guardian
    contact_hint: Mapped[str] = mapped_column(String(160), nullable=False)  # email or phone
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    student: Mapped["Student"] = relationship(back_populates="trusted_contacts")


class LeaveRecord(Base):
    __tablename__ = "leave_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    week_no: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(160), default="Approved medical/personal leave", nullable=False)
    approved: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approved_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    student: Mapped["Student"] = relationship(back_populates="leave_records")

    __table_args__ = (
        UniqueConstraint("student_id", "week_no", name="uq_leave_student_week"),
    )
