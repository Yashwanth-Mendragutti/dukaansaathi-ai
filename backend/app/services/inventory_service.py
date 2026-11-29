from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Product, ProductAlias, StockMovement


def normalize_query(q: str) -> str:
    return " ".join(q.strip().lower().split())


def search_products(db: Session, query: str) -> list[Product]:
    q_norm = normalize_query(query)
    if not q_norm:
        return []

    # Exact alias match first
    alias_stmt = (
        select(Product)
        .join(ProductAlias, ProductAlias.product_id == Product.id)
        .where(ProductAlias.normalized_alias == q_norm)
        .options(selectinload(Product.aliases))
        .distinct()
    )
    exact_alias_matches = list(db.scalars(alias_stmt).all())
    if exact_alias_matches:
        return exact_alias_matches

    # Fallback to partial match on name, brand, or alias
    like_pattern = f"%{q_norm}%"
    partial_stmt = (
        select(Product)
        .outerjoin(ProductAlias, ProductAlias.product_id == Product.id)
        .where(
            (Product.name.ilike(like_pattern))
            | (Product.brand.ilike(like_pattern))
            | (ProductAlias.normalized_alias.ilike(like_pattern))
        )
        .options(selectinload(Product.aliases))
        .distinct()
    )
    return list(db.scalars(partial_stmt).all())


def get_low_stock_products(db: Session) -> list[Product]:
    stmt = (
        select(Product)
        .where(Product.is_active.is_(True))
        .where(Product.current_stock_base <= Product.low_stock_threshold_base)
        .options(selectinload(Product.aliases))
        .order_by(Product.id)
    )
    return list(db.scalars(stmt).all())


def deduct_stock(
    db: Session,
    product: Product,
    quantity_base: int,
    sale_id: int,
    reason: str = "sale_confirmation",
) -> StockMovement:
    if quantity_base <= 0:
        raise ValueError("Deduction quantity must be positive")
    if product.current_stock_base < quantity_base:
        raise ValueError(
            f"Insufficient stock for {product.name}: available={product.current_stock_base}, requested={quantity_base}"
        )
    product.current_stock_base -= quantity_base
    movement = StockMovement(
        product_id=product.id,
        sale_id=sale_id,
        quantity_change_base=-quantity_base,
        reason=reason,
    )
    db.add(movement)
    return movement
