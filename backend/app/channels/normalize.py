"""Turn each platform's webhook payload into InboundMessage objects.

Platform payloads are noisy: delivery receipts, echoes of our own replies, stickers, edits.
Anything that is not a customer message is skipped here so nothing downstream has to care.
"""
from datetime import datetime, timezone

from app.channels.models import EnterpriseEvent, InboundMessage, Sender


def _from_unix(value, ms: bool = False) -> datetime:
    try:
        n = float(value) / (1000 if ms else 1)
        return datetime.fromtimestamp(n, tz=timezone.utc)
    except (TypeError, ValueError):
        return datetime.now(timezone.utc)


# ---- WhatsApp ---------------------------------------------------------------------------------
def _wa_content(m: dict) -> tuple[str, list[str]]:
    kind = m.get("type", "text")
    if kind == "text":
        return (m.get("text") or {}).get("body", ""), []
    if kind == "button":
        return (m.get("button") or {}).get("text", ""), []
    if kind == "interactive":
        i = m.get("interactive") or {}
        reply = i.get("button_reply") or i.get("list_reply") or {}
        return reply.get("title", ""), []
    if kind in ("image", "video", "document"):
        return (m.get(kind) or {}).get("caption", ""), [kind]
    if kind in ("audio", "voice"):
        return "", ["audio"]
    return "", [kind]  # location, contacts, sticker, reaction, ...


def normalize_whatsapp(payload: dict) -> list[InboundMessage]:
    out: list[InboundMessage] = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            if change.get("field") != "messages":
                continue
            value = change.get("value") or {}
            phone_id = (value.get("metadata") or {}).get("phone_number_id", "")
            names = {c.get("wa_id"): (c.get("profile") or {}).get("name") for c in value.get("contacts", [])}
            for m in value.get("messages", []):   # 'statuses' (sent, delivered, read) are ignored
                text, atts = _wa_content(m)
                wa_id = m.get("from", "")
                out.append(InboundMessage(
                    external_id=str(m.get("id") or ""), channel="whatsapp", account_id=phone_id,
                    sender=Sender(id=wa_id, name=names.get(wa_id), phone=f"+{wa_id}" if wa_id else None),
                    text=text, sent_at=_from_unix(m.get("timestamp")), attachments=atts,
                ))
    return [m for m in out if m.external_id]


# ---- Messenger, Facebook Page comments, Instagram ---------------------------------------------
def normalize_page_or_instagram(payload: dict) -> list[InboundMessage]:
    is_ig = payload.get("object") == "instagram"
    out: list[InboundMessage] = []
    for entry in payload.get("entry", []):
        account = str(entry.get("id", ""))

        for ev in entry.get("messaging", []):
            msg = ev.get("message")
            if not msg or msg.get("is_echo"):   # echoes are our own replies coming back
                continue
            out.append(InboundMessage(
                external_id=msg.get("mid", ""), channel="instagram" if is_ig else "messenger",
                account_id=account, sender=Sender(id=str((ev.get("sender") or {}).get("id", ""))),
                text=msg.get("text", ""), sent_at=_from_unix(ev.get("timestamp"), ms=True),
                attachments=[a.get("type", "file") for a in msg.get("attachments", [])],
            ))

        for ch in entry.get("changes", []):
            v = ch.get("value") or {}
            frm = v.get("from") or {}
            if not is_ig and ch.get("field") == "feed" and v.get("item") == "comment" and v.get("verb") == "add":
                if str(frm.get("id")) == account:   # the Page replying to itself
                    continue
                out.append(InboundMessage(
                    external_id=str(v.get("comment_id", "")), channel="facebook", kind="comment",
                    account_id=account, sender=Sender(id=str(frm.get("id", "")), name=frm.get("name")),
                    text=v.get("message", ""), sent_at=_from_unix(entry.get("time")),
                    context={"post_id": v.get("post_id")},
                ))
            elif is_ig and ch.get("field") == "comments":
                if str(frm.get("id")) == account:
                    continue
                out.append(InboundMessage(
                    external_id=str(v.get("id", "")), channel="instagram", kind="comment",
                    account_id=account, sender=Sender(id=str(frm.get("id", "")), name=frm.get("username")),
                    text=v.get("text", ""), sent_at=_from_unix(entry.get("time")),
                    context={"media_id": (v.get("media") or {}).get("id")},
                ))
    return [m for m in out if m.external_id]


def normalize_meta(payload: dict) -> list[InboundMessage]:
    obj = payload.get("object")
    if obj == "whatsapp_business_account":
        return normalize_whatsapp(payload)
    if obj in ("page", "instagram"):
        return normalize_page_or_instagram(payload)
    return []


# ---- TikTok (PROVISIONAL) ---------------------------------------------------------------------
def normalize_tiktok(payload: dict) -> list[InboundMessage]:
    """PROVISIONAL field names. See security.verify_tiktok_signature for why.

    Compare with the real sample payload from your TikTok sandbox and fix the keys below.
    """
    data = payload.get("data") or payload.get("content") or {}
    mid = data.get("message_id") or data.get("id")
    if not mid:
        return []
    sender = data.get("sender") or {}
    return [InboundMessage(
        external_id=str(mid), channel="tiktok",
        account_id=str(data.get("business_account_id") or payload.get("business_account_id") or ""),
        sender=Sender(id=str(sender.get("id") or sender.get("open_id") or ""), name=sender.get("display_name")),
        text=(data.get("text") or (data.get("content") or {}).get("text") or ""),
        sent_at=_from_unix(data.get("create_time")),
        context={"conversation_id": data.get("conversation_id")},
    )]


# ---- Enterprise ---------------------------------------------------------------------------------
def normalize_enterprise(event: EnterpriseEvent, connection_id: str) -> InboundMessage:
    ctx = dict(event.context)
    if event.channel:
        ctx["source_channel"] = event.channel
    customer = event.customer or Sender(id="unknown")
    return InboundMessage(
        external_id=event.id, channel="api", account_id=connection_id, sender=customer,
        text=event.text, sent_at=event.sent_at or datetime.now(timezone.utc), context=ctx,
    )
