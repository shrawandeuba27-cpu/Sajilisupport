"""Public webhooks. Nobody is logged in here: every request proves itself with the platform's signature
(Meta, TikTok) or the partner's own key or signature. Nothing is read from the request until it has proved itself."""

import hmac
import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi.responses import PlainTextResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.channels.connections import active_secrets
from app.channels.models import CHANNEL_LABEL, CONNECTION_FOR, EnterpriseEvent, InboundMessage
from app.channels.normalize import normalize_enterprise, normalize_meta, normalize_tiktok
from app.channels.partner import deliver_callback, partner_result
from app.channels.security import hash_api_key, same, verify_enterprise, verify_meta_signature, verify_tiktok_signature
from app.core.config import settings
from app.core.database import get_db
from app.core.deps import api_error
from app.models.channels import ChannelConnection
from app.models.message import Message
from app.services.ingest import Inbound, ingest
from app.services.workspace import get_settings

log = logging.getLogger("sajilo.channels")
router = APIRouter(tags=["channels"])

MAX_BATCH = 100


async def raw_body(request: Request) -> bytes:
    return await request.body()


def _inbound(conn: ChannelConnection, m: InboundMessage) -> Inbound | None:
    text = (m.text or "").strip()
    if not text:
        if not m.attachments:
            return None  # a reaction, a sticker, an edit: nothing for an agent to read
        text = "(" + ", ".join(sorted(set(m.attachments))) + " sent without text)"
    extra = {str(k): v for k, v in m.context.items() if isinstance(v, (str, int, float, bool)) and v not in ("", None)}
    if m.attachments:
        extra["attachments"] = ", ".join(m.attachments)
    return Inbound(
        text=text[:4000],
        channel=CHANNEL_LABEL[m.channel],
        kind=m.kind,
        external_id=m.external_id[:200],
        source_connection_id=conn.id,
        sender_id=m.sender.id,
        sender_name=m.sender.name,
        sender_phone=m.sender.phone,
        context={"extra": extra} if extra else {},
        sent_at=m.sent_at,
        received_note=f"{m.kind} {m.external_id[:30]}",
    )


def _store_events(db: Session, events: list[InboundMessage], channel_hint: str) -> dict:
    counts = {"received": 0, "accepted": 0, "duplicates": 0, "dropped": 0, "failed": 0}
    cache: dict[tuple[str, str], ChannelConnection | None] = {}
    for m in events:
        counts["received"] += 1
        key = (CONNECTION_FOR[m.channel], m.account_id)
        if key not in cache:
            cache[key] = db.scalars(select(ChannelConnection).where(ChannelConnection.channel == key[0], ChannelConnection.account_id == key[1])).first()
        conn = cache[key]
        if conn is None or conn.status != "active":
            counts["dropped"] += 1  # an account nobody connected, or one an admin paused
            continue
        inbound = _inbound(conn, m)
        if inbound is None:
            counts["dropped"] += 1
            continue
        try:
            _, created = ingest(db, conn.company_id, inbound)
            conn.last_event_at = datetime.now(timezone.utc)
            db.commit()
        except Exception:
            db.rollback()
            log.exception("Could not store %s event %s", channel_hint, m.external_id)
            counts["failed"] += 1
            continue
        counts["accepted" if created else "duplicates"] += 1
    return counts


def _answer(counts: dict):
    if counts["failed"]:
        # Ask the platform to send the whole batch again. What was stored already is recognised and skipped.
        raise api_error(500, "storage_failed", "Some events could not be stored. Please retry.")
    return counts


# ---- Meta: one handler, three addresses (WhatsApp, Messenger, Instagram each get their own callback URL) ----
def _meta_verify(request: Request):
    q = request.query_params
    expected = settings.meta_verify_token
    ok = q.get("hub.mode") == "subscribe" and expected and same(q.get("hub.verify_token", ""), expected)
    if not ok:
        raise api_error(403, "verify_token_mismatch", "The verify token does not match.")
    return PlainTextResponse(q.get("hub.challenge", ""))


def _meta_receive(raw: bytes, request: Request, db: Session):
    if not settings.meta_app_secret:
        raise api_error(503, "channel_not_configured", "META_APP_SECRET is not set on this server.")
    if not verify_meta_signature(raw, request.headers.get("x-hub-signature-256"), settings.meta_app_secret):
        raise api_error(403, "invalid_signature", "The signature does not match.")
    try:
        events = normalize_meta(json.loads(raw))
    except (ValueError, KeyError, TypeError, AttributeError, ValidationError):
        raise api_error(400, "invalid_payload", "The body is not a payload this endpoint understands.")
    return _answer(_store_events(db, events, "meta"))


for _name in ("whatsapp", "messenger", "instagram"):
    router.add_api_route(f"/channels/{_name}/webhook", _meta_verify, methods=["GET"], name=f"{_name}_verify")

    def _make(name):
        def receive(request: Request, raw: bytes = Depends(raw_body), db: Session = Depends(get_db)):
            return _meta_receive(raw, request, db)
        receive.__name__ = f"{name}_receive"
        return receive

    router.add_api_route(f"/channels/{_name}/webhook", _make(_name), methods=["POST"], name=f"{_name}_receive")


# ---- TikTok (PROVISIONAL, see app/channels/security.py) ----
@router.post("/channels/tiktok/webhook")
def tiktok_receive(request: Request, raw: bytes = Depends(raw_body), db: Session = Depends(get_db)):
    if not settings.tiktok_client_secret:
        raise api_error(503, "channel_not_configured", "TIKTOK_CLIENT_SECRET is not set on this server.")
    if not verify_tiktok_signature(raw, request.headers.get("tiktok-signature"), settings.tiktok_client_secret, settings.timestamp_tolerance):
        raise api_error(403, "invalid_signature", "The signature does not match.")
    try:
        events = normalize_tiktok(json.loads(raw))
    except (ValueError, KeyError, TypeError, AttributeError, ValidationError):
        raise api_error(400, "invalid_payload", "The body is not a payload this endpoint understands.")
    return _answer(_store_events(db, events, "tiktok"))


# ---- Partners: POST /v1/classify/{webhook_id} -------------------------------------------------------------
def authenticate_partner(request: Request, raw: bytes, conn: ChannelConnection) -> None:
    signature = request.headers.get("x-sajilo-signature")
    if signature:
        error = verify_enterprise(active_secrets(conn), request.headers.get("x-sajilo-timestamp"), signature, raw, settings.timestamp_tolerance)
        if error:
            raise api_error(401, error, "The signature was not accepted." if error == "bad_signature" else f"Signature problem: {error}.")
        return
    if conn.auth_mode == "signed":
        raise api_error(401, "signature_required", "This connection only accepts signed requests (X-Sajilo-Timestamp and X-Sajilo-Signature).")
    key = request.headers.get("authorization", "")
    key = key[7:].strip() if key.lower().startswith("bearer ") else ""
    if not key or not conn.api_key_hash or not hmac.compare_digest(hash_api_key(key).encode(), conn.api_key_hash.encode()):
        raise api_error(401, "bad_api_key", "Send the API key as 'Authorization: Bearer <key>'.")


def partner_events(raw: bytes) -> tuple[bool, list[EnterpriseEvent]]:
    try:
        body = json.loads(raw)
    except ValueError:
        raise api_error(400, "invalid_json", "The body is not valid JSON.")
    batch = isinstance(body, dict) and "events" in body
    events = body["events"] if batch else [body]
    if not isinstance(events, list) or not 1 <= len(events) <= MAX_BATCH:
        raise api_error(400, "invalid_batch", f"Send between 1 and {MAX_BATCH} events.")
    parsed = []
    for i, e in enumerate(events):
        try:
            parsed.append(EnterpriseEvent.model_validate(e))
        except ValidationError as exc:
            first = exc.errors()[0]
            where = ".".join(str(p) for p in first["loc"])
            raise api_error(400, "invalid_event", f"events[{i}].{where}: {first['msg']}" if batch else f"{where}: {first['msg']}")
    return batch, parsed


@router.post("/v1/classify/{webhook_id}")
def partner_classify(webhook_id: str, request: Request, background: BackgroundTasks, raw: bytes = Depends(raw_body), db: Session = Depends(get_db)):
    conn = db.get(ChannelConnection, webhook_id)
    if conn is None or conn.channel != "api":
        raise api_error(404, "unknown_webhook", "No connection has this address.")
    authenticate_partner(request, raw, conn)
    if conn.status != "active":
        raise api_error(403, "connection_paused", "This connection is paused. Ask the workspace admin to turn it on.")
    batch, events = partner_events(raw)

    min_confidence = get_settings(db, conn.company_id).min_confidence
    results = []
    for ev in events:
        inbound_msg = normalize_enterprise(ev, conn.id)
        inbound = Inbound(
            text=inbound_msg.text,
            channel=CHANNEL_LABEL["api"],
            external_id=ev.id,
            source_connection_id=conn.id,
            sender_id=inbound_msg.sender.id[:120],
            sender_name=inbound_msg.sender.name,
            sender_phone=inbound_msg.sender.phone,
            context={**inbound_msg.context, "extra": {**(inbound_msg.context.get("extra") if isinstance(inbound_msg.context.get("extra"), dict) else {}), **({"sourceChannel": ev.channel} if ev.channel else {})}},
            sent_at=inbound_msg.sent_at,
            received_note=f"partner event {ev.id[:30]}",
        )
        try:
            message, created = ingest(db, conn.company_id, inbound)
            conn.last_event_at = datetime.now(timezone.utc)
            db.commit()
        except Exception:
            db.rollback()
            log.exception("Could not store partner event %s", ev.id)
            raise api_error(500, "storage_failed", "The event could not be stored. Send it again: repeats are safe.")
        db.refresh(message)
        result = partner_result(message, min_confidence)
        results.append({"id": ev.id, "duplicate": not created, "result": result})
        if created and conn.callback_url:
            background.add_task(deliver_callback, conn.id, message.id, {"id": ev.id, "result": result, "processed_at": int(datetime.now(timezone.utc).timestamp())})
    return {"results": results} if batch else results[0]
