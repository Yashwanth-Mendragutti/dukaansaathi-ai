import unicodedata
from sqlalchemy.orm import Session

from app.models import Customer, Product
from app.services.inventory_service import search_products
from app.services.ledger_service import search_customers


HINDI_TO_LATIN_CUSTOMERS = {
    "रमेश": "Ramesh",
    "सुरेश": "Suresh",
    "शर्मा जी": "Sharma Ji",
    "शर्माजी": "Sharma Ji",
    "प्रिया": "Priya",
    "लक्ष्मी": "Lakshmi",
}


def normalize_text(text: str) -> str:
    nfkc = unicodedata.normalize("NFKC", text)
    return " ".join(nfkc.strip().lower().split())


def resolve_product_matches(db: Session, spoken_name: str) -> list[Product]:
    norm = normalize_text(spoken_name)
    if not norm:
        return []
    matches = search_products(db, norm)
    if matches:
        return matches
    # Try stripping common trailing words like "oil" or "tel" only if exact failed?
    # No, search_products already does partial matching on name/brand/alias.
    return []


def resolve_customer_matches(db: Session, spoken_name: str) -> list[Customer]:
    norm = normalize_text(spoken_name)
    if not norm:
        return []
    mapped = HINDI_TO_LATIN_CUSTOMERS.get(norm, spoken_name)
    return search_customers(db, mapped)
