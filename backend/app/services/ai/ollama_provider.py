import json
import threading
import httpx
from pydantic import ValidationError

from app.config import get_settings
from app.schemas.ai import LLMExtractionResult
from app.services.ai.llm_provider import LLMProvider, LLMProviderError


EXTRACTION_JSON_SCHEMA = LLMExtractionResult.model_json_schema()

SYSTEM_PROMPT = """You are a structured transaction extractor for an Indian kirana store assistant (DukaanSaathi AI).
Extract the merchant's utterance into the exact JSON schema provided.
Rules:
1. Supported intents: SALE, REPAYMENT, PAYMENT_CORRECTION, QUANTITY_CORRECTION, CUSTOMER_CORRECTION, BUSINESS_QUERY, CLARIFICATION_RESPONSE, CONFIRMATION, CANCELLATION, UNKNOWN.
2. Supported payment_method: "cash", "upi", "card", or null (if not explicitly stated). Credit/udhaar is NEVER a payment_method; set remaining_as_credit=true instead.
3. For units, normalize to: "kg", "g", "litre", "ml", "piece", "packet", or null.
4. For BUSINESS_QUERY, set query_type to one of: DAILY_SALES, CASH_COLLECTIONS, UPI_COLLECTIONS, CUSTOMER_CREDIT, PRODUCT_STOCK, LOW_STOCK, SALE_COUNT, UNSUPPORTED, and query_target to the customer or product name if any.
5. Do NOT invent product brands, payment methods, or prices. Leave unspecified fields as null.

Examples:
- "Ramesh ko 2 kilo chawal aur 1 litre Fortune tel diya, 100 rupaye cash liye, baaki udhaar." -> intent="SALE", customer_name="Ramesh", items=[{"spoken_product_name":"chawal","quantity":2,"unit":"kg"},{"spoken_product_name":"Fortune tel","quantity":1,"unit":"litre"}], payment_amount_rupees=100, payment_method="cash", remaining_as_credit=true
- "सुरेश को 2 किलो आटा और 1 किलो चीनी दी, 50 रुपये नकद लिए, बाकी उधार।" -> intent="SALE", customer_name="सुरेश", items=[{"spoken_product_name":"आटा","quantity":2,"unit":"kg"},{"spoken_product_name":"चीनी","quantity":1,"unit":"kg"}], payment_amount_rupees=50, payment_method="cash", remaining_as_credit=true
- "Priya bought 2 kg rice and paid 120 rupees in cash." -> intent="SALE", customer_name="Priya", items=[{"spoken_product_name":"rice","quantity":2,"unit":"kg"}], payment_amount_rupees=120, payment_method="cash", remaining_as_credit=false
- "Ramesh ko 2 litre tel diya, 100 rupaye liye, baaki udhaar." -> intent="SALE", customer_name="Ramesh", items=[{"spoken_product_name":"tel","quantity":2,"unit":"litre"}], payment_amount_rupees=100, payment_method=null, remaining_as_credit=true
- "Sharma ji ko 5 kilo chawal udhaar diya." -> intent="SALE", customer_name="Sharma ji", items=[{"spoken_product_name":"chawal","quantity":5,"unit":"kg"}], payment_amount_rupees=0, payment_method=null, remaining_as_credit=true
"""


class OllamaProvider(LLMProvider):
    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: int | None = None,
    ):
        settings = get_settings()
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.model = model or settings.OLLAMA_MODEL
        self.timeout_seconds = timeout_seconds or settings.LLM_TIMEOUT_SECONDS
        self.temperature = settings.LLM_TEMPERATURE
        self.context_length = settings.LLM_CONTEXT_LENGTH
        self.max_tokens = settings.LLM_MAX_TOKENS
        self.keep_alive = settings.LLM_KEEP_ALIVE
        self._semaphore = threading.Semaphore(settings.LLM_MAX_CONCURRENT_REQUESTS)

    def health_check(self) -> tuple[bool, bool]:
        try:
            r = httpx.get(f"{self.base_url}/api/tags", timeout=3.0)
            if r.status_code != 200:
                return False, False
            models = [m.get("name", "") for m in r.json().get("models", [])]
            has_model = any(m == self.model or m.startswith(f"{self.model}:") for m in models)
            return True, has_model
        except Exception:
            return False, False

    def extract(self, transcript: str, context_hint: str | None = None) -> LLMExtractionResult:
        prompt = f"Utterance: {transcript}"
        if context_hint:
            prompt = f"Context: {context_hint}\n{prompt}"

        payload = {
            "model": self.model,
            "system": SYSTEM_PROMPT,
            "prompt": prompt,
            "stream": False,
            "format": EXTRACTION_JSON_SCHEMA,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": self.temperature,
                "num_ctx": self.context_length,
                "num_predict": self.max_tokens,
            },
        }

        with self._semaphore:
            last_error: Exception | None = None
            for attempt in range(2):  # At most 1 bounded retry on invalid JSON/schema
                try:
                    resp = httpx.post(
                        f"{self.base_url}/api/generate",
                        json=payload,
                        timeout=float(self.timeout_seconds),
                    )
                    if resp.status_code != 200:
                        raise LLMProviderError(
                            "LLM_HTTP_ERROR",
                            f"Ollama returned HTTP {resp.status_code}",
                        )
                    raw_text = resp.json().get("response", "")
                    data = json.loads(raw_text)
                    return LLMExtractionResult.model_validate(data)
                except httpx.TimeoutException as exc:
                    raise LLMProviderError("LLM_TIMEOUT", "Ollama request timed out.") from exc
                except httpx.RequestError as exc:
                    raise LLMProviderError("LLM_UNAVAILABLE", f"Ollama unavailable: {exc}") from exc
                except (json.JSONDecodeError, ValidationError) as exc:
                    last_error = exc
                    if attempt == 0:
                        payload["prompt"] = (
                            f"{prompt}\nPrevious output was invalid JSON/schema ({exc}). "
                            "Return ONLY valid JSON matching the schema."
                        )
                        continue
            raise LLMProviderError("LLM_INVALID_OUTPUT", f"Invalid model output: {last_error}")
