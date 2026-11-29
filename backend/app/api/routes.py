from datetime import date
from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.database import get_db
from app.models import AuditEvent, CreditEntry, Customer, Payment, Product, Sale
from app.schemas.catalog import CreditEntryOut, CustomerLedgerOut, CustomerOut, ProductOut
from app.schemas.common import HealthResponse
from app.schemas.drafts import (
    AuditEventOut,
    DraftConfirmRequest,
    DraftCreateRequest,
    DraftOut,
    DraftUpdateRequest,
    PaymentCorrectionDraftPayload,
    PaymentOut,
    RepaymentDraftPayload,
    SaleItemOut,
    SaleOut,
)
from app.schemas.reports import DailyReportOut, SummaryReportOut
from app.services.exceptions import DomainError
from app.services.inventory_service import get_low_stock_products, search_products
from app.services.ledger_service import get_customer_outstanding_credit, search_customers
from app.services.reporting_service import get_daily_report, get_summary_report
from app.services.transaction_engine import (
    cancel_draft,
    confirm_draft,
    create_draft,
    get_draft,
    update_draft,
)

health_router = APIRouter(tags=["Health"])
v1_router = APIRouter(prefix="/api/v1")


def _product_to_out(p: Product) -> ProductOut:
    return ProductOut(
        id=p.id,
        sku=p.sku,
        name=p.name,
        brand=p.brand,
        base_unit=p.base_unit,
        selling_unit_label=p.selling_unit_label,
        pricing_unit_quantity_base=p.pricing_unit_quantity_base,
        unit_price_paise=p.unit_price_paise,
        current_stock_base=p.current_stock_base,
        low_stock_threshold_base=p.low_stock_threshold_base,
        is_active=p.is_active,
        aliases=[a.normalized_alias for a in p.aliases],
    )


@health_router.get("/api/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)):
    settings = get_settings()
    db.execute(text("SELECT 1"))
    return HealthResponse(status="ok", database="connected", version=settings.APP_VERSION)


# --- Products & Inventory ---
@v1_router.get("/products", response_model=list[ProductOut], tags=["Products"])
def list_products(db: Session = Depends(get_db)):
    products = db.scalars(select(Product).options(selectinload(Product.aliases)).order_by(Product.id)).all()
    return [_product_to_out(p) for p in products]


@v1_router.get("/products/search", response_model=list[ProductOut], tags=["Products"])
def search_products_endpoint(q: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    return [_product_to_out(p) for p in search_products(db, q)]


@v1_router.get("/products/{product_id}", response_model=ProductOut, tags=["Products"])
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.scalar(
        select(Product).where(Product.id == product_id).options(selectinload(Product.aliases))
    )
    if product is None:
        raise DomainError("PRODUCT_NOT_FOUND", f"Product {product_id} not found.", 404)
    return _product_to_out(product)


@v1_router.get("/inventory/low-stock", response_model=list[ProductOut], tags=["Inventory"])
def low_stock_products(db: Session = Depends(get_db)):
    return [_product_to_out(p) for p in get_low_stock_products(db)]


# --- Customers & Ledger ---
@v1_router.get("/customers", response_model=list[CustomerOut], tags=["Customers"])
def list_customers(db: Session = Depends(get_db)):
    customers = db.scalars(select(Customer).order_by(Customer.id)).all()
    return [
        CustomerOut(
            id=c.id,
            name=c.name,
            phone=c.phone,
            is_active=c.is_active,
            outstanding_credit_paise=get_customer_outstanding_credit(db, c.id),
        )
        for c in customers
    ]


@v1_router.get("/customers/search", response_model=list[CustomerOut], tags=["Customers"])
def search_customers_endpoint(q: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    matches = search_customers(db, q)
    return [
        CustomerOut(
            id=c.id,
            name=c.name,
            phone=c.phone,
            is_active=c.is_active,
            outstanding_credit_paise=get_customer_outstanding_credit(db, c.id),
        )
        for c in matches
    ]


@v1_router.get("/customers/{customer_id}", response_model=CustomerOut, tags=["Customers"])
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise DomainError("CUSTOMER_NOT_FOUND", f"Customer {customer_id} not found.", 404)
    return CustomerOut(
        id=customer.id,
        name=customer.name,
        phone=customer.phone,
        is_active=customer.is_active,
        outstanding_credit_paise=get_customer_outstanding_credit(db, customer.id),
    )


@v1_router.get("/customers/{customer_id}/ledger", response_model=CustomerLedgerOut, tags=["Customers"])
def get_customer_ledger(customer_id: int, db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise DomainError("CUSTOMER_NOT_FOUND", f"Customer {customer_id} not found.", 404)
    outstanding = get_customer_outstanding_credit(db, customer.id)
    entries = db.scalars(
        select(CreditEntry)
        .where(CreditEntry.customer_id == customer.id)
        .order_by(CreditEntry.id.asc())
    ).all()
    return CustomerLedgerOut(
        customer=CustomerOut(
            id=customer.id,
            name=customer.name,
            phone=customer.phone,
            is_active=customer.is_active,
            outstanding_credit_paise=outstanding,
        ),
        outstanding_credit_paise=outstanding,
        entries=[CreditEntryOut.model_validate(e) for e in entries],
    )


# --- Transaction Drafts ---
@v1_router.post("/drafts", response_model=DraftOut, status_code=201, tags=["Drafts"])
def create_draft_endpoint(req: DraftCreateRequest, db: Session = Depends(get_db)):
    return create_draft(db, req.operation_type, req.payload)


@v1_router.get("/drafts/{draft_id}", response_model=DraftOut, tags=["Drafts"])
def get_draft_endpoint(draft_id: int, db: Session = Depends(get_db)):
    return get_draft(db, draft_id)


@v1_router.patch("/drafts/{draft_id}", response_model=DraftOut, tags=["Drafts"])
def update_draft_endpoint(draft_id: int, req: DraftUpdateRequest, db: Session = Depends(get_db)):
    return update_draft(db, draft_id, req.payload)


@v1_router.post("/drafts/{draft_id}/confirm", tags=["Drafts"])
def confirm_draft_endpoint(
    draft_id: int,
    req: DraftConfirmRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
):
    return confirm_draft(db, draft_id, req, idempotency_key=idempotency_key or "")


@v1_router.post("/drafts/{draft_id}/cancel", response_model=DraftOut, tags=["Drafts"])
def cancel_draft_endpoint(draft_id: int, db: Session = Depends(get_db)):
    return cancel_draft(db, draft_id)


# --- Sales ---
def _sale_to_out(db: Session, sale: Sale) -> SaleOut:
    payments = db.scalars(
        select(Payment).where(Payment.sale_id == sale.id).order_by(Payment.id.asc())
    ).all()
    effective_paid = sum(p.amount_paise for p in payments)
    credit_created = max(0, sale.total_amount_paise - effective_paid)
    return SaleOut(
        id=sale.id,
        customer_id=sale.customer_id,
        total_amount_paise=sale.total_amount_paise,
        status=sale.status,
        version=sale.version,
        created_at=sale.created_at,
        confirmation_metadata=sale.confirmation_metadata,
        items=[
            SaleItemOut(
                id=i.id,
                product_id=i.product_id,
                quantity_base=i.quantity_base,
                base_unit=(db.get(Product, i.product_id).base_unit if db.get(Product, i.product_id) else "piece"),
                product_name_snapshot=i.product_name_snapshot,
                pricing_unit_snapshot_base=i.pricing_unit_snapshot_base,
                unit_price_snapshot_paise=i.unit_price_snapshot_paise,
                line_total_paise=i.line_total_paise,
            )
            for i in sale.items
        ],
        payments=[
            PaymentOut(
                id=p.id,
                sale_id=p.sale_id,
                customer_id=p.customer_id,
                amount_paise=p.amount_paise,
                payment_method=p.payment_method,
                payment_kind=p.payment_kind,
                verification_status=p.verification_status,
                created_at=p.created_at,
            )
            for p in payments
        ],
        effective_paid_paise=effective_paid,
        credit_created_paise=credit_created,
    )


@v1_router.get("/sales", response_model=list[SaleOut], tags=["Sales"])
def list_sales(db: Session = Depends(get_db)):
    sales = db.scalars(
        select(Sale).options(selectinload(Sale.items)).order_by(Sale.id.desc())
    ).all()
    return [_sale_to_out(db, s) for s in sales]


@v1_router.get("/sales/{sale_id}", response_model=SaleOut, tags=["Sales"])
def get_sale(sale_id: int, db: Session = Depends(get_db)):
    sale = db.scalar(select(Sale).where(Sale.id == sale_id).options(selectinload(Sale.items)))
    if sale is None:
        raise DomainError("SALE_NOT_FOUND", f"Sale {sale_id} not found.", 404)
    return _sale_to_out(db, sale)


@v1_router.get("/sales/{sale_id}/audit", response_model=list[AuditEventOut], tags=["Sales"])
def get_sale_audit(sale_id: int, db: Session = Depends(get_db)):
    sale = db.get(Sale, sale_id)
    if sale is None:
        raise DomainError("SALE_NOT_FOUND", f"Sale {sale_id} not found.", 404)
    events = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.entity_type == "sale")
        .where(AuditEvent.entity_id == str(sale_id))
        .order_by(AuditEvent.id.asc())
    ).all()
    return [
        AuditEventOut(
            id=e.id,
            entity_type=e.entity_type,
            entity_id=e.entity_id,
            action=e.action,
            before_state=e.before_state,
            after_state=e.after_state,
            actor_identifier=e.actor_identifier,
            created_at=e.created_at,
        )
        for e in events
    ]


# --- Corrections & Repayments ---
@v1_router.post("/sales/{sale_id}/correction-drafts", response_model=DraftOut, status_code=201, tags=["Corrections"])
def create_correction_draft(
    sale_id: int,
    new_payment_amount_paise: int,
    payment_method: str | None = None,
    reason: str = "Merchant payment correction",
    db: Session = Depends(get_db),
):
    payload = PaymentCorrectionDraftPayload(
        sale_id=sale_id,
        new_payment_amount_paise=new_payment_amount_paise,
        payment_method=payment_method,
        reason=reason,
    ).model_dump()
    return create_draft(db, "payment_correction", payload)


@v1_router.post("/customers/{customer_id}/repayment-drafts", response_model=DraftOut, status_code=201, tags=["Repayments"])
def create_repayment_draft(
    customer_id: int,
    amount_paise: int,
    payment_method: str | None = None,
    db: Session = Depends(get_db),
):
    payload = RepaymentDraftPayload(
        customer_id=customer_id,
        amount_paise=amount_paise,
        payment_method=payment_method,
    ).model_dump()
    return create_draft(db, "repayment", payload)


# --- Reports ---
@v1_router.get("/reports/daily", response_model=DailyReportOut, tags=["Reports"])
def daily_report(report_date: date | None = Query(default=None, alias="date"), db: Session = Depends(get_db)):
    return get_daily_report(db, report_date)


@v1_router.get("/reports/summary", response_model=SummaryReportOut, tags=["Reports"])
def summary_report(db: Session = Depends(get_db)):
    return get_summary_report(db)
