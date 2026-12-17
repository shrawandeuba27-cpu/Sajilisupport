"""What the server remembers about alerts: who acknowledged or snoozed what, signal owners and notes,
investigations, and what happened after an action. The alert RULES are evaluated in the browser."""

import re
import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import Tenant, api_error, manage_access
from app.models.company import CompanyMember
from app.models.workspace import AlertState, IssueCluster, Investigation, Outcome, SignalNote, SignalState
from app.services.audit import audit
from app.services.workspace import members_by_id

router = APIRouter(tags=["alerts"])

KEY = re.compile(r"^[A-Za-z0-9:_.\-]{1,120}$")
SIGNAL_STATUS = {"Open": "open", "Acknowledged": "acknowledged", "Investigating": "investigating", "Resolved": "resolved"}
SIGNAL_TITLE = {v: k for k, v in SIGNAL_STATUS.items()}


def _ms(d: datetime | None) -> int | None:
    return int(d.timestamp() * 1000) if d else None


def alerts_out(db: Session, company_id: uuid.UUID) -> dict:
    members = members_by_id(db, company_id)

    def name(uid):
        m = members.get(uid) if uid else None
        return m.display_name if m else None

    states = {s.key: {"status": s.status, "count": s.count, "until": _ms(s.until)} for s in db.scalars(select(AlertState).where(AlertState.company_id == company_id))}
    signals: dict = {}
    for s in db.scalars(select(SignalState).where(SignalState.company_id == company_id)):
        signals[s.cluster_id] = {"owner": name(s.owner_user_id), "ownerId": str(s.owner_user_id) if s.owner_user_id else None, "status": SIGNAL_TITLE[s.status], "notes": []}
    for n in db.scalars(select(SignalNote).where(SignalNote.company_id == company_id).order_by(SignalNote.id)):
        signals.setdefault(n.cluster_id, {"owner": None, "ownerId": None, "status": "Open", "notes": []})["notes"].append({"at": n.created_at.isoformat(), "text": n.body, "by": n.by_name})
    investigations = [
        {"id": f"INV-{i.number}", "clusterId": i.cluster_id, "title": i.title, "owner": name(i.owner_user_id), "createdAt": i.created_at.isoformat(), "status": i.status}
        for i in db.scalars(select(Investigation).where(Investigation.company_id == company_id).order_by(Investigation.number.desc()))
    ]
    outcomes = [
        {"id": str(o.id), "date": o.occurred_on.isoformat(), "alert": o.alert_name, "clusterId": o.cluster_id, "action": o.action, "before": o.before_rate, "after": o.after_rate, "result": o.result}
        for o in db.scalars(select(Outcome).where(Outcome.company_id == company_id).order_by(Outcome.created_at.desc()))
    ]
    return {"states": states, "signals": signals, "investigations": investigations, "outcomes": outcomes}


def _cluster_or_404(db: Session, ctx: Tenant, cluster_id: str) -> IssueCluster:
    c = db.get(IssueCluster, (ctx.company_id, cluster_id))
    if c is None:
        raise api_error(404, "issue_not_found", "No such issue.")
    return c


def _member_or_422(db: Session, ctx: Tenant, user_id: uuid.UUID) -> CompanyMember:
    m = db.get(CompanyMember, (ctx.company_id, user_id))
    if m is None:
        raise api_error(422, "unknown_member", "That person is not on the team.")
    return m


# ---- alert states ---------------------------------------------------------------------------------------
class StateIn(BaseModel):
    status: str = Field(pattern="^(acknowledged|snoozed|resolved)$")
    count: int = Field(default=0, ge=0, le=1000000)
    until_ms: int | None = Field(default=None, ge=0)


@router.put("/alerts/states/{key}")
def put_state(key: str, body: StateIn, ctx: Tenant = Depends(manage_access), db: Session = Depends(get_db)):
    if not KEY.match(key):
        raise api_error(422, "bad_key", "Not a valid alert key.")
    until = datetime.fromtimestamp(body.until_ms / 1000, tz=timezone.utc) if body.until_ms else None
    stmt = pg_insert(AlertState).values(company_id=ctx.company_id, key=key, status=body.status, count=body.count, until=until, updated_by=ctx.user.id)
    db.execute(stmt.on_conflict_do_update(index_elements=["company_id", "key"], set_={"status": body.status, "count": body.count, "until": until, "updated_by": ctx.user.id, "updated_at": func.now()}))
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "alert", {"acknowledged": "Acknowledged an alert", "snoozed": "Snoozed an alert", "resolved": "Marked an alert resolved"}[body.status], key)
    db.commit()
    return {"key": key, "status": body.status, "count": body.count, "until": _ms(until)}


@router.delete("/alerts/states/{key}", status_code=204)
def clear_state(key: str, ctx: Tenant = Depends(manage_access), db: Session = Depends(get_db)):
    db.execute(delete(AlertState).where(AlertState.company_id == ctx.company_id, AlertState.key == key))
    db.commit()


# ---- signals --------------------------------------------------------------------------------------------
class SignalIn(BaseModel):
    owner_id: uuid.UUID | None = None
    status: str | None = Field(default=None, pattern="^(Open|Acknowledged|Investigating|Resolved)$")


@router.put("/signals/{cluster_id}")
def put_signal(cluster_id: str, body: SignalIn, ctx: Tenant = Depends(manage_access), db: Session = Depends(get_db)):
    cluster = _cluster_or_404(db, ctx, cluster_id)
    sent = body.model_fields_set
    row = db.get(SignalState, (ctx.company_id, cluster_id))
    if row is None:
        row = SignalState(company_id=ctx.company_id, cluster_id=cluster_id, status="open")
        db.add(row)
    if "owner_id" in sent:
        owner = _member_or_422(db, ctx, body.owner_id) if body.owner_id else None
        row.owner_user_id = owner.user_id if owner else None
        audit(db, ctx.company_id, ctx.user.id, ctx.name, "alert", "Assigned a signal owner" if owner else "Cleared a signal owner", f"{cluster.name}: {owner.display_name if owner else 'nobody'}")
    if body.status:
        row.status = SIGNAL_STATUS[body.status]
        audit(db, ctx.company_id, ctx.user.id, ctx.name, "alert", "Changed signal status", f"{cluster.name}: {body.status}")
    db.flush()
    out = alerts_out(db, ctx.company_id)["signals"].get(cluster_id)
    db.commit()
    return out


class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@router.post("/signals/{cluster_id}/notes", status_code=201)
def add_signal_note(cluster_id: str, body: NoteIn, ctx: Tenant = Depends(manage_access), db: Session = Depends(get_db)):
    cluster = _cluster_or_404(db, ctx, cluster_id)
    text_ = body.text.strip()
    if not text_ or "\x00" in text_:
        raise api_error(422, "invalid_note", "Write a note first.")
    note = SignalNote(company_id=ctx.company_id, cluster_id=cluster_id, body=text_, by_name=ctx.name)
    db.add(note)
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "alert", "Added a signal note", cluster.name)
    db.flush()
    db.refresh(note)
    db.commit()
    return {"at": note.created_at.isoformat(), "text": note.body, "by": note.by_name}


# ---- investigations -------------------------------------------------------------------------------------------
class InvestigationIn(BaseModel):
    cluster_id: str
    owner_id: uuid.UUID | None = None
    title: str | None = Field(default=None, max_length=200)


@router.post("/investigations", status_code=201)
def start_investigation(body: InvestigationIn, ctx: Tenant = Depends(manage_access), db: Session = Depends(get_db)):
    cluster = _cluster_or_404(db, ctx, body.cluster_id)
    owner = _member_or_422(db, ctx, body.owner_id) if body.owner_id else None
    number = db.scalar(text("select public.next_counter(:c, 'investigation', 100)"), {"c": ctx.company_id})
    inv = Investigation(company_id=ctx.company_id, number=number, cluster_id=cluster.id, title=(body.title or f"Investigate: {cluster.name}").strip(), owner_user_id=owner.user_id if owner else None, created_by=ctx.user.id)
    db.add(inv)
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "alert", "Started an investigation", f"INV-{number}: {cluster.name}")
    db.flush()
    db.refresh(inv)
    db.commit()
    return {"id": f"INV-{inv.number}", "clusterId": inv.cluster_id, "title": inv.title, "owner": owner.display_name if owner else None, "createdAt": inv.created_at.isoformat(), "status": inv.status}


# ---- outcomes -----------------------------------------------------------------------------------------------------
class OutcomeIn(BaseModel):
    alert: str = Field(min_length=1, max_length=200)
    cluster_id: str | None = None
    action: str = Field(min_length=1, max_length=1000)
    before: str = Field(default="", max_length=200)


class OutcomePatch(BaseModel):
    after: str = Field(min_length=1, max_length=200)
    result: str = Field(pattern="^(Improved|No clear change|Worse)$")


def _outcome_out(o: Outcome) -> dict:
    return {"id": str(o.id), "date": o.occurred_on.isoformat(), "alert": o.alert_name, "clusterId": o.cluster_id, "action": o.action, "before": o.before_rate, "after": o.after_rate, "result": o.result}


@router.post("/outcomes", status_code=201)
def add_outcome(body: OutcomeIn, ctx: Tenant = Depends(manage_access), db: Session = Depends(get_db)):
    if body.cluster_id:
        _cluster_or_404(db, ctx, body.cluster_id)
    o = Outcome(company_id=ctx.company_id, alert_name=body.alert.strip(), cluster_id=body.cluster_id, action=body.action.strip(), before_rate=body.before, created_by=ctx.user.id, occurred_on=date.today())
    db.add(o)
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "alert", "Recorded an action taken", body.alert)
    db.flush()
    db.refresh(o)
    out = _outcome_out(o)
    db.commit()
    return out


@router.patch("/outcomes/{outcome_id}")
def finish_outcome(outcome_id: uuid.UUID, body: OutcomePatch, ctx: Tenant = Depends(manage_access), db: Session = Depends(get_db)):
    o = db.scalars(select(Outcome).where(Outcome.id == outcome_id, Outcome.company_id == ctx.company_id)).first()
    if o is None:
        raise api_error(404, "outcome_not_found", "No such record.")
    o.after_rate, o.result = body.after, body.result
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "alert", "Recorded an outcome", f"{o.alert_name}: {body.result}")
    db.commit()
    return _outcome_out(o)
