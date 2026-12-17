"""Creating and reading a company's workspace: settings, clusters, ops numbers."""

import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models.company import Company, CompanyMember
from app.models.workspace import CompanySettings, IssueCluster, OpsSnapshot
from app.services import defaults


def seed_company(db: Session, company: Company, created_by: uuid.UUID | None = None) -> None:
    """Give a company the starting settings, clusters and (empty) ops numbers. Safe to call twice."""
    db.execute(
        pg_insert(CompanySettings)
        .values(
            company_id=company.id,
            workspace=defaults.default_workspace(company.name),
            taxonomy=defaults.fresh(defaults.DEFAULT_TAXONOMY),
            keywords=defaults.fresh(defaults.DEFAULT_KEYWORDS),
            min_confidence=70,
            sla=defaults.fresh(defaults.DEFAULT_SLA),
            privacy=defaults.fresh(defaults.DEFAULT_PRIVACY),
            alert_rules=defaults.fresh(defaults.DEFAULT_ALERT_RULES),
            ui_category_map={},
            updated_by=created_by,
        )
        .on_conflict_do_nothing(index_elements=["company_id"])
    )
    if not db.scalars(select(IssueCluster.id).where(IssueCluster.company_id == company.id).limit(1)).first():
        for i, c in enumerate(defaults.DEFAULT_CLUSTERS):
            db.add(IssueCluster(company_id=company.id, position=i, **defaults.fresh(c)))
    db.execute(
        pg_insert(OpsSnapshot)
        .values(company_id=company.id, data=defaults.fresh(defaults.EMPTY_OPS), updated_by=created_by)
        .on_conflict_do_nothing(index_elements=["company_id"])
    )
    db.flush()


def get_settings(db: Session, company_id: uuid.UUID) -> CompanySettings:
    """The company's settings row. Companies created before the workspace migration get theirs on first use."""
    row = db.get(CompanySettings, company_id)
    if row is None:
        company = db.get(Company, company_id)
        seed_company(db, company)
        row = db.get(CompanySettings, company_id)
    return row


def get_clusters(db: Session, company_id: uuid.UUID) -> list[IssueCluster]:
    get_settings(db, company_id)  # makes sure the clusters were seeded
    return list(db.scalars(select(IssueCluster).where(IssueCluster.company_id == company_id).order_by(IssueCluster.position, IssueCluster.id)))


def settings_out(row: CompanySettings) -> dict:
    """The settings object the screens read (team, sources and enterprise are added by their own routers)."""
    return {
        "workspace": row.workspace,
        "taxonomy": row.taxonomy,
        "keywords": row.keywords,
        "minConfidence": row.min_confidence,
        "sla": row.sla,
        "privacy": row.privacy,
        "categoryMap": row.ui_category_map or {},
    }


def cluster_out(c: IssueCluster) -> dict:
    return {
        "id": c.id, "name": c.name, "cat": c.ui_category, "unit": c.unit, "headline": c.headline,
        "hyp": c.hypothesis, "reply": c.reply_template, "keys": list(c.keywords or []),
    }


def members_by_id(db: Session, company_id: uuid.UUID) -> dict[uuid.UUID, CompanyMember]:
    return {m.user_id: m for m in db.scalars(select(CompanyMember).where(CompanyMember.company_id == company_id))}


def team_out(db: Session, company_id: uuid.UUID) -> dict:
    """Members and pending invites in the shape of settings.team."""
    from app.core.deps import ROLE_LABEL
    from app.models.company import CompanyInvite

    members = [
        {"id": str(m.user_id), "name": m.display_name, "email": m.email or "", "role": ROLE_LABEL.get(m.role, m.role), "status": "Active"}
        for m in db.scalars(select(CompanyMember).where(CompanyMember.company_id == company_id).order_by(CompanyMember.created_at, CompanyMember.user_id))
    ]
    invites = [
        {"id": str(i.id), "name": i.email, "email": i.email, "role": ROLE_LABEL.get(i.role, i.role), "status": "Invited"}
        for i in db.scalars(select(CompanyInvite).where(CompanyInvite.company_id == company_id).order_by(CompanyInvite.created_at))
    ]
    return {"members": members, "invites": invites}
