"""Who gets a new conversation (Settings > Routing > Assignment)."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.company import CompanyMember
from app.models.message import Message
from app.services.workspace import get_settings

# People who work conversations. Viewers never get work. Admins only when nobody else can take it.
_FIRST_CHOICE = ("manager", "agent")
_FALLBACK = ("owner", "admin")


def eligible(db: Session, company_id: uuid.UUID) -> list[CompanyMember]:
    people = list(db.scalars(select(CompanyMember).where(CompanyMember.company_id == company_id).order_by(CompanyMember.created_at, CompanyMember.user_id)))
    chosen = [m for m in people if m.role in _FIRST_CHOICE]
    return chosen or [m for m in people if m.role in _FALLBACK]


def pick_owner(db: Session, company_id: uuid.UUID, mode: str) -> tuple[CompanyMember | None, str]:
    """Returns (member or None, short reason). 'manual' leaves the conversation unassigned."""
    if mode == "manual":
        return None, ""
    people = eligible(db, company_id)
    if not people:
        return None, ""
    if mode == "least-open":
        counts = dict(
            db.execute(
                select(Message.owner_user_id, func.count())
                .where(Message.company_id == company_id, Message.status.in_(("new", "open", "pending")), Message.owner_user_id.is_not(None))
                .group_by(Message.owner_user_id)
            ).all()
        )
        # fewest open first; the person who joined first wins a tie
        best = min(people, key=lambda m: (counts.get(m.user_id, 0), people.index(m)))
        return best, "least open tickets"
    # round robin: the person after the one who got the previous auto-assigned conversation
    last = db.scalars(
        select(Message.owner_user_id)
        .where(Message.company_id == company_id, Message.owner_user_id.in_([m.user_id for m in people]))
        .order_by(Message.created_at.desc(), Message.number.desc())
        .limit(1)
    ).first()
    ids = [m.user_id for m in people]
    nxt = (ids.index(last) + 1) % len(ids) if last in ids else 0
    return people[nxt], "round robin"


def auto_assign(db: Session, company_id: uuid.UUID, message: Message) -> str | None:
    """Assign `message` by the company's mode. Returns the activity text, or None if left unassigned."""
    mode = get_settings(db, company_id).sla.get("assignMode", "manual")
    member, why = pick_owner(db, company_id, mode)
    if member is None:
        return None
    message.owner_user_id = member.user_id
    message.status = "open"
    return f"Assigned to {member.display_name} ({why})"
