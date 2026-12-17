"""Tables behind the workspace screens: replies, notes, activity, settings, clusters,
ops numbers, alerts, investigations and the audit log. Column meanings: see the migration."""

import uuid

from sqlalchemy import (
    ARRAY, BigInteger, Column, Date, DateTime, ForeignKey, ForeignKeyConstraint, Identity, Integer, String, Text, Uuid, func,
)
from sqlalchemy.dialects.postgresql import JSONB

from app.core.database import Base




class MessageReply(Base):
    __tablename__ = "message_replies"
    __table_args__ = (ForeignKeyConstraint(["message_id", "company_id"], ["messages.id", "messages.company_id"], ondelete="CASCADE"),)

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id = Column(Uuid, ForeignKey("companies.id"), nullable=False)
    message_id = Column(Uuid, nullable=False, index=True)
    body = Column(Text, nullable=False)
    by_user = Column(Uuid, nullable=True)
    by_name = Column(String, nullable=False)
    kind = Column(String, nullable=False, default="reply")
    delivery = Column(String, nullable=False, default="internal")
    delivery_error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class MessageNote(Base):
    __tablename__ = "message_notes"
    __table_args__ = (ForeignKeyConstraint(["message_id", "company_id"], ["messages.id", "messages.company_id"], ondelete="CASCADE"),)

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id = Column(Uuid, ForeignKey("companies.id"), nullable=False)
    message_id = Column(Uuid, nullable=False, index=True)
    body = Column(Text, nullable=False)
    by_user = Column(Uuid, nullable=True)
    by_name = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class MessageActivity(Base):
    __tablename__ = "message_activity"
    __table_args__ = (ForeignKeyConstraint(["message_id", "company_id"], ["messages.id", "messages.company_id"], ondelete="CASCADE"),)

    id = Column(BigInteger, Identity(always=True), primary_key=True)
    company_id = Column(Uuid, ForeignKey("companies.id"), nullable=False)
    message_id = Column(Uuid, nullable=False, index=True)
    text = Column(Text, nullable=False)
    by_name = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(BigInteger, Identity(always=True), primary_key=True)
    company_id = Column(Uuid, ForeignKey("companies.id"), nullable=False)
    actor_user = Column(Uuid, nullable=True)
    actor_name = Column(String, nullable=False)
    type = Column(String, nullable=False)
    action = Column(String, nullable=False)
    detail = Column(Text, nullable=False, default="")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class CompanySettings(Base):
    __tablename__ = "company_settings"

    company_id = Column(Uuid, ForeignKey("companies.id"), primary_key=True)
    workspace = Column(JSONB, nullable=False)
    taxonomy = Column(JSONB, nullable=False)
    keywords = Column(JSONB, nullable=False)
    min_confidence = Column(Integer, nullable=False, default=70)
    sla = Column(JSONB, nullable=False)
    privacy = Column(JSONB, nullable=False)
    alert_rules = Column(JSONB, nullable=False)
    ui_category_map = Column(JSONB, nullable=False, default=dict)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_by = Column(Uuid, nullable=True)


class IssueCluster(Base):
    __tablename__ = "issue_clusters"

    company_id = Column(Uuid, ForeignKey("companies.id"), primary_key=True)
    id = Column(String, primary_key=True)
    position = Column(Integer, nullable=False, default=0)
    name = Column(String, nullable=False)
    ui_category = Column(String, nullable=False)
    unit = Column(String, nullable=False, default="orders")
    headline = Column(String, nullable=True)
    hypothesis = Column(Text, nullable=False, default="")
    reply_template = Column(Text, nullable=False, default="")
    keywords = Column(ARRAY(Text), nullable=False, default=list)


class OpsSnapshot(Base):
    __tablename__ = "ops_snapshots"

    company_id = Column(Uuid, ForeignKey("companies.id"), primary_key=True)
    data = Column(JSONB, nullable=False, default=dict)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_by = Column(Uuid, nullable=True)


class AlertState(Base):
    __tablename__ = "alert_states"

    company_id = Column(Uuid, ForeignKey("companies.id"), primary_key=True)
    key = Column(String, primary_key=True)
    status = Column(String, nullable=False)
    count = Column(Integer, nullable=False, default=0)
    until = Column(DateTime(timezone=True), nullable=True)
    updated_by = Column(Uuid, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class SignalState(Base):
    __tablename__ = "signal_states"

    company_id = Column(Uuid, ForeignKey("companies.id"), primary_key=True)
    cluster_id = Column(String, primary_key=True)
    owner_user_id = Column(Uuid, nullable=True)
    status = Column(String, nullable=False, default="open")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class SignalNote(Base):
    __tablename__ = "signal_notes"

    id = Column(BigInteger, Identity(always=True), primary_key=True)
    company_id = Column(Uuid, ForeignKey("companies.id"), nullable=False)
    cluster_id = Column(String, nullable=False)
    body = Column(Text, nullable=False)
    by_name = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Investigation(Base):
    __tablename__ = "investigations"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id = Column(Uuid, ForeignKey("companies.id"), nullable=False)
    number = Column(BigInteger, nullable=False)
    cluster_id = Column(String, nullable=False)
    title = Column(String, nullable=False)
    owner_user_id = Column(Uuid, nullable=True)
    status = Column(String, nullable=False, default="open")
    created_by = Column(Uuid, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Outcome(Base):
    __tablename__ = "outcomes"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id = Column(Uuid, ForeignKey("companies.id"), nullable=False)
    occurred_on = Column(Date, server_default=func.current_date(), nullable=False)
    alert_name = Column(String, nullable=False)
    cluster_id = Column(String, nullable=True)
    action = Column(Text, nullable=False)
    before_rate = Column(String, nullable=False, default="")
    after_rate = Column(String, nullable=False, default="Measuring (7 days)")
    result = Column(String, nullable=False, default="Measuring")
    created_by = Column(Uuid, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
