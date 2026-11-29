import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Customer, Product, ProductAlias, StockMovement


DEMO_PRODUCTS = [
    {
        "sku": "RICE-1KG",
        "name": "Rice",
        "brand": None,
        "base_unit": "gram",
        "selling_unit_label": "kg",
        "pricing_unit_quantity_base": 1000,
        "unit_price_paise": 6000,
        "opening_stock_base": 50000,
        "low_stock_threshold_base": 5000,
        "aliases": ["rice", "chawal", "चावल"],
    },
    {
        "sku": "ATTA-1KG",
        "name": "Wheat flour",
        "brand": None,
        "base_unit": "gram",
        "selling_unit_label": "kg",
        "pricing_unit_quantity_base": 1000,
        "unit_price_paise": 4000,
        "opening_stock_base": 30000,
        "low_stock_threshold_base": 5000,
        "aliases": ["wheat flour", "atta", "आटा"],
    },
    {
        "sku": "OIL-FORTUNE-1L",
        "name": "Fortune oil",
        "brand": "Fortune",
        "base_unit": "millilitre",
        "selling_unit_label": "litre",
        "pricing_unit_quantity_base": 1000,
        "unit_price_paise": 15000,
        "opening_stock_base": 20000,
        "low_stock_threshold_base": 3000,
        "aliases": ["fortune", "fortune oil", "fortune tel", "फॉर्च्यून तेल", "oil", "tel", "तेल"],
    },
    {
        "sku": "OIL-SAFFOLA-1L",
        "name": "Saffola oil",
        "brand": "Saffola",
        "base_unit": "millilitre",
        "selling_unit_label": "litre",
        "pricing_unit_quantity_base": 1000,
        "unit_price_paise": 18000,
        "opening_stock_base": 15000,
        "low_stock_threshold_base": 3000,
        "aliases": ["saffola", "saffola oil", "saffola tel", "सफोला तेल", "oil", "tel", "तेल"],
    },
    {
        "sku": "PARLEG-PKT",
        "name": "Parle-G",
        "brand": "Parle",
        "base_unit": "piece",
        "selling_unit_label": "packet",
        "pricing_unit_quantity_base": 1,
        "unit_price_paise": 1000,
        "opening_stock_base": 100,
        "low_stock_threshold_base": 15,
        "aliases": ["parle-g", "parle g", "parleg", "biscuit", "पारले-जी"],
    },
    {
        "sku": "GOODDAY-PKT",
        "name": "Good Day",
        "brand": "Britannia",
        "base_unit": "piece",
        "selling_unit_label": "packet",
        "pricing_unit_quantity_base": 1,
        "unit_price_paise": 2000,
        "opening_stock_base": 35,
        "low_stock_threshold_base": 10,
        "aliases": ["good day", "goodday", "गुड डे"],
    },
    {
        "sku": "SUGAR-1KG",
        "name": "Sugar",
        "brand": None,
        "base_unit": "gram",
        "selling_unit_label": "kg",
        "pricing_unit_quantity_base": 1000,
        "unit_price_paise": 4500,
        "opening_stock_base": 25000,
        "low_stock_threshold_base": 4000,
        "aliases": ["sugar", "cheeni", "chini", "चीनी"],
    },
    {
        "sku": "TOORDAL-1KG",
        "name": "Toor dal",
        "brand": None,
        "base_unit": "gram",
        "selling_unit_label": "kg",
        "pricing_unit_quantity_base": 1000,
        "unit_price_paise": 12000,
        "opening_stock_base": 20000,
        "low_stock_threshold_base": 3000,
        "aliases": ["toor dal", "arhar dal", "dal", "तूर दाल"],
    },
    {
        "sku": "MILK-500ML",
        "name": "Milk",
        "brand": None,
        "base_unit": "millilitre",
        "selling_unit_label": "500 ml",
        "pricing_unit_quantity_base": 500,
        "unit_price_paise": 3000,
        "opening_stock_base": 10000,
        "low_stock_threshold_base": 2000,
        "aliases": ["milk", "doodh", "दूध"],
    },
    {
        "sku": "TEA-250G",
        "name": "Tea powder",
        "brand": None,
        "base_unit": "gram",
        "selling_unit_label": "250 g",
        "pricing_unit_quantity_base": 250,
        "unit_price_paise": 12000,
        "opening_stock_base": 5000,
        "low_stock_threshold_base": 1000,
        "aliases": ["tea powder", "chai patti", "tea", "चाय पत्ती"],
    },
]

DEMO_CUSTOMERS = [
    {"name": "Ramesh", "phone": None},
    {"name": "Suresh", "phone": None},
    {"name": "Sharma Ji", "phone": None},
    {"name": "Priya", "phone": None},
    {"name": "Lakshmi", "phone": None},
]


def seed_demo_data(db: Session) -> None:
    for item in DEMO_PRODUCTS:
        product = db.scalar(select(Product).where(Product.sku == item["sku"]))
        if product is None:
            product = Product(
                sku=item["sku"],
                name=item["name"],
                brand=item["brand"],
                base_unit=item["base_unit"],
                selling_unit_label=item["selling_unit_label"],
                pricing_unit_quantity_base=item["pricing_unit_quantity_base"],
                unit_price_paise=item["unit_price_paise"],
                current_stock_base=item["opening_stock_base"],
                low_stock_threshold_base=item["low_stock_threshold_base"],
                is_active=True,
            )
            db.add(product)
            db.flush()

            db.add(
                StockMovement(
                    product_id=product.id,
                    sale_id=None,
                    quantity_change_base=item["opening_stock_base"],
                    reason="opening_stock",
                )
            )

        for alias in item["aliases"]:
            norm = " ".join(alias.strip().lower().split())
            exists = db.scalar(
                select(ProductAlias)
                .where(ProductAlias.product_id == product.id)
                .where(ProductAlias.normalized_alias == norm)
            )
            if exists is None:
                db.add(ProductAlias(product_id=product.id, normalized_alias=norm))

    for cust in DEMO_CUSTOMERS:
        existing_cust = db.scalar(select(Customer).where(Customer.name == cust["name"]))
        if existing_cust is None:
            db.add(Customer(name=cust["name"], phone=cust["phone"], is_active=True))

    db.commit()


if __name__ == "__main__":
    with SessionLocal() as session:
        seed_demo_data(session)
    print("Demo data seeded successfully.")
