from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import CreditEntry, Customer


def search_customers(db: Session, query: str) -> list[Customer]:
    q_norm = " ".join(query.strip().lower().split())
    if not q_norm:
        return []
    like_pattern = f"%{q_norm}%"
    stmt = select(Customer).where(Customer.name.ilike(like_pattern)).order_by(Customer.id)
    return list(db.scalars(stmt).all())


def get_customer_outstanding_credit(db: Session, customer_id: int) -> int:
    stmt = select(func.coalesce(func.sum(CreditEntry.amount_paise), 0)).where(
        CreditEntry.customer_id == customer_id
    )
    return int(db.scalar(stmt) or 0)


def add_credit_entry(
    db: Session,
    customer_id: int,
    amount_paise: int,
    reason: str,
    sale_id: int | None = None,
    payment_id: int | None = None,
) -> CreditEntry:
    if amount_paise == 0:
        raise ValueError("Credit entry amount cannot be zero")
    entry = CreditEntry(
        customer_id=customer_id,
        sale_id=sale_id,
        payment_id=payment_id,
        amount_paise=amount_paise,
        reason=reason,
    )
    db.add(entry)
    return entry
