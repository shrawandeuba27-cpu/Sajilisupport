import uuid

from sqlalchemy import Column, DateTime, ForeignKey, ForeignKeyConstraint, String, Uuid, func

from app.core.database import Base
from app.models.message import Category, Urgency, enum_column


class Correction(Base):
    """An agent's correction to a model prediction.

    We keep BOTH the system's original guess and the agent's corrected value, so
    retraining jobs can measure exactly where the model is wrong.
    """

    __tablename__ = "corrections"
    __table_args__ = (
        # same rule as the database: a correction must point at a message of its own company
        ForeignKeyConstraint(
            ["message_id", "company_id"], ["messages.id", "messages.company_id"], ondelete="CASCADE"
        ),
    )

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    message_id = Column(Uuid, nullable=False, index=True)
    company_id = Column(Uuid, ForeignKey("companies.id"), nullable=False, index=True)

    original_category = Column(enum_column(Category), nullable=True)
    corrected_category = Column(enum_column(Category), nullable=True)

    original_urgency = Column(enum_column(Urgency), nullable=True)
    corrected_urgency = Column(enum_column(Urgency), nullable=True)

    original_ui_category = Column(String, nullable=True)
    corrected_ui_category = Column(String, nullable=True)

    corrected_by = Column(Uuid, nullable=True)  # Supabase Auth user id of the agent
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
