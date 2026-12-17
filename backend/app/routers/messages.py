import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import Tenant, api_error, tenant, work_access
from app.services import workflow
from app.models.message import Message
from app.schemas.message import CorrectionOut, CorrectionRequest, MessageOut
from app.taxonomy import Category, Urgency

router = APIRouter(prefix="/messages", tags=["messages"])


def _own_message(db: Session, ctx: Tenant, message_id: uuid.UUID, lock: bool = False) -> Message:
    """Load a message of the caller's company. A message of another company looks
    exactly like a message that does not exist."""
    query = select(Message).where(Message.id == message_id, Message.company_id == ctx.company_id)
    if lock:
        query = query.with_for_update()
    message = db.scalars(query).first()
    if message is None:
        raise api_error(404, "message_not_found", "Message not found.")
    return message


@router.get("", response_model=list[MessageOut])
def list_messages(
    limit: int = Query(50, ge=1, le=100),
    before: datetime | None = Query(None, description="Only messages created before this time. Use the created_at of the last message you have to load older ones."),
    urgency: Urgency | None = None,
    category: Category | None = None,
    ctx: Tenant = Depends(tenant),
    db: Session = Depends(get_db),
):
    """The company's messages, newest first (the Live Inbox list)."""
    query = select(Message).where(Message.company_id == ctx.company_id)
    if before is not None:
        if before.tzinfo is None:
            before = before.replace(tzinfo=timezone.utc)
        query = query.where(Message.created_at < before)
    if urgency is not None:
        query = query.where(Message.predicted_urgency == urgency)
    if category is not None:
        query = query.where(Message.predicted_category == category)
    query = query.order_by(Message.created_at.desc(), Message.id.desc()).limit(limit)
    return db.scalars(query).all()


@router.get("/{message_id}", response_model=MessageOut)
def get_message(message_id: uuid.UUID, ctx: Tenant = Depends(tenant), db: Session = Depends(get_db)):
    return _own_message(db, ctx, message_id)


@router.post("/correct", response_model=CorrectionOut)
def correct_message(payload: CorrectionRequest, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    """An agent submits a correction. We store both the system's original guess and the
    corrected value, then update the live message record.

    The corrections table is what future retraining jobs read from (see ml/).
    """
    message = _own_message(db, ctx, payload.message_id, lock=True)
    # Shared with the product screens: the first system answer is kept in original_*, and the
    # product category follows the support label through the company's mapping.
    correction = workflow.correct(
        db, ctx, message,
        support_category=payload.corrected_category,
        urgency=payload.corrected_urgency,
        always_record=True,
        default_urgency=False,  # this endpoint only changes what the caller sends
    )
    db.commit()
    db.refresh(correction)
    return CorrectionOut(status="saved", correction_id=correction.id)
