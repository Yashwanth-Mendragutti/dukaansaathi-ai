from dataclasses import dataclass, field
import re
from app.schemas.ai import LLMExtractionResult
from app.services.ai.deterministic_parser import (
    DeterministicParseResult,
    parse_deterministic_signals,
    rupees_to_paise,
)
from app.services.ai.llm_provider import LLMProvider, LLMProviderError
from app.services.ai.transcript_normalizer import normalize_transcript


@dataclass
class HybridExtractionOutcome:
    extraction: LLMExtractionResult
    deterministic: DeterministicParseResult
    disputed_fields: list[str] = field(default_factory=list)
    used_fallback: bool = False
    ai_error: str | None = None


def _detect_deterministic_business_query(norm: str) -> LLMExtractionResult | None:
    # Purchase / buy query -> unsupported purchase tracking (only when not a sale with items/units)
    if (
        re.search(r"\b(buy|purchase|kharida|kharid)\b", norm)
        and re.search(r"\b(how much|kitna|kitne)\b", norm)
        and not re.search(r"\b(kg|g|litre|ml|piece|packet)\b", norm)
    ):
        return LLMExtractionResult(intent="BUSINESS_QUERY", query_type="UNSUPPORTED", query_target="purchase_query")

    # Customer credit query (exclude sale utterances that contain 'diya', 'kg', 'litre', etc.)
    if (
        (
            any(w in norm for w in ("udhaar", "उधार", "balance", "owe"))
            and any(w in norm for w in ("kitna", "कितना", "baaki hai", "बाकी है", "batao", "owe", "balance"))
        )
        or ("kitne paise lene" in norm)
    ) and not re.search(r"\b(diya|diye|kg|g|litre|ml|piece|packet|chawal|atta|tel|sugar)\b", norm):
        # Extract customer name before 'ka', 'का', 'se', or 'owe'
        m = re.match(r"^([a-z\u0900-\u097f\s]+?)\s+(?:ka|का|kak|se|से)\b", norm)
        target = m.group(1).strip() if m else None
        if not target:
            m2 = re.search(r"does\s+([a-z\s]+?)\s+owe", norm)
            target = m2.group(1).strip() if m2 else None
        return LLMExtractionResult(intent="BUSINESS_QUERY", query_type="CUSTOMER_CREDIT", query_target=target)

    # Cash collections query
    if any(w in norm for w in ("cash", "नकद")) and any(w in norm for w in ("kitna", "कितना", "aaya", "mila", "collect")):
        return LLMExtractionResult(intent="BUSINESS_QUERY", query_type="CASH_COLLECTIONS")

    # UPI collections query
    if "upi" in norm and any(w in norm for w in ("kitna", "कितना", "mila", "aaya", "collect")):
        return LLMExtractionResult(intent="BUSINESS_QUERY", query_type="UPI_COLLECTIONS")

    # Sales count query
    if any(w in norm for w in ("bills", "transactions", "kitne sales", "how many sales")):
        return LLMExtractionResult(intent="BUSINESS_QUERY", query_type="SALE_COUNT")

    # Gross sales query
    if (
        any(w in norm for w in ("bikri", "बिक्री", "total sale", "total sales", "maal becha"))
        and any(w in norm for w in ("kitni", "kitne", "कितनी", "कितने", "what are", "aaj", "today"))
    ):
        return LLMExtractionResult(intent="BUSINESS_QUERY", query_type="DAILY_SALES")

    # Low stock query
    if "low stock" in norm or ("stock" in norm and "kam" in norm):
        return LLMExtractionResult(intent="BUSINESS_QUERY", query_type="LOW_STOCK")

    # Product stock query
    if (
        any(w in norm for w in ("stock", "bacha", "बचा", "left"))
        and any(w in norm for w in ("kitna", "कितना", "how much", "mein hai", "batao"))
    ) or re.match(r"^(?:chawal|rice|atta|sugar|cheeni|saffola|fortune|milk|tea|dal)\s+kitna\s+hai$", norm):
        m = re.match(r"^([a-z\u0900-\u097f\s]+?)\s+(?:ka\s+stock|kitna|कितना|stock)", norm)
        target = m.group(1).strip() if m else None
        if not target:
            m2 = re.search(r"how much\s+([a-z\s]+?)\s+is left", norm)
            target = m2.group(1).strip() if m2 else None
        return LLMExtractionResult(intent="BUSINESS_QUERY", query_type="PRODUCT_STOCK", query_target=target)

    # Malformed product question (e.g. "Saffola, Oil, How many kids are there?")
    prod_match = re.search(r"\b(saffola|fortune|rice|chawal|atta|sugar|dal|milk|tea)\b", norm)
    if prod_match and re.search(r"\b(how many|kitna|kitne)\b", norm) and not any(
        w in norm for w in ("stock", "bacha", "बचा", "left", "diya", "diye", "kg", "litre")
    ):
        return LLMExtractionResult(
            intent="BUSINESS_QUERY",
            query_type="UNSUPPORTED",
            query_target=prod_match.group(1),
        )

    return None


def extract_hybrid(
    transcript: str,
    provider: LLMProvider,
    context_hint: str | None = None,
) -> HybridExtractionOutcome:
    norm = normalize_transcript(transcript)
    det = parse_deterministic_signals(transcript)

    # Fast deterministic path for pure confirmation/cancellation
    if det.is_confirmation:
        return HybridExtractionOutcome(
            extraction=LLMExtractionResult(intent="CONFIRMATION"),
            deterministic=det,
        )
    if det.is_cancellation:
        return HybridExtractionOutcome(
            extraction=LLMExtractionResult(intent="CANCELLATION"),
            deterministic=det,
        )

    # Deterministic business query routing (prevents punctuation/capitalization failures)
    det_query = _detect_deterministic_business_query(norm)
    if det_query is not None:
        return HybridExtractionOutcome(
            extraction=det_query,
            deterministic=det,
        )

    try:
        llm_res = provider.extract(transcript, context_hint=context_hint)
    except LLMProviderError as exc:
        # Graceful degradation: use deterministic signals if enough for simple commands
        if det.is_correction_phrase and det.corrected_amount_paise is not None:
            return HybridExtractionOutcome(
                extraction=LLMExtractionResult(
                    intent="PAYMENT_CORRECTION",
                    payment_amount_rupees=det.corrected_amount_paise / 100.0,
                    payment_method=det.payment_method,
                ),
                deterministic=det,
                used_fallback=True,
                ai_error=exc.message,
            )
        return HybridExtractionOutcome(
            extraction=LLMExtractionResult(intent="UNKNOWN", unresolved_fields=["intent"]),
            deterministic=det,
            used_fallback=True,
            ai_error=exc.message,
        )

    disputed: list[str] = []

    # Never allow LLM to force CONFIRMATION on non-confirmation utterances
    if llm_res.intent == "CONFIRMATION" and not det.is_confirmation:
        llm_res.intent = "UNKNOWN"

    # Deterministic intent override for explicit correction/repayment phrases
    if det.is_correction_phrase:
        llm_res.intent = "PAYMENT_CORRECTION"
        llm_res.items = []
    elif det.is_repayment_phrase:
        llm_res.intent = "REPAYMENT"
        llm_res.items = []

    # Compare payment_method: never allow LLM to invent a payment_method without explicit transcript evidence
    if det.payment_method is not None and llm_res.payment_method is not None:
        if det.payment_method != llm_res.payment_method:
            disputed.append("payment_method")
            llm_res.payment_method = None
    elif det.payment_method is not None and llm_res.payment_method is None:
        llm_res.payment_method = det.payment_method
    elif det.payment_method is None and llm_res.payment_method is not None:
        llm_res.payment_method = None

    # Compare payment_amount
    if det.payment_amount_paise is not None and llm_res.payment_amount_rupees is not None:
        llm_paise = rupees_to_paise(llm_res.payment_amount_rupees)
        if abs(det.payment_amount_paise - llm_paise) > 0:
            disputed.append("payment_amount")
            llm_res.payment_amount_rupees = None
    elif det.payment_amount_paise is not None and llm_res.payment_amount_rupees is None:
        llm_res.payment_amount_rupees = det.payment_amount_paise / 100.0

    for f in disputed:
        if f not in llm_res.unresolved_fields:
            llm_res.unresolved_fields.append(f)

    return HybridExtractionOutcome(
        extraction=llm_res,
        deterministic=det,
        disputed_fields=disputed,
    )
