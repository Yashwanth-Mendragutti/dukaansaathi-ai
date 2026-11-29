from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import CreditEntry, Payment, Product, Sale
from app.schemas.reports import DailyReportOut, SummaryReportOut


def get_daily_report(db: Session, report_date: date | None = None) -> DailyReportOut:
    settings = get_settings()
    tz = ZoneInfo(settings.APP_TIMEZONE)
    target_date = report_date or datetime.now(tz).date()

    start_local = datetime.combine(target_date, time.min, tzinfo=tz)
    end_local = start_local + timedelta(days=1)
    start_utc = start_local.astimezone(timezone.utc)
    end_utc = end_local.astimezone(timezone.utc)

    gross_sales = int(
        db.scalar(
            select(func.coalesce(func.sum(Sale.total_amount_paise), 0))
            .where(Sale.created_at >= start_utc)
            .where(Sale.created_at < end_utc)
        )
        or 0
    )
    sale_count = int(
        db.scalar(
            select(func.count(Sale.id))
            .where(Sale.created_at >= start_utc)
            .where(Sale.created_at < end_utc)
        )
        or 0
    )

    def _sum_payments(method: str) -> int:
        return int(
            db.scalar(
                select(func.coalesce(func.sum(Payment.amount_paise), 0))
                .where(Payment.payment_method == method)
                .where(Payment.created_at >= start_utc)
                .where(Payment.created_at < end_utc)
            )
            or 0
        )

    cash_col = _sum_payments("cash")
    upi_col = _sum_payments("upi")
    card_col = _sum_payments("card")

    credit_created = int(
        db.scalar(
            select(func.coalesce(func.sum(CreditEntry.amount_paise), 0))
            .where(CreditEntry.reason == "sale_credit")
            .where(CreditEntry.created_at >= start_utc)
            .where(CreditEntry.created_at < end_utc)
        )
        or 0
    )
    credit_adjustments = int(
        db.scalar(
            select(func.coalesce(func.sum(CreditEntry.amount_paise), 0))
            .where(CreditEntry.reason == "payment_correction_adjustment")
            .where(CreditEntry.created_at >= start_utc)
            .where(CreditEntry.created_at < end_utc)
        )
        or 0
    )
    credit_repayments = int(
        db.scalar(
            select(func.coalesce(func.sum(-CreditEntry.amount_paise), 0))
            .where(CreditEntry.reason == "credit_repayment")
            .where(CreditEntry.created_at >= start_utc)
            .where(CreditEntry.created_at < end_utc)
        )
        or 0
    )
    outstanding_credit = int(
        db.scalar(select(func.coalesce(func.sum(CreditEntry.amount_paise), 0))) or 0
    )

    return DailyReportOut(
        date=target_date.isoformat(),
        timezone=settings.APP_TIMEZONE,
        gross_sales_paise=gross_sales,
        recorded_cash_collections_paise=cash_col,
        recorded_upi_collections_paise=upi_col,
        recorded_card_collections_paise=card_col,
        credit_created_paise=credit_created,
        credit_adjustments_paise=credit_adjustments,
        credit_repayments_paise=credit_repayments,
        outstanding_customer_credit_paise=outstanding_credit,
        sale_count=sale_count,
    )


def get_summary_report(db: Session) -> SummaryReportOut:
    gross_sales = int(db.scalar(select(func.coalesce(func.sum(Sale.total_amount_paise), 0))) or 0)
    sale_count = int(db.scalar(select(func.count(Sale.id))) or 0)

    def _sum_payments(method: str) -> int:
        return int(
            db.scalar(
                select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
                    Payment.payment_method == method
                )
            )
            or 0
        )

    cash_col = _sum_payments("cash")
    upi_col = _sum_payments("upi")
    card_col = _sum_payments("card")

    credit_created = int(
        db.scalar(
            select(func.coalesce(func.sum(CreditEntry.amount_paise), 0)).where(
                CreditEntry.reason == "sale_credit"
            )
        )
        or 0
    )
    credit_adjustments = int(
        db.scalar(
            select(func.coalesce(func.sum(CreditEntry.amount_paise), 0)).where(
                CreditEntry.reason == "payment_correction_adjustment"
            )
        )
        or 0
    )
    credit_repayments = int(
        db.scalar(
            select(func.coalesce(func.sum(-CreditEntry.amount_paise), 0)).where(
                CreditEntry.reason == "credit_repayment"
            )
        )
        or 0
    )
    outstanding_credit = int(
        db.scalar(select(func.coalesce(func.sum(CreditEntry.amount_paise), 0))) or 0
    )
    low_stock_count = int(
        db.scalar(
            select(func.count(Product.id))
            .where(Product.is_active.is_(True))
            .where(Product.current_stock_base <= Product.low_stock_threshold_base)
        )
        or 0
    )

    return SummaryReportOut(
        gross_sales_paise=gross_sales,
        recorded_cash_collections_paise=cash_col,
        recorded_upi_collections_paise=upi_col,
        recorded_card_collections_paise=card_col,
        total_collections_paise=cash_col + upi_col + card_col,
        credit_created_paise=credit_created,
        credit_adjustments_paise=credit_adjustments,
        credit_repayments_paise=credit_repayments,
        outstanding_customer_credit_paise=outstanding_credit,
        sale_count=sale_count,
        low_stock_product_count=low_stock_count,
    )
