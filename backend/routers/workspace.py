"""Starting the app (one call), your own profile, and wiping a workspace's conversations."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import Tenant, admin_access, api_error, tenant
from app.models.company import Company, CompanyMember
from app.models.message import Message
from app.models.workspace import AlertState, Investigation, Outcome, SignalNote, SignalState
from app.routers.alerts import alerts_out
from app.routers.settings import full_settings
from app.services.audit import audit
from app.services.workspace import cluster_out, get_clusters, get_settings

router = APIRouter(tags=["workspace"])


@router.get("/workspace")
def bootstrap(ctx: Tenant = Depends(tenant), db: Session = Depends(get_db)):
    """Everything the screens need to start. Conversations are loaded separately (/inbox/messages)."""
    from app.models.workspace import OpsSnapshot

    company = db.get(Company, ctx.company_id)
    cfg = get_settings(db, ctx.company_id)
    clusters = get_clusters(db, ctx.company_id)
    me = db.get(CompanyMember, (ctx.company_id, ctx.user.id))
    out = {
        "company": {"id": str(company.id), "name": company.name, "slug": company.slug},
        "me": {"id": str(ctx.user.id), "name": ctx.name, "email": me.email or ctx.user.email or "", "role": ctx.role_label, "roleKey": ctx.role},
        "settings": full_settings(db, ctx),
        "clusters": [cluster_out(c) for c in clusters],
        "ops": db.get(OpsSnapshot, ctx.company_id).data,
        "alerts": {"rules": cfg.alert_rules, **alerts_out(db, ctx.company_id)},
        "serverTime": datetime.now(timezone.utc).isoformat(),
    }
    db.commit()
    return out


class ProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)


@router.patch("/me/profile")
def update_profile(body: ProfileIn, ctx: Tenant = Depends(tenant), db: Session = Depends(get_db)):
    name = " ".join(body.name.split())
    if not name or "\x00" in name:
        raise api_error(422, "invalid_name", "Enter a name.")
    member = db.get(CompanyMember, (ctx.company_id, ctx.user.id))
    old = member.display_name
    member.display_name = name
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise api_error(409, "name_taken", "Someone on your team already uses that name.")
    audit(db, ctx.company_id, ctx.user.id, name, "team", "Changed their name", f"{old} to {name}")
    db.commit()
    return {"name": name}


class WipeIn(BaseModel):
    confirm: str


@router.delete("/workspace/data")
def delete_data(body: WipeIn, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    """Delete every conversation (with replies, notes, activity and corrections) and the alert history.
    Settings, issues, ops numbers, team and connections stay."""
    if body.confirm != "DELETE":
        raise api_error(422, "not_confirmed", 'Send {"confirm": "DELETE"} to confirm.')
    removed = db.execute(delete(Message).where(Message.company_id == ctx.company_id)).rowcount
    for model in (AlertState, SignalState, SignalNote, Investigation, Outcome):
        db.execute(delete(model).where(model.company_id == ctx.company_id))
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "security", "Deleted workspace data", f"{removed} conversations")
    db.commit()
    return {"deleted": removed}
