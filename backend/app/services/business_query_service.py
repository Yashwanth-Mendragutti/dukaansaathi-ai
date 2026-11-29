from typing import Any
from sqlalchemy.orm import Session

from app.services.ai.entity_resolver import resolve_customer_matches, resolve_product_matches
from app.services.inventory_service import get_low_stock_products
from app.services.ledger_service import get_customer_outstanding_credit
from app.services.reporting_service import get_daily_report


def execute_business_query(
    db: Session,
    query_type: str | None,
    query_target: str | None = None,
) -> tuple[dict[str, Any], str]:
    """
    Execute a deterministic business query against Phase 1 services.
    Returns (structured_data, merchant_friendly_text).
    """
    daily = get_daily_report(db)

    if query_type == "DAILY_SALES":
        rupees = daily.gross_sales_paise / 100
        return (
            {"gross_sales_paise": daily.gross_sales_paise, "sale_count": daily.sale_count},
            f"Aaj ki total bikri ₹{rupees:g} hui hai ({daily.sale_count} sales).",
        )

    if query_type == "CASH_COLLECTIONS":
        rupees = daily.recorded_cash_collections_paise / 100
        return (
            {"recorded_cash_collections_paise": daily.recorded_cash_collections_paise},
            f"Aaj cash mein ₹{rupees:g} aaye hain.",
        )

    if query_type == "UPI_COLLECTIONS":
        rupees = daily.recorded_upi_collections_paise / 100
        return (
            {"recorded_upi_collections_paise": daily.recorded_upi_collections_paise},
            f"Aaj UPI se ₹{rupees:g} mile hain (merchant-reported).",
        )

    if query_type == "SALE_COUNT":
        return (
            {"sale_count": daily.sale_count},
            f"Aaj total {daily.sale_count} sales hue hain.",
        )

    if query_type == "LOW_STOCK":
        low = get_low_stock_products(db)
        items = [
            {
                "id": p.id,
                "name": p.name,
                "current_stock_base": p.current_stock_base,
                "base_unit": p.base_unit,
            }
            for p in low
        ]
        if not items:
            return {"low_stock_products": []}, "Abhi kisi bhi product ka stock kam nahi hai."
        names = ", ".join(p["name"] for p in items)
        return {"low_stock_products": items}, f"In products ka stock kam hai: {names}."

    if query_type == "CUSTOMER_CREDIT":
        if not query_target:
            return (
                {"outstanding_customer_credit_paise": daily.outstanding_customer_credit_paise},
                f"Kul baaki udhaar ₹{daily.outstanding_customer_credit_paise / 100:g} hai.",
            )
        matches = resolve_customer_matches(db, query_target)
        if not matches:
            return {"error": "CUSTOMER_NOT_FOUND"}, f"'{query_target}' naam ka koi customer nahi mila."
        if len(matches) > 1:
            return (
                {"ambiguous_customers": [{"id": c.id, "name": c.name} for c in matches]},
                f"'{query_target}' naam ke {len(matches)} customers mile. Kripya poora naam batayein.",
            )
        cust = matches[0]
        bal = get_customer_outstanding_credit(db, cust.id)
        return (
            {"customer_id": cust.id, "customer_name": cust.name, "outstanding_credit_paise": bal},
            f"{cust.name} ka ₹{bal / 100:g} udhaar baaki hai.",
        )

    if query_type == "PRODUCT_STOCK":
        if not query_target:
            return {"error": "PRODUCT_NOT_SPECIFIED"}, "Kis product ka stock check karna hai?"
        matches = resolve_product_matches(db, query_target)
        if not matches:
            return {"error": "PRODUCT_NOT_FOUND"}, f"'{query_target}' naam ka koi product nahi mila."
        items = []
        parts = []
        for p in matches:
            qty = p.current_stock_base
            if p.base_unit == "gram":
                disp = f"{qty / 1000:g} kg" if qty >= 1000 else f"{qty} g"
            elif p.base_unit == "millilitre":
                disp = f"{qty / 1000:g} litres" if qty >= 1000 else f"{qty} ml"
            else:
                disp = f"{qty} pcs"
            items.append(
                {
                    "id": p.id,
                    "name": p.name,
                    "current_stock_base": qty,
                    "base_unit": p.base_unit,
                    "display_stock": disp,
                }
            )
            parts.append(f"{p.name}: {disp}")
        return {"products": items}, f"Stock: {', '.join(parts)}."

    if query_type == "UNSUPPORTED" and query_target == "purchase_query":
        return (
            {"error": "UNSUPPORTED_PURCHASE_QUERY"},
            "Purchase tracking abhi supported nahi hai. Kya aap aaj ki bikri (sales) jaanna chahte hain?",
        )

    if query_type == "UNSUPPORTED" and query_target:
        return (
            {"error": "UNCERTAIN_STOCK_QUERY", "suggested_product": query_target},
            f"Did you want to check the stock of {query_target}?",
        )

    return (
        {"error": "UNSUPPORTED_QUERY"},
        "Yeh query abhi supported nahi hai. Aap bikri, cash, UPI, udhaar ya stock ke baare mein pooch sakte hain.",
    )
