from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


IntentType = Literal[
    "SALE",
    "REPAYMENT",
    "PAYMENT_CORRECTION",
    "QUANTITY_CORRECTION",
    "CUSTOMER_CORRECTION",
    "BUSINESS_QUERY",
    "CLARIFICATION_RESPONSE",
    "CONFIRMATION",
    "CANCELLATION",
    "UNKNOWN",
]

PaymentMethodType = Literal["cash", "upi", "card"]

BusinessQueryType = Literal[
    "DAILY_SALES",
    "CASH_COLLECTIONS",
    "UPI_COLLECTIONS",
    "CUSTOMER_CREDIT",
    "PRODUCT_STOCK",
    "LOW_STOCK",
    "SALE_COUNT",
    "UNSUPPORTED",
]


class ExtractedItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    spoken_product_name: str
    quantity: float | None = None
    unit: str | None = None
    stated_price_rupees: float | None = None


class LLMExtractionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intent: IntentType
    customer_name: str | None = None
    items: list[ExtractedItem] = Field(default_factory=list)
    payment_amount_rupees: float | None = None
    payment_method: PaymentMethodType | None = None
    remaining_as_credit: bool | None = None
    query_type: BusinessQueryType | None = None
    query_target: str | None = None
    unresolved_fields: list[str] = Field(default_factory=list)


class TranscriptionResponse(BaseModel):
    transcript: str
    language: str | None = None
    language_probability: float | None = None
    duration_seconds: float | None = None
    processing_latency_ms: int
    model: str
    device: str


class AIStatusResponse(BaseModel):
    ollama_available: bool
    ollama_base_url: str
    required_model: str
    required_model_available: bool
    whisper_installed: bool
    whisper_model: str
    whisper_model_ready: bool
    fallback_modes: list[str]
