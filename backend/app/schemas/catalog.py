from datetime import datetime
from pydantic import BaseModel, ConfigDict


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    brand: str | None
    base_unit: str
    selling_unit_label: str
    pricing_unit_quantity_base: int
    unit_price_paise: int
    current_stock_base: int
    low_stock_threshold_base: int
    is_active: bool
    aliases: list[str] = []


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    phone: str | None
    is_active: bool
    outstanding_credit_paise: int = 0


class CreditEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int
    sale_id: int | None
    payment_id: int | None
    amount_paise: int
    reason: str
    created_at: datetime


class CustomerLedgerOut(BaseModel):
    customer: CustomerOut
    outstanding_credit_paise: int
    entries: list[CreditEntryOut]
