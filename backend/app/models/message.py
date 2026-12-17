import enum
import uuid

from sqlalchemy import ARRAY, BigInteger, Boolean, Column, DateTime, Enum, Float, ForeignKey, String, Text, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB

from app.core.database import Base
from app.taxonomy import Category, Urgency  # noqa: F401  (re-exported for older imports)


def enum_column(py_enum: type[enum.Enum]) -> Enum:
    """Store the lowercase value ('payment_failure'), not the Python name
    ('PAYMENT_FAILURE'), so rows read the same in SQL, supabase-js and the labeling CSV.
    The allowed values are enforced in Postgres by the support_category / support_urgency
    domains in supabase/migrations, so no native enum type is created here."""
    return Enum(
        py_enum,
        native_enum=False,
        length=40,
        values_callable=lambda e: [member.value for member in e],
        validate_strings=True,
    )


class Message(Base):
    __tablename__ = "messages"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id = Column(Uuid, ForeignKey("companies.id"), nullable=False, index=True)

    # raw_text is NEVER modified after insert (a database trigger enforces it).
    # clean_text is a normalized copy.
    raw_text = Column(Text, nullable=False)
    clean_text = Column(Text, nullable=True)

    predicted_category = Column(enum_column(Category), nullable=True)
    predicted_urgency = Column(enum_column(Urgency), nullable=True)
    confidence_score = Column(Float, nullable=True)  # 0.0 - 1.0
    routed_team = Column(String, nullable=True)

    safety_override_triggered = Column(Boolean, nullable=False, default=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # --- product category (the 13 names on the screens). See app/services/ui.py ---
    ui_category = Column(String, nullable=True)
    original_ui_category = Column(String, nullable=True)  # first system label, set when an agent changes it
    original_urgency = Column(enum_column(Urgency), nullable=True)

    # --- workflow ---
    number = Column(BigInteger, nullable=False)  # MSG-<number>, assigned by a database trigger
    status = Column(String, nullable=False, default="new")  # new | open | pending | resolved
    owner_user_id = Column(Uuid, nullable=True)
    team = Column(String, nullable=True)  # the product team it is routed to
    owner_team = Column(String, nullable=True)
    escalated = Column(Boolean, nullable=False, default=False)
    fraud_status = Column(String, nullable=True)  # flagged | confirmed | safe
    fraud_reasons = Column(ARRAY(Text), nullable=False, default=list)
    label_confirmed = Column(Boolean, nullable=False, default=False)
    corrected = Column(Boolean, nullable=False, default=False)
    first_reply_at = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    handled_by = Column(Uuid, nullable=True)
    handled_at = Column(DateTime(timezone=True), nullable=True)

    # --- where it came from, and what we know about the customer and the order ---
    channel = Column(String, nullable=False, default="Marketplace API")
    kind = Column(String, nullable=False, default="dm")  # dm | comment
    lang = Column(String, nullable=True)
    issue_id = Column(String, nullable=True)
    context = Column(JSONB, nullable=False, default=dict)
    suggested_reply = Column(Text, nullable=True)
    model_version = Column(String, nullable=True)
    source_connection_id = Column(String, nullable=True)
    external_id = Column(String, nullable=True)
    sender_id = Column(String, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
