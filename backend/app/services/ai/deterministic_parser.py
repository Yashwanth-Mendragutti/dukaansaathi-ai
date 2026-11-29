from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
import re

from app.services.ai.transcript_normalizer import normalize_transcript


AFFIRMATIVE_TOKENS = {"haan", "han", "हाँ", "हां", "हा", "हँ", "yes"}
CONFIRM_CORE_TOKENS = {
    "confirm",
    "konfirm",
    "konfom",
    "कन्फर्म",
    "कनफर्म",
    "कन्फ़र्म",
    "कनफोम",
    "कनफाम",
    "पुष्टि",
}
IMPERATIVE_TOKENS = {
    "karo",
    "kar",
    "do",
    "करो",
    "करें",
    "कर",
    "दो",
    "दें",
    "दे",
    "दीजिए",
    "it",
    "please",
    "this",
    "the",
    "sale",
    "transaction",
    "save",
}
ALLOWED_CONFIRM_TOKENS = AFFIRMATIVE_TOKENS | CONFIRM_CORE_TOKENS | IMPERATIVE_TOKENS

NEG_OR_UNCERTAIN_SUBSTRINGS = (
    "mat karo",
    "मत करो",
    "nahi",
    "नहीं",
    "don't",
    "dont",
    "do not",
    "not yet",
    "maybe",
    "if ",
    "ruk",
    "abhi",
    "अभी",
    "should i",
    "kya",
    "क्या",
    "huh",
    "करूँ",
)


def is_unambiguous_confirmation(raw_transcript: str, norm: str) -> bool:
    if not norm or "?" in raw_transcript:
        return False
    # Context-specific normalization for joined Hindi imperative forms
    for joined, split_form in (
        ("करदो", "कर दो"),
        ("कर्दो", "कर दो"),
        ("करदें", "कर दें"),
        ("करदीजिए", "कर दीजिए"),
        ("करदे", "कर दे"),
    ):
        norm = norm.replace(joined, split_form)
    if any(neg in norm for neg in NEG_OR_UNCERTAIN_SUBSTRINGS):
        return False
    tokens = norm.split()
    if not all(t in ALLOWED_CONFIRM_TOKENS for t in tokens):
        return False
    if any(t in CONFIRM_CORE_TOKENS for t in tokens):
        return True
    if "save" in tokens and ("transaction" in tokens or "karo" in tokens):
        return True
    return norm in ("haan", "yes")

CANCELLATION_PHRASES = {
    "cancel karo",
    "nahi cancel",
    "cancel this transaction",
    "cancel",
    "confirm mat karo",
    "nahi abhi save mat karo",
    "save mat karo",
}

CASH_TERMS = ("cash", "नकद", "कैश", "nakad", "nagad")
UPI_TERMS = ("upi", "gpay", "google pay", "phonepe", "paytm", "paytm upi", "यूपीआई")
CARD_TERMS = ("card", "कार्ड")
CREDIT_TERMS = ("udhaar", "udhar", "उधार", "baaki", "baki", "बाकी")


def rupees_to_paise(rupees: float | int | str | Decimal) -> int:
    dec = Decimal(str(rupees)) * Decimal("100")
    return int(dec.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


@dataclass
class DeterministicParseResult:
    is_confirmation: bool = False
    is_cancellation: bool = False
    payment_method: str | None = None
    payment_amount_paise: int | None = None
    has_credit_intent: bool = False
    is_correction_phrase: bool = False
    corrected_amount_paise: int | None = None
    is_repayment_phrase: bool = False
    disputed_fields: list[str] = field(default_factory=list)


def parse_deterministic_signals(transcript: str) -> DeterministicParseResult:
    norm = normalize_transcript(transcript)
    res = DeterministicParseResult()

    # Strict compositional confirmation / cancellation
    if is_unambiguous_confirmation(transcript, norm):
        res.is_confirmation = True
    if norm in CANCELLATION_PHRASES or "mat karo" in norm or "मत करो" in norm:
        res.is_cancellation = True
        res.is_confirmation = False

    # Payment method
    if any(re.search(rf"(?<!\w){re.escape(t)}(?!\w)", norm) for t in CASH_TERMS):
        res.payment_method = "cash"
    elif any(re.search(rf"(?<!\w){re.escape(t)}(?!\w)", norm) for t in UPI_TERMS):
        res.payment_method = "upi"
    elif any(re.search(rf"(?<!\w){re.escape(t)}(?!\w)", norm) for t in CARD_TERMS):
        res.payment_method = "card"

    # Credit intent
    if any(t in norm for t in CREDIT_TERMS):
        res.has_credit_intent = True

    # Repayment phrase
    if (
        "purane udhaar" in norm
        or "udhaar ke" in norm
        or "udhaar jama" in norm
        or "udhaar mein se" in norm
        or "repay" in norm
        or "chukaye" in norm
    ):
        res.is_repayment_phrase = True

    # Correction phrase: e.g. "100 nahi, 150 rupaye diye the"
    corr_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:rupaye|rupees|rs|₹|रुपये)?\s*nahi[,\s]+(\d+(?:\.\d+)?)\s*(?:rupaye|rupees|rs|₹|रुपये)",
        norm,
    )
    if corr_match:
        res.is_correction_phrase = True
        res.corrected_amount_paise = rupees_to_paise(corr_match.group(2))
        res.payment_amount_paise = res.corrected_amount_paise
        return res

    # Explicit currency amount: "₹100", "100 rupaye", "50 रुपये", "120 rupees"
    amt_match = re.search(
        r"(?:₹|rs\.?)\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(?:rupaye|rupees|rs\.?|रुपये)",
        norm,
    )
    if amt_match:
        val = amt_match.group(1) or amt_match.group(2)
        res.payment_amount_paise = rupees_to_paise(val)

    return res
