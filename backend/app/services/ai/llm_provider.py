from abc import ABC, abstractmethod
from app.schemas.ai import LLMExtractionResult


class LLMProviderError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class LLMProvider(ABC):
    @abstractmethod
    def extract(self, transcript: str, context_hint: str | None = None) -> LLMExtractionResult:
        """Extract structured intent and entities from merchant transcript."""
        raise NotImplementedError

    @abstractmethod
    def health_check(self) -> tuple[bool, bool]:
        """Return (provider_available, required_model_available)."""
        raise NotImplementedError
