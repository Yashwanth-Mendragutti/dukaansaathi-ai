from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


# Resolve repository root reliably regardless of CWD
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_DB_PATH = REPO_ROOT / "data" / "dukaansaathi.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    APP_NAME: str = "DukaanSaathi AI"
    APP_VERSION: str = "0.1.0"
    DATABASE_URL: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    APP_TIMEZONE: str = "Asia/Kolkata"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"

    # Demo merchant identity
    DEMO_MERCHANT_ACTOR: str = "demo_merchant"

    # Draft & Guardian settings
    DRAFT_EXPIRATION_MINUTES: int = 30
    SUSPICIOUS_QUANTITY_MULTIPLIER: int = 10
    DUPLICATE_WINDOW_SECONDS: int = 120

    # Local AI Configuration (Phase 2)
    LLM_PROVIDER: str = "ollama"
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "qwen2.5:3b"
    LLM_TEMPERATURE: float = 0.0
    LLM_CONTEXT_LENGTH: int = 2048
    LLM_MAX_TOKENS: int = 512
    LLM_MAX_CONCURRENT_REQUESTS: int = 1
    LLM_TIMEOUT_SECONDS: int = 60
    LLM_KEEP_ALIVE: str = "10m"

    # Speech Recognition Configuration (Phase 2/4D)
    STT_MODEL: str = "small"
    STT_DEVICE: str = "cpu"
    STT_COMPUTE_TYPE: str = "int8"
    STT_MAX_AUDIO_SECONDS: int = 60
    STT_MAX_UPLOAD_MB: int = 15
    CONVERSATION_TTL_MINUTES: int = 30

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
