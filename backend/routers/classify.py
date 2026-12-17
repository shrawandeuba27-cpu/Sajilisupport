from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import Tenant, work_access
from app.schemas.message import ClassifyRequest, ClassifyResponse, MessageOut
from app.services.ingest import Inbound, ingest

router = APIRouter(prefix="/classify", tags=["classify"])

KNOWN_CHANNELS = {"Storefront widget", "Marketplace API", "WhatsApp", "Messenger", "Instagram", "Viber", "Facebook", "TikTok"}


@router.post("", response_model=ClassifyResponse)
def classify(payload: ClassifyRequest, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    """Classify one message and store it in the inbox. This is the same pipeline every channel uses
    (app/services/ingest.py): classifier, safety override, company keyword rules, issue, assignment."""
    channel = payload.channel if payload.channel in KNOWN_CHANNELS else "Marketplace API"
    message, _ = ingest(db, ctx.company_id, Inbound(text=payload.text, channel=channel, context=payload.context))
    db.commit()
    db.refresh(message)
    out = MessageOut.model_validate(message)
    return ClassifyResponse(**out.model_dump(), number=message.number, message_id=message.id)
