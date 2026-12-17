"""Turns database rows into the message shape the screens use (names and casing match the frontend)."""

import uuid
from collections import defaultdict
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.company import CompanyMember
from app.models.message import Message
from app.models.workspace import CompanySettings, MessageActivity, MessageNote, MessageReply
from app.services.rules import mask_phone, team_for
from app.services.ui import ui_category_for, urgency_title

STATUS_TITLE = {"new": "New", "open": "Open", "pending": "Pending", "resolved": "Resolved"}


def _iso(d: datetime | None) -> str | None:
    return d.isoformat() if d else None


def _mins(start: datetime, end: datetime | None) -> int | None:
    return None if end is None else max(0, round((end - start).total_seconds() / 60))


def message_ref(number: int) -> str:
    return f"MSG-{number}"


def parse_ref(ref: str) -> int | None:
    if ref.upper().startswith("MSG-") and ref[4:].isdigit() and len(ref) <= 20:
        return int(ref[4:])
    return None


def messages_out(
    db: Session,
    rows: list[Message],
    cfg: CompanySettings,
    members: dict[uuid.UUID, CompanyMember],
    detail: bool = True,
) -> list[dict]:
    """One dict per message. With detail=True each also carries replies, notes and the activity timeline."""
    replies: dict = defaultdict(list)
    notes: dict = defaultdict(list)
    acts: dict = defaultdict(list)
    if detail and rows:
        ids = [m.id for m in rows]
        for r in db.scalars(select(MessageReply).where(MessageReply.message_id.in_(ids)).order_by(MessageReply.created_at, MessageReply.id)):
            replies[r.message_id].append({"at": _iso(r.created_at), "text": r.body, "by": r.by_name, "delivery": r.delivery, "kind": r.kind})
        for n in db.scalars(select(MessageNote).where(MessageNote.message_id.in_(ids)).order_by(MessageNote.created_at, MessageNote.id)):
            notes[n.message_id].append({"at": _iso(n.created_at), "text": n.body, "by": n.by_name})
        for a in db.scalars(select(MessageActivity).where(MessageActivity.message_id.in_(ids)).order_by(MessageActivity.id)):
            acts[a.message_id].append({"at": _iso(a.created_at), "text": a.text})

    mask = bool((cfg.privacy or {}).get("maskPhone"))

    def name_of(user_id):
        m = members.get(user_id) if user_id else None
        return m.display_name if m else None

    out = []
    for m in rows:
        ctx = m.context or {}
        customer = {"name": "Customer", "tier": "Regular customer", "orders": 0, **(ctx.get("customer") or {})}
        if customer.get("phone") and mask:
            customer["phone"] = mask_phone(customer["phone"])
        ui = m.ui_category or ui_category_for(m.predicted_category, cfg.ui_category_map)
        owner = name_of(m.owner_user_id) or (f"{m.owner_team} team" if m.owner_team else None)
        out.append(
            {
                "id": message_ref(m.number),
                "uuid": str(m.id),
                "cluster": m.issue_id,
                "category": ui,
                "supportCategory": m.predicted_category.value if m.predicted_category else None,
                "urgency": urgency_title(m.predicted_urgency) or "Low",
                "team": m.team or team_for(ui, cfg.taxonomy),
                "text": m.raw_text,
                "lang": m.lang or "English",
                "channel": m.channel,
                "kind": m.kind,
                "confidence": round(m.confidence_score, 2) if m.confidence_score is not None else 0.0,
                "modelVersion": m.model_version,
                "safetyOverride": m.safety_override_triggered,
                "customer": customer,
                "order": {"id": None, "provider": None, "hub": None, "courier": None, "dispatch": None, "amount": None, "status": None, **(ctx.get("order") or {})},
                "product": {"sku": None, "name": None, "seller": None, "price": None, **(ctx.get("product") or {})},
                "returnReason": ctx.get("returnReason"),
                "extra": ctx.get("extra") or {},
                "createdAt": _iso(m.created_at),
                "updatedAt": _iso(m.updated_at),
                "status": STATUS_TITLE[m.status],
                "owner": owner,
                "ownerId": str(m.owner_user_id) if m.owner_user_id else None,
                "handledBy": name_of(m.handled_by),
                "handledAt": _iso(m.handled_at),
                "escalated": m.escalated,
                "fraud": m.fraud_status,
                "fraudReasons": list(m.fraud_reasons or []),
                "corrected": m.corrected,
                "originalCategory": m.original_ui_category,
                "urgencyOriginal": urgency_title(m.original_urgency),
                "labelConfirmed": m.label_confirmed,
                "replies": replies.get(m.id, []),
                "resolveMins": _mins(m.created_at, m.resolved_at),
                "firstReplyMins": _mins(m.created_at, m.first_reply_at),
                "notes": notes.get(m.id, []),
                "reply": m.suggested_reply or "",
                "activity": acts.get(m.id, []),
            }
        )
    return out
