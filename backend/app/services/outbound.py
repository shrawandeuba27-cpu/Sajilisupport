"""Sending a reply to the customer's own platform (WhatsApp, Messenger, Instagram).

The Live Inbox calls deliver_reply() before it saves a reply. For a conversation that came in through a
connected platform account the reply goes out through that platform, inside the platform's 24 hour window.
Everything else (the app's own widget, a partner's API, comments, TikTok) is only recorded: "internal".
"""

from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.channels import meta
from app.channels.connections import access_token
from app.models.channels import ChannelConnection, OutboundEvent
from app.models.message import Message
from app.services import secretbox

SENDS = ("whatsapp", "facebook_page", "instagram")


def _last_inbound(db: Session, conn_id: str, sender_id: str) -> datetime | None:
    return db.scalar(
        select(func.max(Message.created_at)).where(Message.source_connection_id == conn_id, Message.sender_id == sender_id, Message.kind == "dm")
    )


def _log(db: Session, conn: ChannelConnection, message: Message, status: str, error: str | None) -> None:
    db.add(OutboundEvent(company_id=message.company_id, connection_id=conn.id, message_id=message.id, kind="reply", status=status, attempts=1, error=(error or None) and error[:500]))


def deliver_reply(db: Session, message: Message, text: str) -> tuple[str, str | None]:
    """Returns (delivery, error). delivery is one of: internal, sent, failed, window_closed."""
    if not message.source_connection_id or message.kind != "dm":
        return "internal", None
    conn = db.get(ChannelConnection, message.source_connection_id)
    if conn is None or conn.company_id != message.company_id or conn.channel not in SENDS or not conn.token_enc or not message.sender_id:
        return "internal", None

    if not meta.window_open(_last_inbound(db, conn.id, message.sender_id)):
        return "window_closed", None
    try:
        token = access_token(conn)
    except (secretbox.SecretUnreadable, secretbox.SecretsNotConfigured):
        _needs_attention(db, conn, "The stored access token cannot be read (SECRET_KEY changed). Connect this channel again.")
        return "failed", "This channel needs to be connected again."
    try:
        meta.send_text(conn.channel, conn.account_id, token, message.sender_id, text)
    except meta.MetaError as exc:
        _log(db, conn, message, "failed", str(exc))
        if exc.token_rejected:
            _needs_attention(db, conn, "Meta rejected the access token. Connect this channel again.")
            return "failed", "Meta rejected this channel's access token. An admin needs to connect it again."
        return "failed", ("Could not reach the platform. Try again." if exc.unreachable else "The platform refused the reply: " + str(exc))
    _log(db, conn, message, "delivered", None)
    return "sent", None


def _needs_attention(db: Session, conn: ChannelConnection, detail: str) -> None:
    db.execute(update(ChannelConnection).where(ChannelConnection.id == conn.id).values(status="needs_attention", status_detail=detail))
