from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import api_error, claim_invites, current_user, name_from_email, unique_display_name
from app.core.security import AuthUser
from app.models.company import Company, CompanyMember
from app.schemas.account import CompanyCreate, CompanyOut, MeOut, UserOut
from app.services.audit import audit
from app.services.slugs import slug_candidates
from app.services.workspace import seed_company

router = APIRouter(tags=["account"])


@router.get("/me", response_model=MeOut)
def me(user: AuthUser = Depends(current_user), db: Session = Depends(get_db)):
    """Who is logged in and which companies they belong to. The frontend calls this
    right after login: an empty `companies` list means 'show the create-company step'."""
    claim_invites(db, user)  # a teammate invited this email address before the person signed up
    rows = db.execute(
        select(Company, CompanyMember.role)
        .join(CompanyMember, CompanyMember.company_id == Company.id)
        .where(CompanyMember.user_id == user.id)
        .order_by(Company.created_at)
    ).all()
    return MeOut(
        user=UserOut(id=user.id, email=user.email),
        companies=[CompanyOut(id=c.id, name=c.name, slug=c.slug, role=role) for c, role in rows],
    )


@router.post("/companies", response_model=CompanyOut, status_code=201)
def create_company(payload: CompanyCreate, user: AuthUser = Depends(current_user), db: Session = Depends(get_db)):
    """Create a company and make the caller its owner."""
    for slug in slug_candidates(payload.name):
        company = Company(name=payload.name, slug=slug)
        try:
            db.add(company)
            db.flush()  # assigns the id; a taken slug fails here
            who = (payload.your_name or "").strip() or name_from_email(user.email)
            db.add(CompanyMember(company_id=company.id, user_id=user.id, role="owner", display_name=who[:60], email=(user.email or "").lower() or None))
            db.flush()  # a deleted user fails here (company_members_user_id_fkey), before anything else is written
            seed_company(db, company, user.id)
            audit(db, company.id, user.id, who[:60], "team", "Created the workspace", company.name)
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
            if constraint == "companies_slug_key":
                continue  # someone already has this slug: try the next candidate
            if constraint == "company_members_user_id_fkey":
                # a valid token for a user that was deleted since it was issued
                raise api_error(401, "user_not_found", "This account no longer exists.")
            raise
        return CompanyOut(id=company.id, name=company.name, slug=company.slug, role="owner")
    raise api_error(409, "slug_taken", "Could not find a free address name for that company. Try another name.")
