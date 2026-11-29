from datetime import datetime, timedelta, timezone
from typing import Any
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import immediate_transaction
from app.models import (
    AuditEvent,
    IdempotencyRecord,
    Payment,
    Product,
    Sale,
    SaleItem,
    TransactionCorrection,
    TransactionDraft,
)
from app.schemas.common import ValidationFinding
from app.schemas.drafts import DraftConfirmRequest, DraftOut
from app.services.exceptions import DomainError
from app.services.inventory_service import deduct_stock
from app.services.ledger_service import add_credit_entry
from app.services.transaction_guardian import (
    validate_payment_correction_payload,
    validate_repayment_payload,
    validate_sale_payload,
)
from app.utils.money import canonical_hash


def _validate_by_type(
    db: Session, operation_type: str, payload: dict[str, Any]
) -> tuple[dict[str, Any], list[ValidationFinding], str, str]:
    if operation_type == "sale":
        return validate_sale_payload(db, payload)
    if operation_type == "repayment":
        return validate_repayment_payload(db, payload)
    if operation_type == "payment_correction":
        return validate_payment_correction_payload(db, payload)
    raise DomainError("INVALID_OPERATION_TYPE", f"Unsupported operation_type: {operation_type}", 400)


def _to_draft_out(draft: TransactionDraft, guardian_status: str | None = None) -> DraftOut:
    findings = [ValidationFinding.model_validate(f) for f in (draft.validation_findings or [])]
    if guardian_status is None:
        if draft.confirmation_status == "blocked":
            guardian_status = "Blocked"
        elif draft.confirmation_status == "needs_clarification":
            guardian_status = "Needs clarification"
        elif any(f.code == "POSSIBLE_DUPLICATE_TRANSACTION" for f in findings):
            guardian_status = "Duplicate suspected"
        elif draft.confirmation_status == "ready":
            guardian_status = "Awaiting confirmation"
        else:
            guardian_status = "Verified by implemented deterministic checks"

    return DraftOut(
        id=draft.id,
        operation_type=draft.operation_type,
        structured_payload=draft.structured_payload,
        calculated_preview=draft.calculated_preview,
        validation_findings=findings,
        guardian_status=guardian_status,
        draft_version=draft.draft_version,
        created_at=draft.created_at,
        expires_at=draft.expires_at,
        confirmation_status=draft.confirmation_status,
        committed_transaction_ref=draft.committed_transaction_ref,
    )


def create_draft(db: Session, operation_type: str, payload: dict[str, Any]) -> DraftOut:
    settings = get_settings()
    preview, findings, guardian_status, draft_status = _validate_by_type(db, operation_type, payload)

    now = datetime.now(timezone.utc)
    draft = TransactionDraft(
        operation_type=operation_type,
        structured_payload=payload,
        calculated_preview=preview,
        validation_findings=[f.model_dump() for f in findings],
        draft_version=1,
        created_at=now,
        expires_at=now + timedelta(minutes=settings.DRAFT_EXPIRATION_MINUTES),
        confirmation_status=draft_status,
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return _to_draft_out(draft, guardian_status)


def get_draft(db: Session, draft_id: int) -> DraftOut:
    draft = db.get(TransactionDraft, draft_id)
    if draft is None:
        raise DomainError("DRAFT_NOT_FOUND", f"Draft {draft_id} not found.", 404)
    return _to_draft_out(draft)


def update_draft(db: Session, draft_id: int, payload: dict[str, Any]) -> DraftOut:
    draft = db.get(TransactionDraft, draft_id)
    if draft is None:
        raise DomainError("DRAFT_NOT_FOUND", f"Draft {draft_id} not found.", 404)
    if draft.confirmation_status in ("committed", "cancelled", "expired"):
        raise DomainError(
            "DRAFT_IMMUTABLE",
            f"Cannot update draft in status '{draft.confirmation_status}'.",
            409,
        )

    preview, findings, guardian_status, draft_status = _validate_by_type(
        db, draft.operation_type, payload
    )
    draft.structured_payload = payload
    draft.calculated_preview = preview
    draft.validation_findings = [f.model_dump() for f in findings]
    draft.draft_version += 1
    draft.confirmation_status = draft_status

    db.commit()
    db.refresh(draft)
    return _to_draft_out(draft, guardian_status)


def cancel_draft(db: Session, draft_id: int) -> DraftOut:
    draft = db.get(TransactionDraft, draft_id)
    if draft is None:
        raise DomainError("DRAFT_NOT_FOUND", f"Draft {draft_id} not found.", 404)
    if draft.confirmation_status == "committed":
        raise DomainError("DRAFT_ALREADY_COMMITTED", "Cannot cancel an already committed draft.", 409)
    if draft.confirmation_status != "cancelled":
        draft.confirmation_status = "cancelled"
        db.commit()
        db.refresh(draft)
    return _to_draft_out(draft)


def _record_audit(
    db: Session,
    entity_type: str,
    entity_id: str,
    action: str,
    before_state: dict | None,
    after_state: dict | None,
    actor: str,
) -> None:
    db.add(
        AuditEvent(
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            before_state=before_state,
            after_state=after_state,
            actor_identifier=actor,
        )
    )


def confirm_draft(
    db: Session,
    draft_id: int,
    req: DraftConfirmRequest,
    idempotency_key: str,
    actor: str | None = None,
) -> dict[str, Any]:
    if not idempotency_key or not idempotency_key.strip():
        raise DomainError("MISSING_IDEMPOTENCY_KEY", "Idempotency-Key header is required.", 400)
    if not req.confirmed:
        raise DomainError("CONFIRMATION_REQUIRED", "Explicit confirmed=true is required.", 400)

    settings = get_settings()
    actor_id = actor or settings.DEMO_MERCHANT_ACTOR
    op_scope = f"confirm_draft:{draft_id}"
    req_hash = canonical_hash(
        {
            "draft_id": draft_id,
            "expected_draft_version": req.expected_draft_version,
            "confirmed": req.confirmed,
            "acknowledged_warning_codes": sorted(req.acknowledged_warning_codes),
        }
    )

    with immediate_transaction(db):
        # 1. Idempotency check
        existing_idem = db.scalar(
            select(IdempotencyRecord)
            .where(IdempotencyRecord.operation_scope == op_scope)
            .where(IdempotencyRecord.idempotency_key == idempotency_key)
        )
        if existing_idem is not None:
            if existing_idem.canonical_request_hash != req_hash:
                raise DomainError(
                    "IDEMPOTENCY_CONFLICT",
                    "Idempotency-Key already used with a different request payload.",
                    409,
                )
            return existing_idem.committed_response

        # 2. Load and validate draft state
        draft = db.get(TransactionDraft, draft_id)
        if draft is None:
            raise DomainError("DRAFT_NOT_FOUND", f"Draft {draft_id} not found.", 404)

        if draft.confirmation_status == "committed":
            raise DomainError(
                "DRAFT_ALREADY_COMMITTED",
                f"Draft {draft_id} is already committed ({draft.committed_transaction_ref}).",
                409,
            )
        if draft.confirmation_status == "cancelled":
            raise DomainError("DRAFT_CANCELLED", f"Draft {draft_id} has been cancelled.", 409)

        now = datetime.now(timezone.utc)
        expires_at = draft.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if now > expires_at or draft.confirmation_status == "expired":
            draft.confirmation_status = "expired"
            db.flush()
            raise DomainError("DRAFT_EXPIRED", f"Draft {draft_id} has expired.", 409)

        if draft.draft_version != req.expected_draft_version:
            raise DomainError(
                "STALE_DRAFT_VERSION",
                f"Expected draft version {req.expected_draft_version}, but current version is {draft.draft_version}.",
                409,
            )

        # 3. Revalidate against current DB state inside BEGIN IMMEDIATE
        previous_preview = draft.calculated_preview
        preview, findings, _, new_status = _validate_by_type(
            db, draft.operation_type, draft.structured_payload
        )

        if new_status in ("blocked", "needs_clarification"):
            draft.calculated_preview = preview
            draft.validation_findings = [f.model_dump() for f in findings]
            draft.confirmation_status = new_status
            db.flush()
            raise DomainError(
                "VALIDATION_FAILED",
                "Draft cannot be confirmed due to validation errors or unresolved clarifications.",
                422,
                details=[f.model_dump() for f in findings],
            )

        # Check if material preview values changed (e.g., catalog price changed)
        if previous_preview != preview:
            draft.calculated_preview = preview
            draft.validation_findings = [f.model_dump() for f in findings]
            draft.draft_version += 1
            draft.confirmation_status = new_status
            db.flush()
            raise DomainError(
                "PREVIEW_CHANGED",
                "Catalog prices or financial preview changed since draft creation. Review refreshed preview and confirm again.",
                409,
                details={"new_draft_version": draft.draft_version, "new_preview": preview},
            )

        # Check required warning acknowledgments
        required_acks = {f.code for f in findings if f.requires_acknowledgment}
        missing_acks = required_acks - set(req.acknowledged_warning_codes)
        if missing_acks:
            raise DomainError(
                "WARNING_ACKNOWLEDGMENT_REQUIRED",
                f"Explicit acknowledgment required for warnings: {sorted(missing_acks)}",
                422,
                details={"missing_acknowledgments": sorted(missing_acks)},
            )

        # 4. Execute atomic commit by operation_type
        if draft.operation_type == "sale":
            result = _commit_sale(db, draft, preview, actor_id, idempotency_key)
        elif draft.operation_type == "repayment":
            result = _commit_repayment(db, draft, preview, actor_id, idempotency_key)
        elif draft.operation_type == "payment_correction":
            result = _commit_payment_correction(db, draft, preview, actor_id, idempotency_key)
        else:
            raise DomainError("INVALID_OPERATION_TYPE", "Unsupported operation type", 400)

        draft.confirmation_status = "committed"
        draft.committed_transaction_ref = result["transaction_ref"]

        db.add(
            IdempotencyRecord(
                operation_scope=op_scope,
                idempotency_key=idempotency_key,
                canonical_request_hash=req_hash,
                committed_response=result,
            )
        )
        db.flush()
        return result


def _commit_sale(
    db: Session,
    draft: TransactionDraft,
    preview: dict[str, Any],
    actor_id: str,
    idempotency_key: str,
) -> dict[str, Any]:
    sale = Sale(
        customer_id=preview["customer_id"],
        total_amount_paise=preview["sale_total_paise"],
        status="committed",
        version=1,
        confirmation_metadata={
            "draft_id": draft.id,
            "draft_version": draft.draft_version,
            "actor": actor_id,
            "idempotency_key": idempotency_key,
        },
    )
    db.add(sale)
    db.flush()

    for item in preview["items"]:
        product = db.get(Product, item["product_id"])
        if product is None or not product.is_active:
            raise DomainError("PRODUCT_UNAVAILABLE", f"Product {item['product_id']} unavailable.", 409)
        if product.current_stock_base < item["quantity_base"]:
            raise DomainError(
                "INSUFFICIENT_STOCK",
                f"Insufficient stock for {product.name}.",
                409,
            )

        db.add(
            SaleItem(
                sale_id=sale.id,
                product_id=product.id,
                quantity_base=item["quantity_base"],
                product_name_snapshot=product.name,
                pricing_unit_snapshot_base=product.pricing_unit_quantity_base,
                unit_price_snapshot_paise=product.unit_price_paise,
                line_total_paise=item["line_total_paise"],
            )
        )
        deduct_stock(db, product, item["quantity_base"], sale_id=sale.id)

    payment_id: int | None = None
    if preview["payment_amount_paise"] > 0:
        method = preview["payment_method"]
        ver_status = "merchant_reported" if method == "upi" else "merchant_recorded"
        payment = Payment(
            sale_id=sale.id,
            customer_id=preview["customer_id"],
            amount_paise=preview["payment_amount_paise"],
            payment_method=method,
            payment_kind="sale_receipt",
            verification_status=ver_status,
        )
        db.add(payment)
        db.flush()
        payment_id = payment.id

    if preview["credit_created_paise"] > 0:
        add_credit_entry(
            db,
            customer_id=preview["customer_id"],
            amount_paise=preview["credit_created_paise"],
            reason="sale_credit",
            sale_id=sale.id,
        )

    _record_audit(
        db,
        entity_type="sale",
        entity_id=str(sale.id),
        action="sale_confirmed",
        before_state=None,
        after_state={
            "sale_id": sale.id,
            "total_amount_paise": sale.total_amount_paise,
            "payment_amount_paise": preview["payment_amount_paise"],
            "credit_created_paise": preview["credit_created_paise"],
            "payment_id": payment_id,
        },
        actor=actor_id,
    )

    return {
        "transaction_ref": f"sale:{sale.id}",
        "operation_type": "sale",
        "sale_id": sale.id,
        "total_amount_paise": sale.total_amount_paise,
        "payment_amount_paise": preview["payment_amount_paise"],
        "credit_created_paise": preview["credit_created_paise"],
    }


def _commit_repayment(
    db: Session,
    draft: TransactionDraft,
    preview: dict[str, Any],
    actor_id: str,
    idempotency_key: str,
) -> dict[str, Any]:
    method = preview["payment_method"]
    ver_status = "merchant_reported" if method == "upi" else "merchant_recorded"
    payment = Payment(
        sale_id=None,
        customer_id=preview["customer_id"],
        amount_paise=preview["amount_paise"],
        payment_method=method,
        payment_kind="credit_repayment",
        verification_status=ver_status,
    )
    db.add(payment)
    db.flush()

    add_credit_entry(
        db,
        customer_id=preview["customer_id"],
        amount_paise=-preview["amount_paise"],
        reason="credit_repayment",
        payment_id=payment.id,
    )

    _record_audit(
        db,
        entity_type="customer_credit",
        entity_id=str(preview["customer_id"]),
        action="repayment_confirmed",
        before_state={"outstanding_credit_paise": preview["previous_outstanding_credit_paise"]},
        after_state={
            "payment_id": payment.id,
            "amount_paise": preview["amount_paise"],
            "outstanding_credit_paise": preview["new_outstanding_credit_paise"],
        },
        actor=actor_id,
    )

    return {
        "transaction_ref": f"repayment:{payment.id}",
        "operation_type": "repayment",
        "payment_id": payment.id,
        "customer_id": preview["customer_id"],
        "amount_paise": preview["amount_paise"],
        "new_outstanding_credit_paise": preview["new_outstanding_credit_paise"],
    }


def _commit_payment_correction(
    db: Session,
    draft: TransactionDraft,
    preview: dict[str, Any],
    actor_id: str,
    idempotency_key: str,
) -> dict[str, Any]:
    sale = db.get(Sale, preview["sale_id"])
    if sale is None:
        raise DomainError("SALE_NOT_FOUND", f"Sale {preview['sale_id']} not found.", 404)

    method = preview["payment_method"]
    ver_status = "merchant_reported" if method == "upi" else "merchant_recorded"
    adj_payment = Payment(
        sale_id=sale.id,
        customer_id=sale.customer_id,
        amount_paise=preview["payment_delta_paise"],
        payment_method=method,
        payment_kind="payment_adjustment",
        verification_status=ver_status,
    )
    db.add(adj_payment)
    db.flush()

    if sale.customer_id is not None and preview["credit_delta_paise"] != 0:
        add_credit_entry(
            db,
            customer_id=sale.customer_id,
            amount_paise=preview["credit_delta_paise"],
            reason="payment_correction_adjustment",
            sale_id=sale.id,
            payment_id=adj_payment.id,
        )

    correction = TransactionCorrection(
        original_sale_id=sale.id,
        correction_type="payment_amount",
        previous_values={"effective_paid_paise": preview["previous_paid_paise"]},
        corrected_values={"effective_paid_paise": preview["new_payment_amount_paise"]},
        reason=preview["reason"],
        confirmation_metadata={
            "draft_id": draft.id,
            "draft_version": draft.draft_version,
            "actor": actor_id,
            "idempotency_key": idempotency_key,
        },
    )
    db.add(correction)
    sale.version += 1
    db.flush()

    _record_audit(
        db,
        entity_type="sale",
        entity_id=str(sale.id),
        action="payment_correction_confirmed",
        before_state={"effective_paid_paise": preview["previous_paid_paise"]},
        after_state={
            "effective_paid_paise": preview["new_payment_amount_paise"],
            "adjustment_payment_id": adj_payment.id,
            "correction_id": correction.id,
        },
        actor=actor_id,
    )

    return {
        "transaction_ref": f"correction:{correction.id}",
        "operation_type": "payment_correction",
        "sale_id": sale.id,
        "correction_id": correction.id,
        "adjustment_payment_id": adj_payment.id,
        "effective_paid_paise": preview["new_payment_amount_paise"],
    }
