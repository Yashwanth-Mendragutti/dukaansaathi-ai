from pydantic import BaseModel


class DailyReportOut(BaseModel):
    date: str
    timezone: str
    gross_sales_paise: int
    recorded_cash_collections_paise: int
    recorded_upi_collections_paise: int
    recorded_card_collections_paise: int
    credit_created_paise: int
    credit_adjustments_paise: int
    credit_repayments_paise: int
    outstanding_customer_credit_paise: int
    sale_count: int


class SummaryReportOut(BaseModel):
    gross_sales_paise: int
    recorded_cash_collections_paise: int
    recorded_upi_collections_paise: int
    recorded_card_collections_paise: int
    total_collections_paise: int
    credit_created_paise: int
    credit_adjustments_paise: int
    credit_repayments_paise: int
    outstanding_customer_credit_paise: int
    sale_count: int
    low_stock_product_count: int
