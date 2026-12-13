from typing import Any

from sqlalchemy.orm import Session

from app.models.system import AuditLog
from app.models.user import User


def write_audit(
    db: Session,
    *,
    actor: User | None,
    actor_role: str | None = None,
    action: str,
    target_type: str,
    target_id: str | int,
    purpose: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor.id if actor else None,
        actor_role=actor_role or (actor.role if actor else "system"),
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        purpose=purpose,
        details_json=details or {},
    )
    db.add(entry)
    db.flush()
    return entry
