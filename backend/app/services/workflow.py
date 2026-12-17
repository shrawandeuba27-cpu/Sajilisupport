"""Everything an agent can do to a conversation. Each function changes the message, writes the
activity line the conversation shows and the audit entry the Settings > Audit trail shows, and leaves
the commit to the caller.

Both the product screens (routers/inbox.py) and the original support-label endpoint
(routers/messages.py) go through here, so the two label sets never drift apart.
"""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.deps import Tenant, api_error
from app.models.company import CompanyMember
from app.models.correction import Correction
from app.models.message import Message
from app.models.workspace import IssueCluster, MessageNote, MessageReply
from app.services import outbound
from app.services.audit import activity, audit
from app.services.rules import pick_cluster, render_reply, team_for
from app.services.ui import REVERSE_ALIAS, UI_CATEGORIES, ui_category_for, urgency_from_title, urgency_title
from app.services.workspace import get_clusters, get_settings
from app.taxonomy import Category, Urgency


def _now() -> datetime:
    return datetime.now(timezone.utc)


def ref(m: Message) -> str:
    return f"MSG-{m.number}"


def _name(ctx: Tenant) -> str:
    return ctx.name or "Someone"


def _log(db: Session, ctx: Tenant, m: Message, text: str, audit_text: tuple[str, str] | None = None) -> None:
    activity(db, m.company_id, m.id, text, _name(ctx))
    if audit_text:
        audit(db, m.company_id, ctx.user.id, _name(ctx), "message", audit_text[0], audit_text[1])


# --- replies ----------------------------------------------------------------------------------------
def reply(db: Session, ctx: Tenant, m: Message, text: str, resolve: bool = False, group: bool = False, quiet_audit: bool = False) -> dict:
    """Send a reply. For a conversation from a connected platform the reply goes out through that platform.
    If it could not be sent, nothing about the conversation changes except an activity line.
    Returns {"delivery": ..., "error": ...}."""
    delivery, error = outbound.deliver_reply(db, m, text)
    if delivery in ("failed", "window_closed"):
        why = "the 24 hour reply window is closed" if delivery == "window_closed" else (error or "the platform refused it")
        activity(db, m.company_id, m.id, f"Reply NOT sent: {why}", _name(ctx))
        return {"delivery": delivery, "error": error or why}

    now = _now()
    db.add(MessageReply(company_id=m.company_id, message_id=m.id, body=text, by_user=ctx.user.id, by_name=_name(ctx), kind="group_reply" if group else "reply", delivery=delivery))
    if m.owner_user_id is None:
        m.owner_user_id = ctx.user.id
        m.owner_team = None
    if m.first_reply_at is None:
        m.first_reply_at = now
    m.handled_by, m.handled_at = ctx.user.id, now
    if resolve:
        m.status, m.resolved_at = "resolved", now
    else:
        m.status = "pending"
    label = "Reply sent (group reply)" if group else ("Reply sent and resolved" if resolve else "Reply sent")
    if delivery == "sent":
        label += " to the customer's " + m.channel
    activity(db, m.company_id, m.id, label, _name(ctx))
    if not quiet_audit:
        audit(db, m.company_id, ctx.user.id, _name(ctx), "message", "Reply sent and resolved" if resolve else "Reply sent", ref(m))
    return {"delivery": delivery, "error": None}


def bulk_reply(db: Session, ctx: Tenant, messages: list[Message], cluster: IssueCluster, resolve: bool = False) -> list[dict]:
    """One saved reply per conversation, each addressed to that customer by first name."""
    results = []
    sent = 0
    for m in messages:
        text = render_reply(cluster.reply_template, (m.context or {}).get("customer", {}).get("name"))
        if not text.strip():
            results.append({"id": ref(m), "ok": False, "delivery": None, "error": "This issue has no reply text."})
            continue
        outcome = reply(db, ctx, m, text, resolve=resolve, group=True, quiet_audit=True)
        ok = outcome["delivery"] not in ("failed", "window_closed")
        sent += ok
        results.append({"id": ref(m), "ok": ok, **outcome})
    audit(db, ctx.company_id, ctx.user.id, _name(ctx), "message", "Group reply sent", f"{sent} conversations, {cluster.name}")
    return results


# --- ownership -----------------------------------------------------------------------------------
def assign(db: Session, ctx: Tenant, m: Message, owner: CompanyMember | None) -> None:
    if ctx.role == "agent" and (owner is None and m.owner_user_id != ctx.user.id or owner is not None and owner.user_id != ctx.user.id):
        raise api_error(403, "forbidden", "Agents can take a conversation for themselves. Ask a manager to assign it to someone else.")
    m.owner_user_id = owner.user_id if owner else None
    m.owner_team = None
    if owner and m.status == "new":
        m.status = "open"
    text = f"Assigned to {owner.display_name}" if owner else "Unassigned"
    _log(db, ctx, m, text, (text, ref(m)))


def escalate(db: Session, ctx: Tenant, m: Message, team: str) -> None:
    m.team, m.escalated, m.owner_team, m.owner_user_id, m.status = team, True, team, None, "open"
    _log(db, ctx, m, f"Escalated to {team}", ("Escalated", f"{ref(m)} to {team}"))


# --- labels ---------------------------------------------------------------------------------------
def confirm_label(db: Session, ctx: Tenant, m: Message) -> None:
    m.label_confirmed = True
    _log(db, ctx, m, "Label confirmed", ("Confirmed label", ref(m)))


def correct(
    db: Session,
    ctx: Tenant,
    m: Message,
    *,
    ui_category: str | None = None,
    urgency: Urgency | None = None,
    team: str | None = None,
    support_category: Category | None = None,
    always_record: bool = False,
    default_urgency: bool = True,
) -> Correction | None:
    """An agent fixes what the system decided. The first system answer is kept forever (original_*),
    so Model QA and retraining can see exactly where the system was wrong.

    A correction in the product categories updates the support label too when the two correspond one to
    one (app/services/ui.py REVERSE_ALIAS). A correction in the support labels updates the product
    category through the company's mapping."""
    cfg = get_settings(db, m.company_id)
    if ui_category is not None and ui_category not in UI_CATEGORIES:
        raise api_error(422, "unknown_category", f"Unknown category: {ui_category}")
    if support_category is not None and ui_category is None:
        ui_category = ui_category_for(support_category, cfg.ui_category_map)
    if ui_category is not None and support_category is None:
        support_category = REVERSE_ALIAS.get(ui_category)

    current_ui = m.ui_category or ui_category_for(m.predicted_category, cfg.ui_category_map)
    category_changes = ui_category is not None and ui_category != current_ui
    support_changes = support_category is not None and support_category != m.predicted_category

    if urgency is not None and not category_changes and current_ui == "Fraud-Safety" and urgency != Urgency.CRITICAL:
        raise api_error(422, "locked_category", "Fraud-Safety is always Critical. It cannot be lowered.")

    first = db.scalars(select(Correction).where(Correction.message_id == m.id).order_by(Correction.created_at, Correction.id).limit(1)).first()
    original_category = first.original_category if first else m.predicted_category
    original_urgency = first.original_urgency if first else m.predicted_urgency
    original_ui = first.original_ui_category if first and first.original_ui_category else current_ui

    explicit_urgency = urgency  # what the agent chose; a default filled in below is not a human label
    notes: list[str] = []
    if category_changes:
        m.original_ui_category = m.original_ui_category or current_ui
        m.ui_category = ui_category
        m.corrected = True
        m.label_confirmed = False
        entry = next((t for t in cfg.taxonomy if t["name"] == ui_category), None)
        if urgency is None and entry and default_urgency:  # the product screens reset to the category's default
            urgency = Urgency(str(entry["urgency"]).lower())
        m.team = team or (entry["team"] if entry else m.team)
        clusters = get_clusters(db, m.company_id)
        cluster = pick_cluster(clusters, ui_category, m.raw_text)
        if cluster:
            m.issue_id = cluster.id
            m.suggested_reply = render_reply(cluster.reply_template, (m.context or {}).get("customer", {}).get("name"))
        notes.append(f"category to {ui_category}")
    elif team:
        m.team = team
    if support_changes:
        m.predicted_category = support_category
    if team and not category_changes:
        notes.append(f"team to {team}")
    if urgency is not None and urgency != m.predicted_urgency:
        m.original_urgency = m.original_urgency or m.predicted_urgency
        m.predicted_urgency = urgency
        notes.append(f"urgency to {urgency_title(urgency)}")
    if not notes and not support_changes and not always_record:
        return None

    correction = Correction(
        message_id=m.id,
        company_id=m.company_id,
        original_category=original_category,
        corrected_category=support_category,
        original_urgency=original_urgency,
        corrected_urgency=explicit_urgency,
        original_ui_category=original_ui,
        corrected_ui_category=ui_category,
        corrected_by=ctx.user.id,
    )
    db.add(correction)
    _log(db, ctx, m, ("Corrected: " + ", ".join(notes)) if notes else "Labels reviewed", ("Corrected classification" if notes else "Reviewed labels", ref(m)))
    return correction


def set_fraud(db: Session, ctx: Tenant, m: Message, state: str) -> None:
    if m.fraud_status is None:
        raise api_error(409, "not_flagged", "This conversation has no fraud flag to review.")
    m.fraud_status = state
    _log(db, ctx, m, "Fraud flag marked safe" if state == "safe" else "Fraud confirmed", ("Marked as safe" if state == "safe" else "Confirmed fraud", ref(m)))


def resolve(db: Session, ctx: Tenant, m: Message) -> None:
    now = _now()
    m.status, m.resolved_at, m.handled_by, m.handled_at = "resolved", now, ctx.user.id, now
    _log(db, ctx, m, "Resolved", ("Resolved", ref(m)))


def add_note(db: Session, ctx: Tenant, m: Message, text: str) -> None:
    db.add(MessageNote(company_id=m.company_id, message_id=m.id, body=text, by_user=ctx.user.id, by_name=_name(ctx)))
    _log(db, ctx, m, "Note added")


# --- undo ----------------------------------------------------------------------------------------------
def restore(db: Session, ctx: Tenant, m: Message, snap: dict, members: dict[uuid.UUID, CompanyMember]) -> None:
    """Put back fields from an earlier look at the message (the Undo button). Only workflow fields can be
    restored; the customer's text and anything already sent to a platform can not."""
    if "status" in snap:
        status = snap["status"].lower()
        if status not in ("new", "open", "pending", "resolved"):
            raise api_error(422, "bad_status", "Unknown status.")
        if status != "resolved" and m.status == "resolved":
            m.resolved_at = None
            if m.handled_by == ctx.user.id:
                m.handled_by = m.handled_at = None
        m.status = status
    if "owner_id" in snap:
        oid = uuid.UUID(snap["owner_id"]) if snap["owner_id"] else None
        if oid and oid not in members:
            raise api_error(422, "unknown_member", "That person is not on the team.")
        if ctx.role == "agent" and oid not in (None, ctx.user.id):
            raise api_error(403, "forbidden", "Agents can only hand a conversation back or keep it for themselves.")
        m.owner_user_id = oid
    if "owner_team" in snap:
        m.owner_team = snap["owner_team"]
    for key, attr in (("escalated", "escalated"), ("label_confirmed", "label_confirmed"), ("team", "team")):
        if key in snap:
            setattr(m, attr, snap[key])
    if "fraud" in snap:
        if snap["fraud"] not in (None, "flagged", "confirmed", "safe"):
            raise api_error(422, "bad_fraud_state", "Unknown fraud state.")
        m.fraud_status = snap["fraud"]
    if "category" in snap and snap["category"] in UI_CATEGORIES:
        m.ui_category = snap["category"]
        back = REVERSE_ALIAS.get(snap["category"])
        if back:
            m.predicted_category = back
    if "urgency" in snap:
        m.predicted_urgency = urgency_from_title(snap["urgency"])
    if "corrected" in snap:
        if snap["corrected"] is False and m.corrected:
            # the agent took the correction back, so it must not feed retraining
            db.execute(delete(Correction).where(Correction.message_id == m.id, Correction.corrected_by == ctx.user.id, Correction.created_at > _now() - timedelta(minutes=10)))
            m.original_ui_category = None
        m.corrected = snap["corrected"]
    _log(db, ctx, m, "Undid last action", ("Undid last action", "1 conversation"))
