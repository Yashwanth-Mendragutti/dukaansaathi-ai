from datetime import datetime
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.catalog import utc_now


class TransactionDraft(Base):
    __tablename__ = "transaction_drafts"
    __table_args__ = (
        CheckConstraint(
            "operation_type IN ('sale', 'repayment', 'payment_correction')",
            name="ck_drafts_operation_type",
        ),
        CheckConstraint(
            "confirmation_status IN ('pending', 'needs_clarification', 'blocked', 'ready', 'committed', 'cancelled', 'expired')",
            name="ck_drafts_status",
        ),
        CheckConstraint("draft_version >= 1", name="ck_drafts_version_pos"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    operation_type: Mapped[str] = mapped_column(String(32), nullable=False)
    structured_payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    calculated_preview: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    validation_findings: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    draft_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    confirmation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    committed_transaction_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)


class TransactionCorrection(Base):
    __tablename__ = "transaction_corrections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    original_sale_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sales.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    correction_type: Mapped[str] = mapped_column(String(32), nullable=False)
    previous_values: Mapped[dict] = mapped_column(JSON, nullable=False)
    corrected_values: Mapped[dict] = mapped_column(JSON, nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    confirmation_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_events_entity", "entity_type", "entity_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    before_state: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    after_state: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    actor_identifier: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"
    __table_args__ = (
        UniqueConstraint("operation_scope", "idempotency_key", name="uq_idempotency_scope_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    operation_scope: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    canonical_request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    committed_response: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
