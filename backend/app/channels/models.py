"""One shape for every incoming message, whatever channel it came from."""

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

Channel = Literal["whatsapp", "messenger", "facebook", "instagram", "tiktok", "api"]

# A Facebook Page connection covers both Messenger DMs and Page comments.
CONNECTION_FOR: dict[str, str] = {
    "whatsapp": "whatsapp",
    "messenger": "facebook_page",
    "facebook": "facebook_page",
    "instagram": "instagram",
    "tiktok": "tiktok",
    "api": "api",
}

# What the screens call each channel.
CHANNEL_LABEL = {"whatsapp": "WhatsApp", "messenger": "Messenger", "facebook": "Facebook", "instagram": "Instagram", "tiktok": "TikTok", "api": "Marketplace API"}


class Sender(BaseModel):
    id: str = Field(max_length=200)
    name: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=60)


class InboundMessage(BaseModel):
    external_id: str  # the platform's own message or comment id; used to drop repeats
    channel: Channel
    kind: Literal["dm", "comment"] = "dm"
    account_id: str  # WhatsApp phone number id, Page id, Instagram account id, ...
    sender: Sender
    text: str = ""
    sent_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    attachments: list[str] = Field(default_factory=list)  # types only, e.g. ["image"]
    context: dict = Field(default_factory=dict)  # post id, order id, source label, ...


class EnterpriseEvent(BaseModel):
    """What a large company sends to POST /v1/classify/{webhook_id}."""

    id: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=4000)
    sent_at: datetime | None = None
    channel: str | None = Field(default=None, max_length=64)  # free label, e.g. "daraz_chat"
    customer: Sender | None = None
    context: dict = Field(default_factory=dict)
