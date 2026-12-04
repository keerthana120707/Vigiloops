from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    username = Column(String(100), unique=True, index=True, nullable=False)
    full_name = Column(String(150), nullable=False)
    role = Column(String(50), default="reporter", nullable=False)  # admin | operator | reporter
    department = Column(String(100), default="Engineering", nullable=False)
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    reported_incidents = relationship("Incident", back_populates="reporter", foreign_keys="Incident.reporter_id")


class ManagedService(Base):
    __tablename__ = "managed_services"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, index=True, nullable=False)
    display_name = Column(String(150), nullable=False)
    category = Column(String(100), nullable=False)
    status = Column(String(50), default="healthy", nullable=False)  # healthy | degraded | down
    latency_ms = Column(Float, default=42.0, nullable=False)
    error_rate = Column(Float, default=0.0, nullable=False)
    cache_entries = Column(Integer, default=120, nullable=False)
    active_connections = Column(Integer, default=24, nullable=False)
    last_checked_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Runbook(Base):
    __tablename__ = "runbooks"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(50), unique=True, index=True, nullable=False)
    title = Column(String(200), nullable=False)
    category = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    risk_level = Column(String(30), default="safe", nullable=False)  # safe | sensitive
    requires_approval = Column(Boolean, default=False, nullable=False)
    target_service = Column(String(120), nullable=True)
    estimated_duration_sec = Column(Integer, default=15, nullable=False)
    steps_json = Column(Text, nullable=False)  # JSON array of strings
    verification_rule = Column(String(120), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Incident(Base):
    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True, index=True)
    ticket_key = Column(String(30), unique=True, index=True, nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    affected_system = Column(String(150), default="general", nullable=False)
    environment = Column(String(50), default="production", nullable=False)
    error_logs = Column(Text, nullable=True)

    reporter_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    assigned_to = Column(String(150), nullable=True)

    category = Column(String(100), default="Uncategorized", nullable=False)
    priority = Column(String(10), default="P3", nullable=False)  # P1 | P2 | P3 | P4
    status = Column(String(40), default="open", nullable=False)
    # Valid statuses: open, triaged, duplicate, awaiting_approval, in_progress, verifying, resolved, escalated

    ai_status = Column(String(40), default="pending", nullable=False)  # gemini_success | unavailable | error | pending
    triage_engine = Column(String(40), default="pending", nullable=False)  # gemini | rule_based_fallback | pending
    ai_summary = Column(Text, nullable=True)
    ai_reasoning = Column(Text, nullable=True)
    ai_confidence = Column(Float, nullable=True)
    ai_error_detail = Column(Text, nullable=True)

    duplicate_of_id = Column(Integer, ForeignKey("incidents.id"), nullable=True)
    similarity_score = Column(Float, nullable=True)

    recommended_runbook_id = Column(Integer, ForeignKey("runbooks.id"), nullable=True)

    verification_status = Column(String(30), default="pending", nullable=False)  # pending | passed | failed
    verification_notes = Column(Text, nullable=True)

    escalated_to = Column(String(150), nullable=True)
    escalation_reason = Column(Text, nullable=True)
    escalated_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    reporter = relationship("User", back_populates="reported_incidents", foreign_keys=[reporter_id])
    recommended_runbook = relationship("Runbook", foreign_keys=[recommended_runbook_id])
    duplicate_of = relationship("Incident", remote_side=[id], foreign_keys=[duplicate_of_id])
    history = relationship("ActionHistory", back_populates="incident", order_by="ActionHistory.created_at.asc()", cascade="all, delete-orphan")
    approvals = relationship("ApprovalRequest", back_populates="incident", order_by="ApprovalRequest.created_at.desc()", cascade="all, delete-orphan")


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(Integer, ForeignKey("incidents.id"), nullable=False)
    runbook_id = Column(Integer, ForeignKey("runbooks.id"), nullable=False)
    requested_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    status = Column(String(30), default="pending", nullable=False)  # pending | approved | rejected | executed
    justification = Column(Text, nullable=False)
    reviewed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    review_comment = Column(Text, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    incident = relationship("Incident", back_populates="approvals")
    runbook = relationship("Runbook")
    requested_by = relationship("User", foreign_keys=[requested_by_id])
    reviewed_by = relationship("User", foreign_keys=[reviewed_by_id])


class ActionHistory(Base):
    __tablename__ = "action_history"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(Integer, ForeignKey("incidents.id"), nullable=False, index=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    actor_name = Column(String(150), nullable=False)
    action_type = Column(String(60), nullable=False)
    message = Column(Text, nullable=False)
    details_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    incident = relationship("Incident", back_populates="history")
