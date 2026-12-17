import uuid

from sqlalchemy import Column, DateTime, ForeignKey, ForeignKeyConstraint, Integer, String, Text, Uuid, func

from app.core.database import Base


class ChannelConnection(Base):
    """A connected WhatsApp number / Facebook Page / Instagram account, or a partner (api) connection.
    Tokens and signing secrets are stored encrypted (app/services/secretbox.py)."""

    __tablename__ = "channel_connections"

    id = Column(String, primary_key=True)
    company_id = Column(Uuid, ForeignKey("companies.id"), nullable=False, index=True)
    channel = Column(String, nullable=False)  # whatsapp | facebook_page | instagram | tiktok | api
    account_id = Column(String, nullable=False)
    name = Column(String, nullable=False)
    status = Column(String, nullable=False, default="active")  # active | paused | needs_attention
    status_detail = Column(Text, nullable=True)
    auth_mode = Column(String, nullable=False, default="bearer")
    api_key_hash = Column(String, nullable=True)
    api_key_hint = Column(String, nullable=True)
    secrets_enc = Column(Text, nullable=True)
    callback_url = Column(String, nullable=True)
    token_enc = Column(Text, nullable=True)
    env = Column(String, nullable=False, default="sandbox")
    last_event_at = Column(DateTime(timezone=True), nullable=True)
    created_by = Column(Uuid, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class OutboundEvent(Base):
    __tablename__ = "outbound_events"
    __table_args__ = (ForeignKeyConstraint(["message_id", "company_id"], ["messages.id", "messages.company_id"], ondelete="CASCADE"),)

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id = Column(Uuid, ForeignKey("companies.id"), nullable=False)
    connection_id = Column(String, nullable=True)
    message_id = Column(Uuid, nullable=True)
    kind = Column(String, nullable=False)  # reply | callback
    status = Column(String, nullable=False, default="pending")
    attempts = Column(Integer, nullable=False, default=0)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
