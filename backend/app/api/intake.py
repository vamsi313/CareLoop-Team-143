import csv
import io
import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.db.session import get_db
from app.models.enums import RoleName
from app.models.signal import FriendConcern, FriendReporterIdentity, WeeklySignal
from app.models.student import Consent, LeaveRecord, Student
from app.models.system import ImportBatch, ImportError
from app.models.user import Department, User
from app.services.audit import write_audit
from app.services.detection_service import run_detection_pipeline

router = APIRouter(prefix="/imports", tags=["imports"])

SIGNAL_TYPES = {"logins", "assignments", "attendance", "fee", "mood", "marks", "friend", "leave"}


def _parse_csv_upload(content: bytes) -> tuple[list[str], list[dict[str, str]]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV file has no header row")
    rows = list(reader)
    return [h.strip() for h in reader.fieldnames], rows


def _validate_signal_rows(
    db: Session, rows: list[dict[str, str]], mapping: dict[str, str]
) -> tuple[list[dict], list[dict], int]:
    col_student = mapping.get("student_id", "student_id")
    col_type = mapping.get("type", "type")
    col_week = mapping.get("week_no", "week_no")
    col_val = mapping.get("value", "value")
    col_text = mapping.get("text_value", "text_value")
    col_rep = mapping.get("reporter_student_id", "reporter_student_id")

    known_codes = {s.student_code: s.id for s in db.scalars(select(Student)).all()}
    seen_keys: set[tuple] = set()
    valid: list[dict] = []
    errors: list[dict] = []
    max_week = 0

    for idx, raw in enumerate(rows, start=2):
        scode = (raw.get(col_student) or "").strip()
        stype = (raw.get(col_type) or "").strip().lower()
        w_raw = (raw.get(col_week) or "").strip()
        v_raw = (raw.get(col_val) or "").strip()
        t_raw = (raw.get(col_text) or "").strip()
        rep_raw = (raw.get(col_rep) or "").strip()

        if scode not in known_codes:
            errors.append({"row": idx, "raw": raw, "error": f"Unknown student_id '{scode}'"})
            continue
        if stype not in SIGNAL_TYPES:
            errors.append({"row": idx, "raw": raw, "error": f"Invalid signal type '{stype}'"})
            continue
        try:
            week_no = int(w_raw)
            if not (1 <= week_no <= 52):
                raise ValueError
        except ValueError:
            errors.append({"row": idx, "raw": raw, "error": f"Invalid week_no '{w_raw}'"})
            continue

        val: float | None = None
        if v_raw != "":
            try:
                val = float(v_raw)
            except ValueError:
                errors.append({"row": idx, "raw": raw, "error": f"Non-numeric value '{v_raw}'"})
                continue

        if stype == "assignments" and val is not None and not (0 <= val <= 100):
            errors.append({"row": idx, "raw": raw, "error": "assignments % must be between 0 and 100"})
            continue
        if stype == "attendance" and val is not None and not (0 <= val <= 100):
            errors.append({"row": idx, "raw": raw, "error": "attendance % must be between 0 and 100"})
            continue
        if stype == "mood" and val is not None and not (1 <= val <= 5):
            errors.append({"row": idx, "raw": raw, "error": "mood must be between 1 and 5"})
            continue

        dedup_key = (scode, stype, week_no, t_raw if stype == "friend" else "")
        if dedup_key in seen_keys:
            errors.append({"row": idx, "raw": raw, "error": "Duplicate row in uploaded file"})
            continue
        seen_keys.add(dedup_key)

        max_week = max(max_week, week_no)
        valid.append(
            {
                "student_id": known_codes[scode],
                "student_code": scode,
                "type": stype,
                "week_no": week_no,
                "value": val,
                "text_value": t_raw or None,
                "reporter_student_id": known_codes.get(rep_raw) if rep_raw else None,
            }
        )

    return valid, errors, max_week


def _validate_student_rows(
    db: Session, rows: list[dict[str, str]], mapping: dict[str, str]
) -> tuple[list[dict], list[dict]]:
    col_id = mapping.get("student_id", "student_id")
    col_name = mapping.get("name", "name")
    col_dept = mapping.get("department", "department")
    col_year = mapping.get("year", "year")
    col_hostel = mapping.get("hostel", "hostel")
    col_mentor = mapping.get("mentor", "mentor")
    col_consent = mapping.get("consent", "consent")

    depts = {d.code: d.id for d in db.scalars(select(Department)).all()}
    mentors = {u.username: u.id for u in db.scalars(select(User)).all()}
    seen: set[str] = set()
    valid: list[dict] = []
    errors: list[dict] = []

    for idx, raw in enumerate(rows, start=2):
        scode = (raw.get(col_id) or "").strip()
        name = (raw.get(col_name) or "").strip()
        dept = (raw.get(col_dept) or "").strip().upper()
        year_raw = (raw.get(col_year) or "").strip()
        hostel = (raw.get(col_hostel) or "A").strip()
        mentor = (raw.get(col_mentor) or "").strip()
        consent = (raw.get(col_consent) or "true").strip().lower() == "true"

        if not scode or not name:
            errors.append({"row": idx, "raw": raw, "error": "Missing student_id or name"})
            continue
        if scode in seen:
            errors.append({"row": idx, "raw": raw, "error": f"Duplicate student_id '{scode}' in CSV"})
            continue
        if dept not in depts:
            errors.append({"row": idx, "raw": raw, "error": f"Unknown department '{dept}'"})
            continue
        try:
            year = int(year_raw)
            if not (1 <= year <= 6):
                raise ValueError
        except ValueError:
            errors.append({"row": idx, "raw": raw, "error": f"Invalid year '{year_raw}'"})
            continue
        seen.add(scode)
        valid.append(
            {
                "student_code": scode,
                "name": name,
                "department_id": depts[dept],
                "year": year,
                "hostel": hostel,
                "mentor_id": mentors.get(mentor),
                "consent": consent,
            }
        )
    return valid, errors


@router.post("/preview")
async def preview_csv(
    file: UploadFile = File(...),
    file_type: str = Form("signals"),
    column_mapping_json: str = Form("{}"),
    _admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    content = await file.read()
    headers, rows = _parse_csv_upload(content)
    mapping = json.loads(column_mapping_json) if column_mapping_json else {}

    if file_type == "students":
        valid, errors = _validate_student_rows(db, rows, mapping)
        max_week = 0
    else:
        valid, errors, max_week = _validate_signal_rows(db, rows, mapping)

    return {
        "filename": file.filename or "upload.csv",
        "file_type": file_type,
        "headers": headers,
        "total_rows": len(rows),
        "valid_count": len(valid),
        "error_count": len(errors),
        "max_week": max_week,
        "preview": valid[:15],
        "errors": errors[:50],
    }


@router.post("/confirm")
async def confirm_csv_import(
    file: UploadFile = File(...),
    file_type: str = Form("signals"),
    column_mapping_json: str = Form("{}"),
    run_detection: bool = Form(True),
    admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    content = await file.read()
    _headers, rows = _parse_csv_upload(content)
    mapping = json.loads(column_mapping_json) if column_mapping_json else {}

    batch = ImportBatch(
        filename=file.filename or "upload.csv",
        file_type=file_type,
        row_count=len(rows),
        uploaded_by_id=admin.id,
        status="completed",
    )
    db.add(batch)
    db.flush()

    max_week = 0
    affected_student_ids: set[int] = set()
    tier_changes: list[dict] = []

    if file_type == "students":
        valid, errors = _validate_student_rows(db, rows, mapping)
        for item in valid:
            existing = db.scalar(select(Student).where(Student.student_code == item["student_code"]))
            if existing:
                existing.name = item["name"]
                existing.department_id = item["department_id"]
                existing.year = item["year"]
                existing.hostel = item["hostel"]
                if item["mentor_id"]:
                    existing.mentor_id = item["mentor_id"]
                existing.consent_active = item["consent"]
            else:
                st = Student(
                    student_code=item["student_code"],
                    name=item["name"],
                    department_id=item["department_id"],
                    year=item["year"],
                    hostel=item["hostel"],
                    mentor_id=item["mentor_id"],
                    consent_active=item["consent"],
                    onboarding_completed=True,
                )
                db.add(st)
                db.flush()
                db.add(
                    Consent(
                        student_id=st.id,
                        care_outreach_consent=item["consent"],
                        status="granted" if item["consent"] else "withdrawn",
                        reason="Imported via CSV",
                    )
                )
    else:
        valid, errors, max_week = _validate_signal_rows(db, rows, mapping)
        before_tiers = {
            s.id: (s.student_code, s.name, s.current_tier)
            for s in db.scalars(select(Student)).all()
        }

        for item in valid:
            sid = item["student_id"]
            affected_student_ids.add(sid)
            stype = item["type"]
            w = item["week_no"]
            if stype == "leave":
                existing_l = db.scalar(
                    select(LeaveRecord).where(LeaveRecord.student_id == sid, LeaveRecord.week_no == w)
                )
                if not existing_l:
                    db.add(LeaveRecord(student_id=sid, week_no=w, reason="Imported approved leave", approved=True))
            elif stype == "friend":
                fc = FriendConcern(
                    student_id=sid,
                    week_no=w,
                    reason_chip=item["text_value"] or "worried_about_friend",
                    note="Imported via signal CSV",
                    is_serious=(item["text_value"] in ("giving_things_away", "talking_about_ending_life")),
                )
                db.add(fc)
                db.flush()
                if item["reporter_student_id"]:
                    db.add(
                        FriendReporterIdentity(
                            concern_id=fc.id,
                            reporter_student_id=item["reporter_student_id"],
                            week_no=w,
                        )
                    )
            else:
                existing_sig = db.scalar(
                    select(WeeklySignal).where(
                        WeeklySignal.student_id == sid,
                        WeeklySignal.type == stype,
                        WeeklySignal.week_no == w,
                    )
                )
                if existing_sig:
                    existing_sig.value = item["value"]
                    existing_sig.text_value = item["text_value"]
                    existing_sig.source = batch.filename
                else:
                    db.add(
                        WeeklySignal(
                            student_id=sid,
                            type=stype,
                            week_no=w,
                            value=item["value"],
                            text_value=item["text_value"],
                            source=batch.filename,
                        )
                    )

        db.flush()
        if run_detection and max_week > 0:
            run_detection_pipeline(db, week_no=max_week, trigger_source="import", actor=admin, notify=True)
            for s in db.scalars(select(Student)).all():
                prev = before_tiers.get(s.id)
                if prev and prev[2] != s.current_tier:
                    tier_changes.append(
                        {
                            "student_id": s.id,
                            "student_code": s.student_code,
                            "name": s.name,
                            "from_tier": prev[2],
                            "to_tier": s.current_tier,
                            "score": s.current_score,
                        }
                    )

    batch.valid_count = len(valid)
    batch.error_count = len(errors)
    for err in errors:
        db.add(
            ImportError(
                batch_id=batch.id,
                row_number=err["row"],
                raw_row=json.dumps(err["raw"]),
                error_message=err["error"],
            )
        )

    write_audit(
        db,
        actor=admin,
        action="IMPORT_CONFIRMED",
        target_type="import_batch",
        target_id=batch.id,
        details={"filename": batch.filename, "valid": len(valid), "errors": len(errors), "max_week": max_week},
    )
    db.commit()

    return {
        "batch_id": batch.id,
        "filename": batch.filename,
        "valid_count": len(valid),
        "error_count": len(errors),
        "max_week": max_week,
        "tier_changes": tier_changes,
        "errors": errors[:50],
    }


@router.get("/history")
def import_history(
    _admin: User = Depends(require_roles(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> list[dict]:
    batches = db.scalars(select(ImportBatch).order_by(ImportBatch.id.desc()).limit(30)).all()
    return [
        {
            "id": b.id,
            "filename": b.filename,
            "file_type": b.file_type,
            "row_count": b.row_count,
            "valid_count": b.valid_count,
            "error_count": b.error_count,
            "status": b.status,
            "created_at": b.created_at.isoformat(),
        }
        for b in batches
    ]
