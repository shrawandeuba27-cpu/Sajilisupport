"""One pipeline for every message, whichever way it arrives (the app's own /classify, a connected
channel, a partner's API call). It classifies, applies the company's rules, groups the message into
an issue cluster, assigns it, and stores it with an activity timeline.

What this file does NOT decide: the category and urgency themselves. That is classify_message()
(the keyword stub today, your trained model later). Everything after that is the company's own
configuration.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.message import Message
from app.services import assignment
from app.services.audit import activity
from app.services.classifier import classify_message, model_version
from app.services.rules import detect_language, final_urgency, pick_cluster, render_reply, team_for
from app.services.safety_rules import apply_safety_override
from app.services.ui import ui_category_for
from app.services.workspace import get_clusters, get_settings
from app.taxonomy import CATEGORY_TEAM_MAP

MAX_CONTEXT_BYTES = 8000
_SCALAR = (str, int, float, bool)

_CUSTOMER_KEYS = ("name", "tier", "orders", "phone", "id")
_ORDER_KEYS = ("id", "provider", "hub", "courier", "dispatch", "amount", "status")
_PRODUCT_KEYS = ("sku", "name", "seller", "price")


@dataclass
class Inbound:
    text: str
    channel: str = "Marketplace API"  # the label shown on screen
    kind: str = "dm"  # dm | comment
    external_id: str | None = None  # the platform's own id: the same id twice is stored once
    source_connection_id: str | None = None
    sender_id: str | None = None
    sender_name: str | None = None
    sender_phone: str | None = None
    context: dict = field(default_factory=dict)  # may hold customer / order / product / returnReason / extra
    sent_at: datetime | None = None
    received_note: str | None = None  # e.g. "message wamid.ABC", added to the first activity line


def _clip(v, n=200):
    return v[:n] if isinstance(v, str) else v


def _pick(d, keys):
    return {k: _clip(d[k]) for k in keys if isinstance(d, dict) and k in d and isinstance(d[k], _SCALAR)}


def clean_context(ctx: dict) -> dict:
    """Keep only the context fields the screens know, with plain values, and cap the size.
    Partners send free-form context; none of it is allowed to become a way to stuff the database."""
    out: dict = {}
    if isinstance(ctx.get("customer"), dict):
        out["customer"] = _pick(ctx["customer"], _CUSTOMER_KEYS)
    if isinstance(ctx.get("order"), dict):
        out["order"] = _pick(ctx["order"], _ORDER_KEYS)
    if isinstance(ctx.get("product"), dict):
        out["product"] = _pick(ctx["product"], _PRODUCT_KEYS)
    if isinstance(ctx.get("returnReason"), str):
        out["returnReason"] = ctx["returnReason"][:80]
    if isinstance(ctx.get("extra"), dict):
        out["extra"] = {str(k)[:60]: _clip(v) for k, v in list(ctx["extra"].items())[:20] if isinstance(v, _SCALAR)}
    import json

    if len(json.dumps(out, ensure_ascii=False)) > MAX_CONTEXT_BYTES:
        out.pop("extra", None)
    return out


def _arrival_time(sent_at: datetime | None) -> datetime:
    now = datetime.now(timezone.utc)
    if sent_at is None:
        return now
    if sent_at.tzinfo is None:
        sent_at = sent_at.replace(tzinfo=timezone.utc)
    # A platform's clock can be wrong. Never in the future, never absurdly old.
    return max(min(sent_at, now), now - timedelta(days=30))


@dataclass
class Decision:
    """What the system decides about a piece of text, before anything is stored."""

    result: dict  # the raw classifier answer
    category: object  # support label (after the safety override)
    urgency: object
    override: bool
    ui: str
    keyword: str | None
    cluster: object


def decide(cfg, clusters, text: str) -> Decision:
    result = classify_message(text)
    category, urgency, override = apply_safety_override(text, result["category"], result["urgency"])
    if override:
        ui = "Fraud-Safety"
    else:
        ui = result.get("ui_category") or ui_category_for(category, cfg.ui_category_map)
    urgency, keyword = final_urgency(urgency, ui, cfg.taxonomy, cfg.keywords, text)
    return Decision(result, category, urgency, override, ui, keyword, pick_cluster(clusters, ui, text))


def ingest(db: Session, company_id: uuid.UUID, inb: Inbound) -> tuple[Message, bool]:
    """Classify and store one message. Returns (message, created). created is False when this
    (connection, external id) was already stored: the caller should not process it again.
    The caller commits."""
    if inb.source_connection_id and inb.external_id:
        existing = db.scalars(
            select(Message).where(Message.source_connection_id == inb.source_connection_id, Message.external_id == inb.external_id)
        ).first()
        if existing:
            return existing, False

    cfg = get_settings(db, company_id)
    clusters = get_clusters(db, company_id)
    d = decide(cfg, clusters, inb.text)
    category, urgency, override, ui, keyword, cluster, result = d.category, d.urgency, d.override, d.ui, d.keyword, d.cluster, d.result

    ctx = clean_context(inb.context)
    customer = dict(ctx.get("customer") or {})
    if inb.sender_name and not customer.get("name"):
        customer["name"] = inb.sender_name[:120]
    if inb.sender_phone and not customer.get("phone"):
        customer["phone"] = inb.sender_phone[:40]
    if inb.sender_id and not customer.get("id"):
        customer["id"] = inb.sender_id[:120]
    if customer:
        ctx["customer"] = customer

    fraud_reasons: list[str] = []
    if override:
        fraud_reasons.append("Contains a safety keyword from the deterministic list")
    elif ui == "Fraud-Safety":
        fraud_reasons.append("Labelled Fraud-Safety")
    if keyword and ui == "Fraud-Safety" and not override:
        fraud_reasons.append(f"Contains the urgency keyword '{keyword}'")

    created_at = _arrival_time(inb.sent_at)
    message = Message(
        company_id=company_id,
        raw_text=inb.text,
        clean_text=result["clean_text"],
        predicted_category=category,
        predicted_urgency=urgency,
        confidence_score=1.0 if override else result["confidence_score"],
        routed_team=CATEGORY_TEAM_MAP[category],
        safety_override_triggered=override,
        ui_category=ui,
        team=team_for(ui, cfg.taxonomy),
        channel=inb.channel,
        kind=inb.kind,
        lang=detect_language(inb.text),
        issue_id=cluster.id if cluster else None,
        context=ctx,
        suggested_reply=render_reply(cluster.reply_template, customer.get("name")) if cluster else None,
        model_version="safety-override" if override else model_version(),
        source_connection_id=inb.source_connection_id,
        external_id=inb.external_id,
        sender_id=inb.sender_id,
        fraud_status="flagged" if fraud_reasons else None,
        fraud_reasons=fraud_reasons,
        status="new",
        created_at=created_at,
    )
    try:
        with db.begin_nested():  # a savepoint: a repeat delivery must not poison the whole transaction
            db.add(message)
            db.flush()
    except IntegrityError as exc:
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        if constraint == "messages_source_external_key":
            existing = db.scalars(
                select(Message).where(Message.source_connection_id == inb.source_connection_id, Message.external_id == inb.external_id)
            ).first()
            if existing:
                return existing, False
        raise

    activity(db, company_id, message.id, f"Received via {inb.channel}" + (f" ({inb.received_note})" if inb.received_note else ""), None)
    how = "safety override" if override else model_version()
    activity(db, company_id, message.id, f"Classified as {ui} ({round(message.confidence_score * 100)}% confidence, {how})", None)
    if keyword and not override:
        activity(db, company_id, message.id, f"Urgency rule matched the word '{keyword}'", None)
    note = assignment.auto_assign(db, company_id, message)
    if note:
        activity(db, company_id, message.id, note, None)
    db.flush()
    return message, True
