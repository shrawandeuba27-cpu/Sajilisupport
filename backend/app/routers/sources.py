"""Settings > Sources and Settings > Enterprise API: who is connected, and how.
Everyone on the team can see which sources are connected. Only Admins connect, pause, or remove anything.
No response here ever contains a stored token or secret; a new API key or signing secret is shown once, when it is made."""

import re
import time
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.channels import meta
from app.channels.connections import load_secrets, save_secrets
from app.channels.security import new_api_key, new_connection_id, new_signing_secret
from app.channels.urlcheck import check_callback_url
from app.core.config import settings
from app.core.database import get_db
from app.core.deps import Tenant, admin_access, api_error, tenant
from app.models.channels import ChannelConnection
from app.services import secretbox
from app.services.audit import audit
from app.services.ingest import Inbound, ingest
from app.services.serialize import messages_out
from app.services.sources_view import STATUS_KEY, enterprise_out, list_enterprise, list_sources, source_out
from app.services.workspace import get_settings, members_by_id

router = APIRouter(tags=["sources"])

MAX_PARTNER_CONNECTIONS = 20
_ID = re.compile(r"^[0-9A-Za-z_.\-]{1,64}$")


def _need_secretbox() -> None:
    try:
        secretbox._fernet()
    except secretbox.SecretsNotConfigured as exc:
        raise api_error(503, "secrets_not_configured", str(exc))


def _base_url(request: Request) -> str:
    return (settings.public_base_url or str(request.base_url)).rstrip("/")


def _get(db: Session, ctx: Tenant, connection_id: str, api: bool) -> ChannelConnection:
    conn = db.get(ChannelConnection, connection_id)
    if conn is None or conn.company_id != ctx.company_id or (conn.channel == "api") != api:
        raise api_error(404, "not_found", "That connection does not exist.")
    return conn


# ---- connected channels ---------------------------------------------------------------------------------------
class MetaConnect(BaseModel):
    channel: Literal["whatsapp", "facebook_page", "instagram"]
    name: str = Field(min_length=1, max_length=120)
    account_id: str  # WhatsApp phone number id, Facebook Page id, Instagram account id
    token: str | None = Field(default=None, max_length=4000)  # an access token that can read and message that account
    code: str | None = Field(default=None, max_length=4000)  # or the one-time code from Meta's login window
    waba_id: str | None = None  # WhatsApp: the business account, needed to turn on delivery
    pin: str | None = Field(default=None, pattern=r"^\d{6}$")  # WhatsApp: registers the number with Cloud API

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("give the connection a name")
        return v

    @field_validator("account_id", "waba_id")
    @classmethod
    def clean_id(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip()
        if not _ID.match(v):
            raise ValueError("an account id is letters and digits only")
        return v


class SourcePatch(BaseModel):
    status: Literal["Connected", "Paused"] | None = None
    name: str | None = Field(default=None, min_length=1, max_length=120)


@router.get("/sources")
def get_sources(request: Request, ctx: Tenant = Depends(tenant), db: Session = Depends(get_db)):
    base = _base_url(request)
    return {
        "sources": list_sources(db, ctx.company_id),
        "webhooks": {k: f"{base}/channels/{k}/webhook" for k in ("whatsapp", "messenger", "instagram", "tiktok")},
        "metaConfigured": bool(settings.meta_app_secret),
        "verifyTokenSet": bool(settings.meta_verify_token),
        "secretsConfigured": secretbox.configured(),
    }


@router.post("/sources/meta", status_code=201)
def connect_meta(body: MetaConnect, response: Response, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    """Connect a WhatsApp number, a Facebook Page or an Instagram account. The token is checked with Meta, the
    account is subscribed to our webhook where Meta needs that, and the token is stored encrypted.
    Connecting an account this workspace already has is a reconnect: the new token replaces the old one (tokens
    expire, and a connection marked "Needs attention" is fixed this way). An account of another workspace is refused."""
    if bool(body.token) == bool(body.code):
        raise api_error(422, "token_or_code", "Send either an access token or the code from Meta's login window.")
    _need_secretbox()
    existing = db.scalars(select(ChannelConnection).where(ChannelConnection.channel == body.channel, ChannelConnection.account_id == body.account_id)).first()
    if existing is not None and existing.company_id != ctx.company_id:
        raise api_error(409, "already_connected", "That account is already connected to a workspace.")

    try:
        token = body.token
        if body.code:
            if not (settings.meta_app_id and settings.meta_app_secret):
                raise api_error(503, "meta_not_configured", "META_APP_ID and META_APP_SECRET are not set on this server.")
            token = meta.exchange_code(body.code)
        meta.check_account(body.channel, body.account_id, token)
        subscribed = False
        if body.channel == "whatsapp":
            if body.pin:
                meta.register_phone(body.account_id, body.pin, token)
            if body.waba_id:
                meta.subscribe_waba(body.waba_id, token)
                subscribed = True
        else:
            meta.subscribe_account(body.account_id, token, meta.PAGE_FIELDS if body.channel == "facebook_page" else meta.IG_FIELDS)
            subscribed = True
    except meta.MetaError as exc:
        if exc.unreachable:
            raise api_error(502, "meta_unreachable", str(exc))
        raise api_error(422, "meta_rejected", f"Meta said: {exc}")

    if existing is not None:
        existing.token_enc = secretbox.seal(token)
        existing.name = body.name
        existing.status, existing.status_detail = "active", None
        audit(db, ctx.company_id, ctx.user.id, ctx.name, "settings", "Reconnected a channel", f"{body.name} ({body.channel})")
        db.commit()
        db.refresh(existing)
        response.status_code = 200
        return {**source_out(existing), "subscribed": subscribed}
    conn = ChannelConnection(
        id=new_connection_id(), company_id=ctx.company_id, channel=body.channel, account_id=body.account_id, name=body.name,
        status="active", token_enc=secretbox.seal(token), env="live", created_by=ctx.user.id,
    )
    db.add(conn)
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "settings", "Connected a channel", f"{body.name} ({body.channel})")
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise api_error(409, "already_connected", "That account is already connected to a workspace.")
    db.refresh(conn)
    return {**source_out(conn), "subscribed": subscribed}


@router.patch("/sources/{connection_id}")
def patch_source(connection_id: str, body: SourcePatch, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    conn = _get(db, ctx, connection_id, api=False)
    if body.status:
        conn.status = STATUS_KEY[body.status]
        conn.status_detail = None
        audit(db, ctx.company_id, ctx.user.id, ctx.name, "settings", "Paused a channel" if conn.status == "paused" else "Turned a channel on", conn.name)
    if body.name:
        conn.name = " ".join(body.name.split())
    db.commit()
    db.refresh(conn)
    return source_out(conn)


@router.delete("/sources/{connection_id}", status_code=204)
def delete_source(connection_id: str, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    conn = _get(db, ctx, connection_id, api=False)
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "settings", "Removed a channel", conn.name)
    db.delete(conn)
    db.commit()


# ---- Enterprise API: a large company connects its own system ----------------------------------------------------------
class PartnerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    auth_mode: Literal["bearer", "signed"] = "bearer"
    callback_url: str | None = Field(default=None, max_length=500)
    env: Literal["sandbox", "live"] = "sandbox"

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("give the connection a name")
        return v

    @field_validator("callback_url")
    @classmethod
    def blank_is_none(cls, v: str | None) -> str | None:
        return (v or "").strip() or None


class PartnerPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    callback_url: str | None = Field(default=None, max_length=500)
    auth_mode: Literal["bearer", "signed"] | None = None
    status: Literal["Connected", "Paused"] | None = None


class PartnerTest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    customer_name: str | None = Field(default=None, max_length=120)


def _check_callback(url: str | None) -> None:
    if url:
        problem = check_callback_url(url)
        if problem:
            raise api_error(422, "invalid_callback_url", problem)


@router.get("/enterprise/connections")
def list_partner_connections(ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    return {"connections": list_enterprise(db, ctx.company_id)}


@router.post("/enterprise/connections", status_code=201)
def create_partner_connection(body: PartnerCreate, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    """Returns the API key and the signing secret. They are shown this once: only a hash of the key and an
    encrypted copy of the secret are kept."""
    _need_secretbox()
    _check_callback(body.callback_url)
    count = db.scalar(select(func.count()).select_from(ChannelConnection).where(ChannelConnection.company_id == ctx.company_id, ChannelConnection.channel == "api")) or 0
    if count >= MAX_PARTNER_CONNECTIONS:
        raise api_error(409, "too_many", f"A workspace can have {MAX_PARTNER_CONNECTIONS} partner connections. Remove one you no longer use.")
    key, key_hash, hint = new_api_key("live" if body.env == "live" else "test")
    secret = new_signing_secret()
    conn_id = new_connection_id()
    conn = ChannelConnection(
        id=conn_id, company_id=ctx.company_id, channel="api", account_id=conn_id, name=body.name, status="active", auth_mode=body.auth_mode,
        api_key_hash=key_hash, api_key_hint=hint, callback_url=body.callback_url, env=body.env, created_by=ctx.user.id,
    )
    save_secrets(conn, [{"secret": secret, "expires_at": None}])
    db.add(conn)
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "security", "Created a partner connection", f"{body.name} ({body.env}, {body.auth_mode})")
    db.commit()
    db.refresh(conn)
    return {**enterprise_out(conn), "apiKey": key, "signingSecret": secret}


@router.patch("/enterprise/connections/{connection_id}")
def patch_partner_connection(connection_id: str, body: PartnerPatch, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    conn = _get(db, ctx, connection_id, api=True)
    changed = []
    if body.name:
        conn.name = " ".join(body.name.split())
        changed.append("name")
    if "callback_url" in body.model_fields_set:
        url = (body.callback_url or "").strip() or None
        _check_callback(url)
        conn.callback_url = url
        changed.append("callback address")
    if body.auth_mode:
        conn.auth_mode = body.auth_mode
        changed.append(f"sign-in mode ({body.auth_mode})")
    if body.status:
        conn.status = STATUS_KEY[body.status]
        conn.status_detail = None
        changed.append("paused" if conn.status == "paused" else "turned on")
    if changed:
        audit(db, ctx.company_id, ctx.user.id, ctx.name, "security", "Changed a partner connection", f"{conn.name}: {', '.join(changed)}")
    db.commit()
    db.refresh(conn)
    return enterprise_out(conn)


@router.post("/enterprise/connections/{connection_id}/regenerate-key")
def regenerate_key(connection_id: str, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    conn = _get(db, ctx, connection_id, api=True)
    key, key_hash, hint = new_api_key("live" if conn.env == "live" else "test")
    conn.api_key_hash, conn.api_key_hint = key_hash, hint  # the old key stops working at once
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "security", "Regenerated an API key", conn.name)
    db.commit()
    return {"apiKey": key, "apiKeyHint": hint}


@router.post("/enterprise/connections/{connection_id}/rotate-secret")
def rotate_secret(connection_id: str, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    """The new secret works at once. The old ones keep working for SECRET_OVERLAP_SECONDS (a day by default)
    so the partner can switch without dropping a request."""
    _need_secretbox()
    conn = _get(db, ctx, connection_id, api=True)
    now = time.time()
    try:
        old = [s for s in load_secrets(conn) if not s.get("expires_at") or s["expires_at"] > now]
    except secretbox.SecretUnreadable:
        old = []
    for s in old:
        s["expires_at"] = min(s["expires_at"] or float("inf"), now + settings.secret_overlap_seconds)
    secret = new_signing_secret()
    save_secrets(conn, [{"secret": secret, "expires_at": None}, *old])
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "security", "Rotated a signing secret", conn.name)
    db.commit()
    return {"signingSecret": secret, "oldSecretValidSeconds": settings.secret_overlap_seconds}


@router.delete("/enterprise/connections/{connection_id}", status_code=204)
def delete_partner_connection(connection_id: str, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    conn = _get(db, ctx, connection_id, api=True)
    audit(db, ctx.company_id, ctx.user.id, ctx.name, "security", "Removed a partner connection", conn.name)
    db.delete(conn)
    db.commit()


@router.post("/enterprise/connections/{connection_id}/test", status_code=201)
def test_partner_connection(connection_id: str, body: PartnerTest, ctx: Tenant = Depends(admin_access), db: Session = Depends(get_db)):
    """Runs a message through the same pipeline a real partner request uses, without needing the partner."""
    conn = _get(db, ctx, connection_id, api=True)
    customer = {"name": body.customer_name} if body.customer_name else {}
    message, _ = ingest(db, ctx.company_id, Inbound(
        text=body.text.strip(), channel="Marketplace API", external_id=f"test-{uuid.uuid4().hex[:12]}", source_connection_id=conn.id,
        sender_id="test-customer", sender_name=body.customer_name, context={"customer": customer} if customer else {},
        received_note="test message from Settings",
    ))
    db.flush()
    db.refresh(message)
    out = messages_out(db, [message], get_settings(db, ctx.company_id), members_by_id(db, ctx.company_id))[0]
    db.commit()
    return out
