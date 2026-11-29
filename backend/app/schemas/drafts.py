from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field

from app.schemas.common import ValidationFinding


class SaleItemInput(BaseModel):
    product_id: int | None = None
    product_query: str | None = None
    quantity: float | None = None
    unit: str | None = None


class SaleDraftPayload(BaseModel):
    customer_id: int | None = None
    customer_query: str | None = None
    items: list[SaleItemInput] = Field(default_factory=list)
    payment_amount_paise: int | None = None
    payment_method: Literal["cash", "upi", "card"] | None = None
    is_credit_sale: bool = False


class RepaymentDraftPayload(BaseModel):
    customer_id: int
    amount_paise: int
    payment_method: Literal["cash", "upi", "card"] | None = None


class PaymentCorrectionDraftPayload(BaseModel):
    sale_id: int
    new_payment_amount_paise: int
    payment_method: Literal["cash", "upi", "card"] | None = None
    reason: str = "Merchant payment correction"


class DraftCreateRequest(BaseModel):
    operation_type: Literal["sale", "repayment", "payment_correction"]
    payload: dict[str, Any]


class DraftUpdateRequest(BaseModel):
    payload: dict[str, Any]


class DraftConfirmRequest(BaseModel):
    expected_draft_version: int
    confirmed: bool
    acknowledged_warning_codes: list[str] = Field(default_factory=list)


class DraftOut(BaseModel):
    id: int
    operation_type: str
    structured_payload: dict[str, Any]
    calculated_preview: dict[str, Any] | None
    validation_findings: list[ValidationFinding]
    guardian_status: str
    draft_version: int
    created_at: datetime
    expires_at: datetime
    confirmation_status: str
    committed_transaction_ref: str | None = None


class SaleItemOut(BaseModel):
    id: int
    product_id: int
    quantity_base: int
    base_unit: str = "piece"
    product_name_snapshot: str
    pricing_unit_snapshot_base: int
    unit_price_snapshot_paise: int
    line_total_paise: int


class PaymentOut(BaseModel):
    id: int
    sale_id: int | None
    customer_id: int | None
    amount_paise: int
    payment_method: str
    payment_kind: str
    verification_status: str
    created_at: datetime


class SaleOut(BaseModel):
    id: int
    customer_id: int | None
    total_amount_paise: int
    status: str
    version: int
    created_at: datetime
    confirmation_metadata: dict[str, Any] | None
    items: list[SaleItemOut]
    payments: list[PaymentOut] = []
    effective_paid_paise: int = 0
    credit_created_paise: int = 0


class AuditEventOut(BaseModel):
    id: int
    entity_type: str
    entity_id: str
    action: str
    before_state: dict[str, Any] | None
    after_state: dict[str, Any] | None
    actor_identifier: str
    created_at: datetime
