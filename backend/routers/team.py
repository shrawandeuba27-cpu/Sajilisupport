"""People who can use the workspace, and their roles."""

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import ADMIN_ROLES, ROLE_LABEL, Tenant, admin_access, api_error, tenant
from app.models.company import CompanyInvite, CompanyMember
from app.services.audit import audit
from app.services.workspace import team_out

router = APIRouter(prefix="/team", tags=["team"])

ROLE_KEY = {"Admin": "admin", "Manager": "manager", "Agent": "agent", "Viewer": "viewer"}


def role_key(label: str) -> str:
    if label not in ROLE_KEY:
        raise api_error(422, "bad_role", "Role must be Admin, Manager, Agent or Viewer.")
    return ROLE_KEY[label]


class InviteIn(BaseModel):
    email: str = Field(max_length=200)
    role: str = "Agent"

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or " " in v or v.startswith("@") or v.endswith("@") or "." not in v.split("@")[-1]:
            raise ValueError("enter a valid email address")
        return v


class MemberPatch(BaseModel):
    role: str | None = None
    name: str | None = Field(default=None, min_length=1, max_length=60)


def _admin_count(db: Session, company_id: uuid.UUID) -> int:
    return db.scalar(select(func.count()).select_from(CompanyMember).where(CompanyMember.company_id == company_id, CompanyMember.role.in_(ADMIN_ROLES))) or 0


@router.get("")
def list_team(ctx: Tenant = Depends(tenant), db: Session = Depends(get_db)):
    return team_out(db, ctx.company_id)


@router.post("/invites", status_code=201)
def invite(body: InviteIn, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    key = role_key(body.role)
    if db.scalars(select(CompanyMember).where(CompanyMember.company_id == ctx.company_id, func.lower(CompanyMember.email) == body.email)).first():
        raise api_error(409, "already_member", "That person is already on the team.")
    invite_row = CompanyInvite(company_id=ctx.company_id, email=body.email, role=key, invited_by=ctx.user.id)
    try:
        db.add(invite_row)
        db.flush()
    except IntegrityError:
        db.rollback()
        raise api_error(409, "already_invited", "That email address was already invited.")
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "team", "Invited a teammate", f"{body.email} as {body.role}")
    db.commit()
    return {"id": str(invite_row.id), "name": body.email, "email": body.email, "role": body.role, "status": "Invited"}


@router.patch("/members/{user_id}")
def update_member(user_id: uuid.UUID, body: MemberPatch, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    member = db.scalars(select(CompanyMember).where(CompanyMember.company_id == ctx.company_id, CompanyMember.user_id == user_id).with_for_update()).first()
    if member is None:
        raise api_error(404, "member_not_found", "No such team member.")
    if body.role is not None:
        new_role = role_key(body.role)
        if member.role in ADMIN_ROLES and new_role not in ADMIN_ROLES and _admin_count(db, ctx.company_id) <= 1:
            raise api_error(409, "last_admin", "There must always be at least one Admin.")
        if new_role != member.role and not (member.role == "owner" and new_role == "admin"):
            audit(db, ctx.company_id, ctx.user.id, ctx.name, "team", "Changed a role", f"{member.display_name}: {ROLE_LABEL[member.role]} to {body.role}")
        # the person who created the workspace stays 'owner' while they remain an Admin
        member.role = member.role if (member.role == "owner" and new_role == "admin") else new_role
    if body.name is not None:
        name = " ".join(body.name.split())
        member.display_name = name
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise api_error(409, "name_taken", "Someone on your team already uses that name.")
    out = next(m for m in team_out(db, ctx.company_id)["members"] if m["id"] == str(user_id))
    db.commit()
    return out


@router.delete("/members/{user_id}", status_code=204)
def remove_member(user_id: uuid.UUID, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    member = db.scalars(select(CompanyMember).where(CompanyMember.company_id == ctx.company_id, CompanyMember.user_id == user_id).with_for_update()).first()
    if member is None:
        raise api_error(404, "member_not_found", "No such team member.")
    if member.role in ADMIN_ROLES and _admin_count(db, ctx.company_id) <= 1:
        raise api_error(409, "last_admin", "There must always be at least one Admin.")
    db.delete(member)
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "team", "Removed a teammate", member.display_name)
    db.commit()


@router.delete("/invites/{invite_id}", status_code=204)
def cancel_invite(invite_id: uuid.UUID, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    row = db.scalars(select(CompanyInvite).where(CompanyInvite.id == invite_id, CompanyInvite.company_id == ctx.company_id)).first()
    if row is None:
        raise api_error(404, "invite_not_found", "No such invitation.")
    db.delete(row)
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "team", "Cancelled an invitation", row.email)
    db.commit()
