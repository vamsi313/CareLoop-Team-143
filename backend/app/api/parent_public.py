import hashlib
import time
from collections import defaultdict
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.signal import ParentConcern, ParentInvite
from app.models.student import Student, TrustedContact
from app.scoring.text_safety import detect_crisis_keywords
from app.services.detection_service import (
    get_crisis_keywords,
    get_latest_week,
    run_detection_pipeline,
)

router = APIRouter(prefix="/parent", tags=["parent_public"])

_RATE_BUCKET: dict[str, list[float]] = defaultdict(list)


def _check_rate_limit(key: str, max_hits: int = 8, window_sec: int = 60) -> None:
    now = time.time()
    hits = [t for t in _RATE_BUCKET[key] if now - t < window_sec]
    if len(hits) >= max_hits:
        raise HTTPException(status_code=429, detail="Too many requests. Please try again shortly.")
    hits.append(now)
    _RATE_BUCKET[key] = hits


class ParentConcernSubmitIn(BaseModel):
    chips: list[str] = Field(..., min_length=1, max_length=7)
    frequency: str = Field(..., min_length=2, max_length=40)
    since_when: str = Field(..., min_length=2, max_length=60)
    note: str | None = Field(None, max_length=1200)
    website_url: str = Field("", max_length=120)  # honeypot anti-bot field


def _load_valid_invite(db: Session, token: str) -> tuple[ParentInvite, Student, TrustedContact]:
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    inv = db.scalar(select(ParentInvite).where(ParentInvite.token_hash == token_hash))
    if not inv:
        raise HTTPException(status_code=404, detail="This invitation link is invalid")
    if inv.status == "revoked":
        raise HTTPException(status_code=410, detail="This invitation link has been revoked")
    if inv.status == "submitted" or inv.used_at is not None:
        raise HTTPException(status_code=410, detail="This invitation link has already been used")
    exp = inv.expires_at if inv.expires_at.tzinfo else inv.expires_at.replace(tzinfo=UTC)
    if datetime.now(UTC) > exp:
        inv.status = "expired"
        db.commit()
        raise HTTPException(status_code=410, detail="This invitation link has expired")

    student = db.get(Student, inv.student_id)
    contact = db.get(TrustedContact, inv.trusted_contact_id)
    if not student or not contact or not student.consent_active:
        raise HTTPException(status_code=410, detail="This care channel is no longer active")
    return inv, student, contact


@router.get("/form/{token}")
def get_parent_form_meta(token: str, request: Request, db: Session = Depends(get_db)) -> dict:
    _check_rate_limit(f"get:{request.client.host if request.client else 'anon'}:{token[:8]}")
    _inv, student, contact = _load_valid_invite(db, token)
    first_name = student.name.split()[0]
    # ONE-WAY ONLY: Never expose marks, flags, scores, or any case information
    return {
        "student_first_name": first_name,
        "contact_name": contact.name,
        "heading": f"Share what you have noticed about {first_name} so the college can check in with care",
        "one_way_notice": (
            "This is a one-way supportive channel. The student's academic records, attendance, "
            "or support status will never be shared back through this form."
        ),
        "chip_options": [
            {"id": "sleeping_pattern_changed", "label": "Sleeping pattern changed"},
            {"id": "eating_pattern_changed", "label": "Eating pattern changed"},
            {"id": "withdrawn_less_talkative", "label": "Seems withdrawn or less talkative"},
            {"id": "calls_messages_reduced", "label": "Calls or messages reduced"},
            {"id": "mood_seems_low", "label": "Mood seems low"},
            {"id": "financial_family_pressure", "label": "Financial or family pressure at home"},
            {"id": "other", "label": "Other"},
        ],
    }


@router.post("/form/{token}")
def submit_parent_form(
    token: str,
    payload: ParentConcernSubmitIn,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    _check_rate_limit(f"post:{request.client.host if request.client else 'anon'}:{token[:8]}", max_hits=5)
    if payload.website_url.strip():
        raise HTTPException(status_code=400, detail="Bot verification failed")

    inv, student, contact = _load_valid_invite(db, token)
    week_no = get_latest_week(db)
    kw = get_crisis_keywords(db)
    matches = detect_crisis_keywords(payload.note, kw)

    concern = ParentConcern(
        invite_id=inv.id,
        student_id=student.id,
        week_no=week_no,
        chips=payload.chips,
        frequency=payload.frequency,
        since_when=payload.since_when,
        note=payload.note,
        crisis_flag=bool(matches),
        staff_verified=False,
        parent_identity_ref=f"{contact.relationship_label}:{contact.id}",
    )
    db.add(concern)
    inv.status = "submitted"
    inv.used_at = datetime.now(UTC)

    if matches:
        # Crisis phrase escalates immediately to counsellor human review
        run_detection_pipeline(db, week_no=week_no, trigger_source="signal", notify=True, student_ids=[student.id])

    db.commit()
    return {
        "status": "received",
        "message": (
            "Thank you for sharing. A care-team staff member will review context thoughtfully "
            "before any supportive check-in. No student data is returned here."
        ),
    }
