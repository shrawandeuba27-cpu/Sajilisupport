"""One place that writes the audit trail and a conversation's activity timeline."""

import uuid

from sqlalchemy.orm import Session

from app.models.workspace import AuditLog, MessageActivity

AUDIT_TYPES = ("message", "alert", "settings", "team", "security", "export")


def audit(db: Session, company_id: uuid.UUID, actor_user: uuid.UUID | None, actor_name: str, type_: str, action: str, detail: str = "") -> None:
    """Add an audit entry to the current transaction (the caller commits)."""
    if type_ not in AUDIT_TYPES:
        raise ValueError(f"unknown audit type {type_!r}")
    db.add(AuditLog(company_id=company_id, actor_user=actor_user, actor_name=actor_name, type=type_, action=action[:200], detail=detail[:1000]))


def activity(db: Session, company_id: uuid.UUID, message_id: uuid.UUID, text: str, by_name: str | None = None) -> None:
    db.add(MessageActivity(company_id=company_id, message_id=message_id, text=text[:500], by_name=by_name))
