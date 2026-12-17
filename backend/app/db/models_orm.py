"""ORM models for reports, tasks, communications, audit_log (Phase 2)."""
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import String, DateTime, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import Base


class ReportModel(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    issued: Mapped[Optional[str]] = mapped_column(String(64), index=True)


class TaskModel(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    status: Mapped[Optional[str]] = mapped_column(String(32), index=True)
    focus_reference: Mapped[Optional[str]] = mapped_column(String(256), index=True)  # for has_active_escalation
    authored_on: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    last_modified: Mapped[Optional[str]] = mapped_column(String(64), index=True)


class CommunicationModel(Base):
    __tablename__ = "communications"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    sent: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    delivery_status: Mapped[Optional[str]] = mapped_column(String(32), default="pending")  # pending | sent | failed


class AuditLogModel(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    user_id: Mapped[Optional[str]] = mapped_column(String(128))
    details: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
