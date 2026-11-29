from datetime import datetime, timedelta, timezone
from typing import Any
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Customer, Payment, Product, Sale
from app.schemas.common import ValidationFinding
from app.schemas.drafts import (
    PaymentCorrectionDraftPayload,
    RepaymentDraftPayload,
    SaleDraftPayload,
)
from app.services.inventory_service import search_products
from app.services.ledger_service import get_customer_outstanding_credit, search_customers
from app.utils.money import calculate_line_total_paise, convert_to_base_units


def _determine_status_and_draft_state(findings: list[ValidationFinding]) -> tuple[str, str]:
    """
    Returns (guardian_status, draft_confirmation_status).
    """
    has_error = any(f.severity == "error" for f in findings)
    if has_error:
        return "Blocked", "blocked"

    has_clarification = any(f.severity == "clarification" for f in findings)
    if has_clarification:
        return "Needs clarification", "needs_clarification"

    has_duplicate = any(f.code == "POSSIBLE_DUPLICATE_TRANSACTION" for f in findings)
    if has_duplicate:
        return "Duplicate suspected", "ready"

    return "Verified by implemented deterministic checks", "ready"


def validate_sale_payload(
    db: Session,
    raw_payload: dict[str, Any],
) -> tuple[dict[str, Any], list[ValidationFinding], str, str]:
    settings = get_settings()
    findings: list[ValidationFinding] = []
    payload = SaleDraftPayload.model_validate(raw_payload)

    # 1. Resolve customer
    resolved_customer: Customer | None = None
    if payload.customer_id is not None:
        resolved_customer = db.get(Customer, payload.customer_id)
        if resolved_customer is None or not resolved_customer.is_active:
            findings.append(
                ValidationFinding(
                    code="INVALID_CUSTOMER",
                    severity="error",
                    field="customer_id",
                    message=f"Customer ID {payload.customer_id} does not exist or is inactive.",
                    suggested_action="Select a valid active customer.",
                    blocks_confirmation=True,
                )
            )
    elif payload.customer_query:
        matches = search_customers(db, payload.customer_query)
        if len(matches) == 0:
            findings.append(
                ValidationFinding(
                    code="INVALID_CUSTOMER",
                    severity="error",
                    field="customer_query",
                    message=f"No customer found matching '{payload.customer_query}'.",
                    suggested_action="Provide a valid customer ID or name.",
                    blocks_confirmation=True,
                )
            )
        elif len(matches) > 1:
            findings.append(
                ValidationFinding(
                    code="AMBIGUOUS_CUSTOMER",
                    severity="clarification",
                    field="customer_query",
                    message=f"Multiple customers match '{payload.customer_query}'. Please clarify.",
                    suggested_action="Select the intended customer_id.",
                    blocks_confirmation=True,
                    options=[{"id": c.id, "name": c.name, "phone": c.phone} for c in matches],
                )
            )
        else:
            resolved_customer = matches[0]

    # 2. Validate items
    if not payload.items:
        findings.append(
            ValidationFinding(
                code="EMPTY_ITEMS",
                severity="error",
                field="items",
                message="A sale must contain at least one item.",
                suggested_action="Add at least one product item.",
                blocks_confirmation=True,
            )
        )

    preview_items: list[dict[str, Any]] = []
    sale_total_paise = 0

    for idx, item in enumerate(payload.items):
        field_prefix = f"items[{idx}]"
        product: Product | None = None

        if item.product_id is not None:
            product = db.get(Product, item.product_id)
            if product is None:
                findings.append(
                    ValidationFinding(
                        code="UNKNOWN_PRODUCT",
                        severity="error",
                        field=f"{field_prefix}.product_id",
                        message=f"Product ID {item.product_id} not found.",
                        suggested_action="Select a valid product.",
                        blocks_confirmation=True,
                    )
                )
                continue
        elif item.product_query:
            matches = search_products(db, item.product_query)
            if len(matches) == 0:
                findings.append(
                    ValidationFinding(
                        code="UNKNOWN_PRODUCT",
                        severity="error",
                        field=f"{field_prefix}.product_query",
                        message=f"No product found matching '{item.product_query}'.",
                        suggested_action="Check product name or alias.",
                        blocks_confirmation=True,
                    )
                )
                continue
            elif len(matches) > 1:
                findings.append(
                    ValidationFinding(
                        code="AMBIGUOUS_PRODUCT",
                        severity="clarification",
                        field=f"{field_prefix}.product_query",
                        message=f"Multiple products match '{item.product_query}'. Which one did you mean?",
                        suggested_action="Specify the exact product_id.",
                        blocks_confirmation=True,
                        options=[
                            {
                                "id": p.id,
                                "name": p.name,
                                "brand": p.brand,
                                "unit_price_paise": p.unit_price_paise,
                                "selling_unit_label": p.selling_unit_label,
                            }
                            for p in matches
                        ],
                    )
                )
                continue
            else:
                product = matches[0]
        else:
            findings.append(
                ValidationFinding(
                    code="UNRESOLVED_PRODUCT",
                    severity="clarification",
                    field=field_prefix,
                    message="Product identity is missing.",
                    suggested_action="Provide product_id or product_query.",
                    blocks_confirmation=True,
                )
            )
            continue

        if not product.is_active:
            findings.append(
                ValidationFinding(
                    code="INACTIVE_PRODUCT",
                    severity="error",
                    field=f"{field_prefix}.product_id",
                    message=f"Product '{product.name}' is inactive.",
                    suggested_action="Choose an active product.",
                    blocks_confirmation=True,
                )
            )
            continue

        if item.quantity is None:
            findings.append(
                ValidationFinding(
                    code="MISSING_QUANTITY",
                    severity="clarification",
                    field=f"{field_prefix}.quantity",
                    message=f"Quantity is missing for '{product.name}'.",
                    suggested_action="Provide a positive quantity.",
                    blocks_confirmation=True,
                )
            )
            continue

        if item.quantity <= 0:
            findings.append(
                ValidationFinding(
                    code="INVALID_QUANTITY",
                    severity="error",
                    field=f"{field_prefix}.quantity",
                    message=f"Quantity must be greater than zero for '{product.name}'.",
                    suggested_action="Provide a positive quantity.",
                    blocks_confirmation=True,
                )
            )
            continue

        qty_base = convert_to_base_units(item.quantity, item.unit, product.base_unit)
        if qty_base is None or qty_base <= 0:
            findings.append(
                ValidationFinding(
                    code="UNSUPPORTED_UNIT",
                    severity="error",
                    field=f"{field_prefix}.unit",
                    message=f"Unit '{item.unit}' is not supported for '{product.name}' (base unit: {product.base_unit}).",
                    suggested_action=f"Use a valid unit compatible with {product.base_unit}.",
                    blocks_confirmation=True,
                )
            )
            continue

        if qty_base > product.current_stock_base:
            findings.append(
                ValidationFinding(
                    code="INSUFFICIENT_STOCK",
                    severity="error",
                    field=f"{field_prefix}.quantity",
                    message=(
                        f"Insufficient stock for '{product.name}': requested {qty_base} {product.base_unit}, "
                        f"available {product.current_stock_base} {product.base_unit}."
                    ),
                    suggested_action="Reduce quantity or restock inventory.",
                    blocks_confirmation=True,
                )
            )
            continue

        # Warnings
        if qty_base > product.pricing_unit_quantity_base * settings.SUSPICIOUS_QUANTITY_MULTIPLIER:
            findings.append(
                ValidationFinding(
                    code="UNUSUALLY_LARGE_QUANTITY",
                    severity="warning",
                    field=f"{field_prefix}.quantity",
                    message=f"Unusually large quantity ({qty_base} {product.base_unit}) for '{product.name}'.",
                    suggested_action="Verify quantity and acknowledge if intended.",
                    blocks_confirmation=False,
                    requires_acknowledgment=True,
                )
            )

        remaining_after = product.current_stock_base - qty_base
        if remaining_after <= product.low_stock_threshold_base:
            findings.append(
                ValidationFinding(
                    code="LOW_REMAINING_STOCK",
                    severity="warning",
                    field=f"{field_prefix}.quantity",
                    message=f"Remaining stock for '{product.name}' will be {remaining_after} {product.base_unit} (at or below threshold).",
                    suggested_action="Plan to restock soon.",
                    blocks_confirmation=False,
                    requires_acknowledgment=False,
                )
            )

        line_total = calculate_line_total_paise(
            qty_base, product.unit_price_paise, product.pricing_unit_quantity_base
        )
        sale_total_paise += line_total
        preview_items.append(
            {
                "product_id": product.id,
                "product_name": product.name,
                "quantity_base": qty_base,
                "base_unit": product.base_unit,
                "pricing_unit_quantity_base": product.pricing_unit_quantity_base,
                "unit_price_paise": product.unit_price_paise,
                "line_total_paise": line_total,
            }
        )

    # 3. Payment & Credit validation
    payment_amount = payload.payment_amount_paise
    if payment_amount is None and not payload.is_credit_sale:
        findings.append(
            ValidationFinding(
                code="MISSING_PAYMENT_INFO",
                severity="clarification",
                field="payment_amount_paise",
                message="Payment amount is missing. Specify how much was paid (or mark as credit sale).",
                suggested_action="Provide payment_amount_paise or set is_credit_sale=true.",
                blocks_confirmation=True,
            )
        )
        payment_amount_calc = 0
    else:
        payment_amount_calc = payment_amount or 0

    if payment_amount_calc < 0:
        findings.append(
            ValidationFinding(
                code="NEGATIVE_PAYMENT",
                severity="error",
                field="payment_amount_paise",
                message="Payment amount cannot be negative.",
                suggested_action="Provide a non-negative payment amount.",
                blocks_confirmation=True,
            )
        )

    if payment_amount_calc > 0 and payload.payment_method is None:
        findings.append(
            ValidationFinding(
                code="MISSING_PAYMENT_METHOD",
                severity="clarification",
                field="payment_method",
                message="Payment method is required when a payment amount is recorded.",
                suggested_action="Specify payment_method: cash, upi, or card.",
                blocks_confirmation=True,
                options=[{"method": "cash"}, {"method": "upi"}, {"method": "card"}],
            )
        )

    if not any(f.severity == "error" or f.severity == "clarification" for f in findings):
        if payment_amount_calc > sale_total_paise:
            findings.append(
                ValidationFinding(
                    code="PAYMENT_EXCEEDS_TOTAL",
                    severity="error",
                    field="payment_amount_paise",
                    message=f"Payment ({payment_amount_calc} paise) cannot exceed sale total ({sale_total_paise} paise).",
                    suggested_action="Reduce payment_amount_paise to at most the sale total.",
                    blocks_confirmation=True,
                )
            )

    credit_created_paise = max(0, sale_total_paise - payment_amount_calc)
    if credit_created_paise > 0 and resolved_customer is None:
        findings.append(
            ValidationFinding(
                code="MISSING_CUSTOMER_FOR_CREDIT",
                severity="error",
                field="customer_id",
                message="A valid customer is required for credit or partial-payment sales.",
                suggested_action="Select a customer for this credit sale.",
                blocks_confirmation=True,
            )
        )

    # 4. Possible duplicate sale detection (short window, same customer & total)
    if (
        not any(f.severity == "error" for f in findings)
        and sale_total_paise > 0
        and resolved_customer is not None
    ):
        window_start = datetime.now(timezone.utc) - timedelta(seconds=settings.DUPLICATE_WINDOW_SECONDS)
        recent_dup = db.scalar(
            select(Sale)
            .where(Sale.customer_id == resolved_customer.id)
            .where(Sale.total_amount_paise == sale_total_paise)
            .where(Sale.created_at >= window_start)
            .limit(1)
        )
        if recent_dup is not None:
            findings.append(
                ValidationFinding(
                    code="POSSIBLE_DUPLICATE_TRANSACTION",
                    severity="warning",
                    field="items",
                    message=(
                        f"A sale of {sale_total_paise} paise for '{resolved_customer.name}' was already "
                        f"recorded within the last {settings.DUPLICATE_WINDOW_SECONDS} seconds."
                    ),
                    suggested_action="Confirm only if this is a separate legitimate sale.",
                    blocks_confirmation=False,
                    requires_acknowledgment=True,
                )
            )

    preview = {
        "customer_id": resolved_customer.id if resolved_customer else None,
        "customer_name": resolved_customer.name if resolved_customer else None,
        "items": preview_items,
        "sale_total_paise": sale_total_paise,
        "payment_amount_paise": payment_amount_calc,
        "payment_method": payload.payment_method,
        "credit_created_paise": credit_created_paise,
    }
    guardian_status, draft_status = _determine_status_and_draft_state(findings)
    return preview, findings, guardian_status, draft_status


def validate_repayment_payload(
    db: Session,
    raw_payload: dict[str, Any],
) -> tuple[dict[str, Any], list[ValidationFinding], str, str]:
    findings: list[ValidationFinding] = []
    payload = RepaymentDraftPayload.model_validate(raw_payload)

    customer = db.get(Customer, payload.customer_id)
    if customer is None or not customer.is_active:
        findings.append(
            ValidationFinding(
                code="INVALID_CUSTOMER",
                severity="error",
                field="customer_id",
                message=f"Customer ID {payload.customer_id} not found or inactive.",
                suggested_action="Select a valid active customer.",
                blocks_confirmation=True,
            )
        )
        outstanding = 0
    else:
        outstanding = get_customer_outstanding_credit(db, customer.id)

    if payload.amount_paise <= 0:
        findings.append(
            ValidationFinding(
                code="NEGATIVE_PAYMENT",
                severity="error",
                field="amount_paise",
                message="Repayment amount must be positive.",
                suggested_action="Provide a positive repayment amount.",
                blocks_confirmation=True,
            )
        )

    if customer is not None and payload.amount_paise > outstanding:
        findings.append(
            ValidationFinding(
                code="EXCESSIVE_REPAYMENT",
                severity="error",
                field="amount_paise",
                message=f"Repayment ({payload.amount_paise} paise) exceeds outstanding credit ({outstanding} paise).",
                suggested_action="Reduce repayment amount to at most the outstanding balance.",
                blocks_confirmation=True,
            )
        )

    if payload.payment_method is None:
        findings.append(
            ValidationFinding(
                code="MISSING_PAYMENT_METHOD",
                severity="clarification",
                field="payment_method",
                message="Payment method is required for repayment.",
                suggested_action="Specify payment_method: cash, upi, or card.",
                blocks_confirmation=True,
                options=[{"method": "cash"}, {"method": "upi"}, {"method": "card"}],
            )
        )

    preview = {
        "customer_id": payload.customer_id,
        "customer_name": customer.name if customer else None,
        "amount_paise": payload.amount_paise,
        "payment_method": payload.payment_method,
        "previous_outstanding_credit_paise": outstanding,
        "new_outstanding_credit_paise": max(0, outstanding - payload.amount_paise),
    }
    guardian_status, draft_status = _determine_status_and_draft_state(findings)
    return preview, findings, guardian_status, draft_status


def validate_payment_correction_payload(
    db: Session,
    raw_payload: dict[str, Any],
) -> tuple[dict[str, Any], list[ValidationFinding], str, str]:
    findings: list[ValidationFinding] = []
    payload = PaymentCorrectionDraftPayload.model_validate(raw_payload)

    sale = db.get(Sale, payload.sale_id)
    if sale is None:
        findings.append(
            ValidationFinding(
                code="INVALID_CORRECTION",
                severity="error",
                field="sale_id",
                message=f"Sale ID {payload.sale_id} not found.",
                suggested_action="Provide a valid sale_id.",
                blocks_confirmation=True,
            )
        )
        preview = {"sale_id": payload.sale_id}
        guardian_status, draft_status = _determine_status_and_draft_state(findings)
        return preview, findings, guardian_status, draft_status

    current_paid = int(
        db.scalar(
            select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(Payment.sale_id == sale.id)
        )
        or 0
    )

    if payload.new_payment_amount_paise < 0:
        findings.append(
            ValidationFinding(
                code="INVALID_CORRECTION",
                severity="error",
                field="new_payment_amount_paise",
                message="Corrected payment amount cannot be negative.",
                suggested_action="Provide a non-negative payment amount.",
                blocks_confirmation=True,
            )
        )
    elif payload.new_payment_amount_paise > sale.total_amount_paise:
        findings.append(
            ValidationFinding(
                code="INVALID_CORRECTION",
                severity="error",
                field="new_payment_amount_paise",
                message=(
                    f"Corrected payment ({payload.new_payment_amount_paise} paise) cannot exceed "
                    f"original sale total ({sale.total_amount_paise} paise)."
                ),
                suggested_action="Provide an amount at most equal to the sale total.",
                blocks_confirmation=True,
            )
        )
    elif payload.new_payment_amount_paise == current_paid:
        findings.append(
            ValidationFinding(
                code="INVALID_CORRECTION",
                severity="error",
                field="new_payment_amount_paise",
                message="New payment amount is identical to current effective payment.",
                suggested_action="Provide a different payment amount.",
                blocks_confirmation=True,
            )
        )

    delta_paise = payload.new_payment_amount_paise - current_paid
    credit_delta_paise = -delta_paise  # Increasing payment reduces credit

    if sale.customer_id is None and credit_delta_paise != 0:
        findings.append(
            ValidationFinding(
                code="INVALID_CORRECTION",
                severity="error",
                field="sale_id",
                message="Cannot adjust credit on an anonymous sale.",
                suggested_action="Only customer-linked sales can have credit adjusted.",
                blocks_confirmation=True,
            )
        )

    if sale.customer_id is not None and credit_delta_paise < 0:
        outstanding = get_customer_outstanding_credit(db, sale.customer_id)
        if outstanding + credit_delta_paise < 0:
            findings.append(
                ValidationFinding(
                    code="INVALID_CORRECTION",
                    severity="error",
                    field="new_payment_amount_paise",
                    message=(
                        "Payment correction conflicts with already recorded repayments and would produce "
                        "a negative customer credit balance."
                    ),
                    suggested_action="Review customer repayments before adjusting this sale.",
                    blocks_confirmation=True,
                )
            )

    if payload.payment_method is None:
        # Infer from existing sale payment if available, else require clarification
        existing_method = db.scalar(
            select(Payment.payment_method)
            .where(Payment.sale_id == sale.id)
            .order_by(Payment.id.asc())
            .limit(1)
        )
        if existing_method is None:
            findings.append(
                ValidationFinding(
                    code="MISSING_PAYMENT_METHOD",
                    severity="clarification",
                    field="payment_method",
                    message="Payment method is required for this payment correction.",
                    suggested_action="Specify payment_method: cash, upi, or card.",
                    blocks_confirmation=True,
                    options=[{"method": "cash"}, {"method": "upi"}, {"method": "card"}],
                )
            )
        resolved_method = existing_method
    else:
        resolved_method = payload.payment_method

    preview = {
        "sale_id": sale.id,
        "sale_total_paise": sale.total_amount_paise,
        "previous_paid_paise": current_paid,
        "new_payment_amount_paise": payload.new_payment_amount_paise,
        "payment_delta_paise": delta_paise,
        "credit_delta_paise": credit_delta_paise,
        "payment_method": resolved_method,
        "reason": payload.reason,
    }
    guardian_status, draft_status = _determine_status_and_draft_state(findings)
    return preview, findings, guardian_status, draft_status
