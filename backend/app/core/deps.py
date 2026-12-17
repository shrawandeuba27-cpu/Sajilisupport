"""FastAPI dependencies that answer two questions for every request:
who is calling (current_user) and which company are they acting for (tenant).

Every route that touches company data must depend on `tenant` and filter by
`tenant.company_id`. The company never comes from the request body.
"""

import uuid
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import AuthUnavailable, AuthUser, TokenError, TokenExpired, verify_token
from app.core.config import settings
from app.models.company import CompanyInvite, CompanyMember

_bearer = HTTPBearer(auto_error=False)


def api_error(status: int, code: str, message: str, headers: dict | None = None) -> HTTPException:
    """Errors the frontend can branch on: {"detail": {"code": "...", "message": "..."}}."""
    return HTTPException(status_code=status, detail={"code": code, "message": message}, headers=headers)


_BEARER = {"WWW-Authenticate": "Bearer"}


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> AuthUser:
    if credentials is None:
        raise api_error(401, "missing_token", "Log in first.", _BEARER)
    try:
        user = verify_token(credentials.credentials)
    except TokenExpired:
        raise api_error(401, "token_expired", "Your session expired. Log in again.", _BEARER)
    except TokenError:
        raise api_error(401, "invalid_token", "This login token is not valid.", _BEARER)
    except AuthUnavailable:
        raise api_error(503, "auth_unavailable", "Could not check the login right now. Try again shortly.")
    if user.is_anonymous:
        raise api_error(403, "anonymous_not_allowed", "Sign in with an account to use this.")
    return user


ROLE_LABEL = {"owner": "Admin", "admin": "Admin", "manager": "Manager", "agent": "Agent", "viewer": "Viewer"}
ADMIN_ROLES = ("owner", "admin")
MANAGE_ROLES = ("owner", "admin", "manager")  # assign work, edit alert rules
WORK_ROLES = ("owner", "admin", "manager", "agent")  # reply to and label conversations (everyone but Viewer)


@dataclass(frozen=True)
class Tenant:
    user: AuthUser
    company_id: uuid.UUID
    role: str
    name: str = ""

    @property
    def role_label(self) -> str:
        return ROLE_LABEL.get(self.role, self.role)

    @property
    def is_admin(self) -> bool:
        return self.role in ADMIN_ROLES


def unique_display_name(db: Session, company_id: uuid.UUID, base: str) -> str:
    """A name nobody else in the company has (the screens pick people by name)."""
    base = " ".join(base.split())[:60] or "Member"
    taken = {n.lower() for n in db.scalars(select(CompanyMember.display_name).where(CompanyMember.company_id == company_id))}
    if base.lower() not in taken:
        return base
    for i in range(2, 1000):
        candidate = f"{base} {i}"
        if candidate.lower() not in taken:
            return candidate
    return f"{base} {uuid.uuid4().hex[:6]}"


def name_from_email(email: str | None) -> str:
    local = (email or "").split("@")[0].replace(".", " ").replace("_", " ").replace("-", " ").strip()
    return local.title() or "Member"


def claim_invites(db: Session, user: AuthUser) -> int:
    """Turn pending invites for this user's email into memberships. Only for a confirmed email address:
    otherwise anyone could sign up with someone else's address and walk into their company."""
    if not user.email or (settings.invites_require_verified_email and not user.email_verified):
        return 0
    invites = list(db.scalars(select(CompanyInvite).where(CompanyInvite.email == user.email.lower())))
    if not invites:
        return 0
    from app.services.audit import audit  # local import: avoids a circular import at startup

    for invite in invites:
        already = db.get(CompanyMember, (invite.company_id, user.id))
        if not already:
            name = unique_display_name(db, invite.company_id, name_from_email(user.email))
            db.add(CompanyMember(company_id=invite.company_id, user_id=user.id, role=invite.role, display_name=name, email=user.email.lower()))
            audit(db, invite.company_id, user.id, name, "team", "Joined the team", f"{user.email} as {ROLE_LABEL.get(invite.role, invite.role)}")
        db.delete(invite)
    db.commit()
    return len(invites)


def tenant(
    user: AuthUser = Depends(current_user),
    x_company_id: uuid.UUID | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Tenant:
    rows = list(db.scalars(select(CompanyMember).where(CompanyMember.user_id == user.id)))
    if not rows and claim_invites(db, user):
        rows = list(db.scalars(select(CompanyMember).where(CompanyMember.user_id == user.id)))
    memberships = {m.company_id: (m.role, m.display_name) for m in rows}
    if not memberships:
        raise api_error(403, "no_company", "This account is not part of a company yet. Create one first.")

    if x_company_id is not None:
        # Same answer whether the company does not exist or the user is not in it.
        if x_company_id not in memberships:
            raise api_error(403, "not_a_member", "You are not a member of that company.")
        role, name = memberships[x_company_id]
        return Tenant(user=user, company_id=x_company_id, role=role, name=name)

    if len(memberships) > 1:
        raise api_error(400, "company_required", "This account has several companies. Send the X-Company-Id header.")

    company_id, (role, name) = next(iter(memberships.items()))
    return Tenant(user=user, company_id=company_id, role=role, name=name)


def require_roles(*roles: str):
    """A dependency that only lets the given roles through. Viewer is read-only everywhere."""

    def check(ctx: Tenant = Depends(tenant)) -> Tenant:
        if ctx.role not in roles:
            raise api_error(403, "forbidden", "Your role does not allow this.")
        return ctx

    return check


# Ready-made guards used by the routers.
work_access = require_roles(*WORK_ROLES)
manage_access = require_roles(*MANAGE_ROLES)
admin_access = require_roles(*ADMIN_ROLES)
