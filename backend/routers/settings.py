"""Settings screens: workspace, taxonomy and urgency, keywords, routing and SLA, privacy, issue clusters, ops numbers."""

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ValidationError
from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import Tenant, admin_access, api_error, manage_access, tenant
from app.models.company import Company
from app.models.message import Message
from app.models.workspace import CompanySettings, IssueCluster, OpsSnapshot
from app.schemas.workspace import ClusterIn, Keywords, OpsIn, Privacy, Sla, WorkspaceSettings, validate_category_map, validate_rules, validate_taxonomy
from app.services.audit import audit
from app.services.sources_view import list_enterprise, list_sources
from app.services.workspace import cluster_out, get_clusters, get_settings, settings_out, team_out

router = APIRouter(tags=["settings"])

SECTION_LABEL = {
    "workspace": "Workspace", "taxonomy": "Taxonomy and urgency", "keywords": "Urgency keywords", "minConfidence": "Review threshold",
    "sla": "Routing and SLA", "privacy": "Privacy and retention", "categoryMap": "Category mapping",
}


class SectionIn(BaseModel):
    value: Any
    summary: str | None = None


def invalid(exc: Exception):
    if isinstance(exc, ValidationError):
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        message = f"{where}: {first['msg']}" if where else first["msg"]
    else:
        message = str(exc)
    return api_error(422, "invalid_value", message.replace("Value error, ", ""))


def full_settings(db: Session, ctx: Tenant) -> dict:
    out = settings_out(get_settings(db, ctx.company_id))
    team = team_out(db, ctx.company_id)
    out["team"] = team["members"] + team["invites"]
    out["sources"] = list_sources(db, ctx.company_id)
    out["enterprise"] = {"connections": list_enterprise(db, ctx.company_id) if ctx.is_admin else []}
    db.commit()  # a company from before the workspace migration is seeded on first read
    return out


@router.get("/settings")
def read_settings(ctx: Tenant = Depends(tenant), db: Session = Depends(get_db)):
    return full_settings(db, ctx)


@router.put("/settings/{section}")
def write_settings(section: str, body: SectionIn, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    if section not in SECTION_LABEL:
        raise api_error(404, "unknown_section", f"No settings section called {section}.")
    row = get_settings(db, ctx.company_id)
    try:
        if section == "workspace":
            value = WorkspaceSettings.model_validate(body.value).model_dump()
            row.workspace = value
            db.execute(update(Company).where(Company.id == ctx.company_id).values(name=value["name"]))
        elif section == "taxonomy":
            if not isinstance(body.value, list):
                raise ValueError("send the list of categories")
            value = validate_taxonomy(body.value)
            row.taxonomy = value
        elif section == "keywords":
            value = Keywords.model_validate(body.value).model_dump()
            row.keywords = value
        elif section == "minConfidence":
            if isinstance(body.value, bool) or not isinstance(body.value, int) or not 50 <= body.value <= 95:
                raise ValueError("choose a number from 50 to 95")
            value = body.value
            row.min_confidence = value
        elif section == "sla":
            value = Sla.model_validate(body.value).model_dump()
            row.sla = value
        elif section == "privacy":
            value = Privacy.model_validate(body.value).model_dump()
            row.privacy = value
            db.execute(update(Company).where(Company.id == ctx.company_id).values(data_retention_days=int(value["retentionDays"])))
        else:  # categoryMap
            if not isinstance(body.value, dict):
                raise ValueError("send an object of support label -> category")
            value = validate_category_map(body.value)
            row.ui_category_map = value
    except (ValidationError, ValueError) as exc:
        raise invalid(exc)
    row.updated_by = ctx.user.id
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "settings", f"Updated {SECTION_LABEL[section].lower()}", body.summary or "")
    db.commit()
    return {"section": section, "value": value}


@router.put("/alerts/rules")
def write_rules(body: SectionIn, ctx: Tenant = Depends(manage_access), db: Session = Depends(get_db)):
    try:
        if not isinstance(body.value, dict):
            raise ValueError("send an object of rules")
        value = validate_rules(body.value)
    except (ValidationError, ValueError) as exc:
        raise invalid(exc)
    row = get_settings(db, ctx.company_id)
    row.alert_rules = value
    row.updated_by = ctx.user.id
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "alert", "Updated alert rules", body.summary or "")
    db.commit()
    return {"value": value}


# ---- issue clusters ---------------------------------------------------------------------------------------
@router.get("/clusters")
def read_clusters(ctx: Tenant = Depends(tenant), db: Session = Depends(get_db)):
    out = [cluster_out(c) for c in get_clusters(db, ctx.company_id)]
    db.commit()
    return out


@router.put("/clusters")
def write_clusters(body: SectionIn, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    try:
        if not isinstance(body.value, list):
            raise ValueError("send a list of issues")
        parsed = [ClusterIn.model_validate(c) for c in body.value]
        ids = [c.id for c in parsed]
        if len(set(ids)) != len(ids):
            raise ValueError("every issue needs its own id")
        if "other" not in ids:
            raise ValueError("an issue with the id 'other' must stay: it catches everything that fits no other issue")
        if not 1 <= len(parsed) <= 200:
            raise ValueError("between 1 and 200 issues")
    except (ValidationError, ValueError) as exc:
        raise invalid(exc)
    get_clusters(db, ctx.company_id)
    db.execute(delete(IssueCluster).where(IssueCluster.company_id == ctx.company_id))
    for i, c in enumerate(parsed):
        db.add(IssueCluster(company_id=ctx.company_id, position=i, **c.model_dump()))
    # a conversation can never point at an issue that no longer exists
    db.execute(update(Message).where(Message.company_id == ctx.company_id, Message.issue_id.not_in(ids)).values(issue_id="other"))
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "settings", "Updated issues", f"{len(parsed)} issues")
    db.flush()
    out = [cluster_out(c) for c in get_clusters(db, ctx.company_id)]
    db.commit()
    return out


# ---- ops numbers --------------------------------------------------------------------------------------------
@router.get("/ops")
def read_ops(ctx: Tenant = Depends(tenant), db: Session = Depends(get_db)):
    get_settings(db, ctx.company_id)
    db.commit()
    return db.get(OpsSnapshot, ctx.company_id).data


@router.put("/ops")
def write_ops(body: dict, ctx: Tenant = Depends(manage_access), db: Session = Depends(get_db)):
    """Your order system sends the numbers a rate needs underneath it. They replace the previous ones."""
    try:
        value = OpsIn.model_validate(body).model_dump()
    except ValidationError as exc:
        raise invalid(exc)
    get_settings(db, ctx.company_id)
    row = db.get(OpsSnapshot, ctx.company_id)
    row.data = value
    row.updated_by = ctx.user.id
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "settings", "Updated ops numbers", f"{len(value['products'])} products, {len(value['sellers'])} sellers")
    db.commit()
    return value
