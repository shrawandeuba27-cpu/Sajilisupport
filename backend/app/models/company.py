import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Uuid, func

from app.core.database import Base


class Company(Base):
    """Each customer of SajiloSupport is a Company (tenant).

    Every other table carries a company_id. No query should ever cross company
    boundaries: see README 'Design notes'.
    """

    __tablename__ = "companies"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    slug = Column(String, unique=True, nullable=False, index=True)
    # data-retention: raw messages older than this should get their PII stripped
    # (the job that does this is not built yet)
    data_retention_days = Column(Integer, nullable=False, default=90)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class CompanyMember(Base):
    """Links a Supabase Auth user (auth.users.id) to a company."""

    __tablename__ = "company_members"

    company_id = Column(Uuid, ForeignKey("companies.id"), primary_key=True)
    # No ORM ForeignKey here: auth.users belongs to Supabase, not to our metadata.
    user_id = Column(Uuid, primary_key=True, index=True)
    role = Column(String, nullable=False, default="agent")  # owner | admin | manager | agent | viewer
    display_name = Column(String, nullable=False)
    email = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class CompanyInvite(Base):
    """Someone invited by email who has not signed up (or not joined) yet."""

    __tablename__ = "company_invites"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id = Column(Uuid, ForeignKey("companies.id"), nullable=False, index=True)
    email = Column(String, nullable=False)
    role = Column(String, nullable=False, default="agent")
    invited_by = Column(Uuid, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
