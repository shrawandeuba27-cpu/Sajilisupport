"""The audit trail: who changed what."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import Tenant, manage_access, tenant
from app.models.workspace import AuditLog
from app.services.audit import AUDIT_TYPES, audit

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("")
def read_audit(
    type: str | None = None,
    actor: str | None = None,
    q: str | None = None,
    since_days: int | None = None,
    limit: int = 100,
    offset: int = 0,
    ctx: Tenant = Depends(manage_access),
    db: Session = Depends(get_db),
):
    limit = max(1, min(limit, 500))
    conditions = [AuditLog.company_id == ctx.company_id]
    if type:
        conditions.append(AuditLog.type == type)
    if actor:
        conditions.append(AuditLog.actor_name == actor)
    if q:
        like = f"%{q.lower()}%"
        conditions.append(func.lower(AuditLog.action + " " + AuditLog.detail + " " + AuditLog.actor_name).like(like))
    if since_days:
        conditions.append(AuditLog.created_at >= datetime.now(timezone.utc) - timedelta(days=max(1, since_days)))
    total = db.scalar(select(func.count()).select_from(AuditLog).where(*conditions)) or 0
    rows = db.scalars(select(AuditLog).where(*conditions).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).offset(max(0, offset)))
    return {
        "entries": [{"id": r.id, "at": r.created_at.isoformat(), "actor": r.actor_name, "type": r.type, "action": r.action, "detail": r.detail} for r in rows],
        "total": total,
        "types": list(AUDIT_TYPES),
    }


class ExportIn(BaseModel):
    action: str = Field(min_length=1, max_length=200)
    detail: str = Field(default="", max_length=1000)


@router.post("/export", status_code=201)
def log_export(body: ExportIn, ctx: Tenant = Depends(tenant), db: Session = Depends(get_db)):
    """The browser builds CSV files itself. This records that it happened."""
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "export", body.action, body.detail)
    db.commit()
    return {"ok": True}
