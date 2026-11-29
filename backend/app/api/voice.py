from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.config import get_settings
from app.schemas.ai import AIStatusResponse, TranscriptionResponse
from app.services.ai.llm_provider import LLMProvider
from app.services.ai.ollama_provider import OllamaProvider
from app.services.ai.speech_service import speech_service

voice_router = APIRouter(prefix="/api/v1", tags=["Voice & AI"])

_default_ollama_provider = OllamaProvider()


def get_llm_provider():
    return _default_ollama_provider


@voice_router.post("/voice/transcribe", response_model=TranscriptionResponse)
async def transcribe_audio(
    file: UploadFile = File(...),
    language_hint: str | None = Form(default=None),
):
    audio_bytes = await file.read()
    return speech_service.transcribe_bytes(
        audio_bytes=audio_bytes,
        filename=file.filename or "audio.wav",
        language_hint=language_hint,
    )


@voice_router.get("/ai/status", response_model=AIStatusResponse)
def ai_status(provider: LLMProvider = Depends(get_llm_provider)):
    settings = get_settings()
    ollama_ok, model_ok = provider.health_check()
    whisper_installed = speech_service.is_installed()
    whisper_ready = speech_service.is_model_ready()

    fallbacks = ["manual_structured_entry", "deterministic_confirmation_parser"]
    if not whisper_ready:
        fallbacks.append("typed_transcript_input")

    return AIStatusResponse(
        ollama_available=ollama_ok,
        ollama_base_url=settings.OLLAMA_BASE_URL,
        required_model=settings.OLLAMA_MODEL,
        required_model_available=model_ok,
        whisper_installed=whisper_installed,
        whisper_model=settings.STT_MODEL,
        whisper_model_ready=whisper_ready,
        fallback_modes=fallbacks,
    )
