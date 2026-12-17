"""The Live Inbox: reading conversations and everything an agent can do to one."""

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import Tenant, api_error, tenant, work_access
from app.models.company import CompanyMember
from app.models.message import Message
from app.services import workflow
from app.services.ingest import decide
from app.services.serialize import messages_out, parse_ref
from app.services.ui import UI_CATEGORIES, urgency_from_title
from app.services.workspace import get_clusters, get_settings, members_by_id
from app.taxonomy import CATEGORY_TEAM_MAP, Urgency

router = APIRouter(prefix="/inbox", tags=["inbox"])

POLL_OVERLAP = timedelta(seconds=10)  # a poll also re-sends changes from the last 10 seconds, so none are missed
URGENCY_TITLES = "^(Critical|High|Medium|Low)$"


def _text(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("write something first")
    if "\x00" in value:
        raise ValueError("text contains a NUL character")
    return value


# ---- request bodies ------------------------------------------------------------------------------
class ReplyIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    resolve: bool = False

    _clean = field_validator("text")(lambda cls, v: _text(v))


class BulkReplyIn(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=200)
    issue_id: str = Field(min_length=1, max_length=60)
    resolve: bool = False


class AssignIn(BaseModel):
    owner_id: uuid.UUID | None = None


class TeamIn(BaseModel):
    team: str = Field(min_length=1, max_length=60)


class CorrectIn(BaseModel):
    category: str | None = None
    urgency: str | None = Field(default=None, pattern=URGENCY_TITLES)
    team: str | None = Field(default=None, min_length=1, max_length=60)


class FraudIn(BaseModel):
    state: str = Field(pattern="^(safe|confirmed)$")


class FraudRiskIn(BaseModel):
    risk: str = Field(pattern="^(Low|Flagged|Confirmed|Safe)$")


class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)

    _clean = field_validator("text")(lambda cls, v: _text(v))


class RestoreIn(BaseModel):
    status: str | None = None
    owner_id: uuid.UUID | None = None
    owner_team: str | None = None
    escalated: bool | None = None
    fraud: str | None = None
    label_confirmed: bool | None = None
    team: str | None = None
    category: str | None = None
    urgency: str | None = Field(default=None, pattern=URGENCY_TITLES)
    corrected: bool | None = None


class PreviewIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)

    _clean = field_validator("text")(lambda cls, v: _text(v))


# ---- helpers ---------------------------------------------------------------------------------------
def _find(db: Session, ctx: Tenant, ref: str, lock: bool) -> Message:
    number = parse_ref(ref)
    query = select(Message).where(Message.company_id == ctx.company_id, Message.number == number if number is not None else Message.number == -1)
    if lock:
        query = query.with_for_update()
    message = db.scalars(query).first()
    if message is None:
        raise api_error(404, "message_not_found", "No such conversation.")
    return message


def _one(db: Session, ctx: Tenant, message: Message) -> dict:
    db.flush()
    db.refresh(message)
    out = messages_out(db, [message], get_settings(db, ctx.company_id), members_by_id(db, ctx.company_id))[0]
    db.commit()
    return out


def _member(db: Session, ctx: Tenant, user_id: uuid.UUID) -> CompanyMember:
    member = db.get(CompanyMember, (ctx.company_id, user_id))
    if member is None:
        raise api_error(422, "unknown_member", "That person is not on the team.")
    return member


# ---- reading ---------------------------------------------------------------------------------------
@router.get("/messages")
def list_messages(
    days: int = 14,
    limit: int = 2000,
    updated_after: datetime | None = None,
    ctx: Tenant = Depends(tenant),
    db: Session = Depends(get_db),
):
    """Conversations for the screens, newest first. `updated_after` returns only what changed since then."""
    days = max(1, min(days, 90))
    limit = max(1, min(limit, 5000))
    now = datetime.now(timezone.utc)
    query = select(Message).where(Message.company_id == ctx.company_id)
    if updated_after is not None:
        if updated_after.tzinfo is None:
            updated_after = updated_after.replace(tzinfo=timezone.utc)
        query = query.where(Message.updated_at > updated_after - POLL_OVERLAP).order_by(Message.updated_at.desc())
    else:
        query = query.where(Message.created_at >= now - timedelta(days=days)).order_by(Message.created_at.desc(), Message.number.desc())
    rows = list(db.scalars(query.limit(limit + 1)))
    truncated = len(rows) > limit
    rows = rows[:limit]
    out = messages_out(db, rows, get_settings(db, ctx.company_id), members_by_id(db, ctx.company_id))
    return {"messages": out, "serverTime": now.isoformat(), "truncated": truncated}


@router.get("/messages/{ref}")
def get_message(ref: str, ctx: Tenant = Depends(tenant), db: Session = Depends(get_db)):
    return _one(db, ctx, _find(db, ctx, ref, lock=False))


@router.post("/preview")
def preview(body: PreviewIn, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    """What the system would decide about this text. Nothing is stored."""
    cfg = get_settings(db, ctx.company_id)
    d = decide(cfg, get_clusters(db, ctx.company_id), body.text)
    team = next((t["team"] for t in cfg.taxonomy if t["name"] == d.ui), None)
    return {
        "category": d.ui,
        "supportCategory": d.category.value,
        "urgency": d.urgency.value.title(),
        "team": team or CATEGORY_TEAM_MAP[d.category],
        "cluster": d.cluster.id if d.cluster else None,
        "confidence": 1.0 if d.override else round(d.result["confidence_score"], 2),
        "safetyOverride": d.override,
        "keyword": d.keyword,
    }


# ---- actions -----------------------------------------------------------------------------------------
@router.post("/messages/{ref}/open")
def open_message(ref: str, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    m = _find(db, ctx, ref, lock=True)
    if m.status == "new":
        m.status = "open"
        if m.owner_user_id is None:
            m.owner_user_id = ctx.user.id
            m.owner_team = None
        workflow.activity(db, m.company_id, m.id, f"Opened by {ctx.name}", ctx.name)
    return _one(db, ctx, m)


@router.post("/messages/{ref}/reply")
def reply(ref: str, body: ReplyIn, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    m = _find(db, ctx, ref, lock=True)
    outcome = workflow.reply(db, ctx, m, body.text, resolve=body.resolve)
    if outcome["delivery"] in ("failed", "window_closed"):
        db.commit()  # keep the activity line that says it was not sent
        if outcome["delivery"] == "window_closed":
            raise api_error(409, "window_closed", "The 24 hour reply window for this customer is closed. Nothing was sent.")
        raise api_error(502, "reply_failed", f"The platform did not accept the reply: {outcome['error']}")
    return {"message": _one(db, ctx, m), "delivery": {"status": outcome["delivery"], "error": outcome["error"]}}


@router.post("/messages/bulk-reply")
def bulk_reply(body: BulkReplyIn, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    clusters = {c.id: c for c in get_clusters(db, ctx.company_id)}
    cluster = clusters.get(body.issue_id)
    if cluster is None:
        raise api_error(404, "issue_not_found", "No such issue.")
    numbers = {parse_ref(r): r for r in body.ids}
    numbers.pop(None, None)
    rows = list(db.scalars(select(Message).where(Message.company_id == ctx.company_id, Message.number.in_(list(numbers))).order_by(Message.number).with_for_update()))
    found = {m.number for m in rows}
    results = workflow.bulk_reply(db, ctx, rows, cluster, resolve=body.resolve)
    missing = [{"id": ref, "ok": False, "delivery": None, "error": "not_found"} for n, ref in numbers.items() if n not in found]
    db.flush()
    for m in rows:
        db.refresh(m)
    messages = messages_out(db, rows, get_settings(db, ctx.company_id), members_by_id(db, ctx.company_id)) if rows else []
    db.commit()
    return {"results": results + missing, "messages": messages}


@router.post("/messages/{ref}/assign")
def assign(ref: str, body: AssignIn, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    m = _find(db, ctx, ref, lock=True)
    workflow.assign(db, ctx, m, _member(db, ctx, body.owner_id) if body.owner_id else None)
    return _one(db, ctx, m)


@router.post("/messages/{ref}/escalate")
def escalate(ref: str, body: TeamIn, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    m = _find(db, ctx, ref, lock=True)
    workflow.escalate(db, ctx, m, body.team.strip())
    return _one(db, ctx, m)


@router.post("/messages/{ref}/team")
def set_team(ref: str, body: TeamIn, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    m = _find(db, ctx, ref, lock=True)
    m.team = body.team.strip()
    workflow._log(db, ctx, m, f"Team set to {m.team}", ("Changed team", f"{workflow.ref(m)} to {m.team}"))
    return _one(db, ctx, m)


@router.post("/messages/{ref}/confirm-label")
def confirm_label(ref: str, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    m = _find(db, ctx, ref, lock=True)
    workflow.confirm_label(db, ctx, m)
    return _one(db, ctx, m)


@router.post("/messages/{ref}/correct")
def correct(ref: str, body: CorrectIn, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    if body.category is None and body.urgency is None and body.team is None:
        raise api_error(422, "nothing_to_correct", "Send a category, urgency or team.")
    if body.category is not None and body.category not in UI_CATEGORIES:
        raise api_error(422, "unknown_category", f"Unknown category: {body.category}")
    m = _find(db, ctx, ref, lock=True)
    workflow.correct(db, ctx, m, ui_category=body.category, urgency=urgency_from_title(body.urgency) if body.urgency else None, team=body.team)
    return _one(db, ctx, m)


@router.post("/messages/{ref}/fraud")
def fraud(ref: str, body: FraudIn, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    m = _find(db, ctx, ref, lock=True)
    workflow.set_fraud(db, ctx, m, body.state)
    return _one(db, ctx, m)


@router.post("/messages/{ref}/fraud-risk")
def fraud_risk(ref: str, body: FraudRiskIn, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    m = _find(db, ctx, ref, lock=True)
    if body.risk == "Low":
        m.fraud_status = None
    else:
        m.fraud_status = body.risk.lower()
        if not m.fraud_reasons:
            m.fraud_reasons = ["Set by an agent"]
    workflow._log(db, ctx, m, f"Fraud risk set to {body.risk}", ("Changed fraud risk", f"{workflow.ref(m)} to {body.risk}"))
    return _one(db, ctx, m)


@router.post("/messages/{ref}/resolve")
def resolve(ref: str, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    m = _find(db, ctx, ref, lock=True)
    workflow.resolve(db, ctx, m)
    return _one(db, ctx, m)


@router.post("/messages/{ref}/notes")
def add_note(ref: str, body: NoteIn, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    m = _find(db, ctx, ref, lock=True)
    workflow.add_note(db, ctx, m, body.text)
    return _one(db, ctx, m)


@router.post("/messages/{ref}/restore")
def restore(ref: str, body: RestoreIn, ctx: Tenant = Depends(work_access), db: Session = Depends(get_db)):
    m = _find(db, ctx, ref, lock=True)
    snap = body.model_dump(exclude_unset=True)
    if "owner_id" in snap and snap["owner_id"] is not None:
        snap["owner_id"] = str(snap["owner_id"])
    workflow.restore(db, ctx, m, snap, members_by_id(db, ctx.company_id))
    return _one(db, ctx, m)
