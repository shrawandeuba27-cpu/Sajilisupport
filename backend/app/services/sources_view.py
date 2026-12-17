"""How connected channels and partner connections are shown to the screens. Never includes a secret."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.channels import ChannelConnection

STATUS_LABEL = {"active": "Connected", "paused": "Paused", "needs_attention": "Needs attention"}
STATUS_KEY = {v: k for k, v in STATUS_LABEL.items()}
KIND_LABEL = {"whatsapp": "WhatsApp", "facebook_page": "Messenger", "instagram": "Instagram", "tiktok": "TikTok", "api": "Marketplace API"}


def _iso(d):
    return d.isoformat() if d else None


def source_out(c: ChannelConnection) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "detail": f"{KIND_LABEL.get(c.channel, c.channel)} account {c.account_id}",
        "kind": KIND_LABEL.get(c.channel, c.channel),
        "channel": c.channel,
        "status": STATUS_LABEL[c.status],
        "statusDetail": c.status_detail,
        "accountId": c.account_id,
        "lastEventAt": _iso(c.last_event_at),
    }


def enterprise_out(c: ChannelConnection) -> dict:
    base = settings.public_base_url.rstrip("/")
    return {
        "id": c.id,
        "name": c.name,
        "authMode": c.auth_mode,
        "callbackUrl": c.callback_url,
        "env": c.env,
        "created": _iso(c.created_at),
        "apiKeyHint": c.api_key_hint,
        "hasSigningSecret": bool(c.secrets_enc),
        "endpoint": f"{base}/v1/classify/{c.id}",
        "status": STATUS_LABEL[c.status],
        "statusDetail": c.status_detail,
    }


def list_sources(db: Session, company_id: uuid.UUID) -> list[dict]:
    rows = db.scalars(select(ChannelConnection).where(ChannelConnection.company_id == company_id, ChannelConnection.channel != "api").order_by(ChannelConnection.created_at))
    return [source_out(c) for c in rows]


def list_enterprise(db: Session, company_id: uuid.UUID) -> list[dict]:
    rows = db.scalars(select(ChannelConnection).where(ChannelConnection.company_id == company_id, ChannelConnection.channel == "api").order_by(ChannelConnection.created_at))
    return [enterprise_out(c) for c in rows]
