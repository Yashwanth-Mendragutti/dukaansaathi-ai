from typing import Callable
from app.schemas.ai import LLMExtractionResult
from app.services.ai.llm_provider import LLMProvider, LLMProviderError


class MockLLMProvider(LLMProvider):
    """Deterministic test fixture provider. Never used as real-model verification."""

    def __init__(
        self,
        handler: Callable[[str, str | None], LLMExtractionResult] | None = None,
        available: bool = True,
        model_available: bool = True,
        raise_error: LLMProviderError | None = None,
    ):
        self.handler = handler
        self.available = available
        self.model_available = model_available
        self.raise_error = raise_error

    def health_check(self) -> tuple[bool, bool]:
        return self.available, self.model_available

    def extract(self, transcript: str, context_hint: str | None = None) -> LLMExtractionResult:
        if self.raise_error is not None:
            raise self.raise_error
        if not self.available:
            raise LLMProviderError("LLM_UNAVAILABLE", "Mock Ollama unavailable.")
        if self.handler is not None:
            return self.handler(transcript, context_hint)
        return LLMExtractionResult(intent="UNKNOWN", unresolved_fields=["intent"])
