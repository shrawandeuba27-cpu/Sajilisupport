import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

from app.taxonomy import Category, Urgency


class ClassifyRequest(BaseModel):
    # No company_id here: the company comes from the logged-in user (see app/core/deps.py).
    text: str = Field(..., min_length=1, max_length=5000, description="Raw customer message, original spelling/language kept as-is")
    # Optional: where the message came from (shown on screen) and what you know about the customer and order.
    channel: str = Field(default="Marketplace API", max_length=40)
    context: dict = Field(default_factory=dict)

    @field_validator("text")
    @classmethod
    def text_must_be_usable(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text is empty")
        if "\x00" in value:
            raise ValueError("text contains a NUL character")  # Postgres cannot store it
        return value  # returned unchanged: raw_text is stored exactly as sent


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    raw_text: str
    clean_text: str | None
    predicted_category: Category | None
    predicted_urgency: Urgency | None
    confidence_score: float | None
    routed_team: str | None
    safety_override_triggered: bool
    created_at: datetime
    # product view of the same message (see docs/API.md)
    number: int | None = Field(default=None, exclude=True)
    ui_category: str | None = None
    issue_id: str | None = None
    status: str | None = None

    @computed_field
    @property
    def ref(self) -> str | None:
        return f"MSG-{self.number}" if self.number is not None else None


class ClassifyResponse(MessageOut):
    message_id: uuid.UUID  # same value as id, kept for the original API contract


class CorrectionRequest(BaseModel):
    message_id: uuid.UUID
    corrected_category: Category | None = None
    corrected_urgency: Urgency | None = None

    @model_validator(mode="after")
    def at_least_one_field(self):
        if self.corrected_category is None and self.corrected_urgency is None:
            raise ValueError("send corrected_category, corrected_urgency or both")
        return self


class CorrectionOut(BaseModel):
    status: str
    correction_id: uuid.UUID
