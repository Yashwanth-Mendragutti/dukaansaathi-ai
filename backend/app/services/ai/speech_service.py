import os
import tempfile
import time
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.schemas.ai import TranscriptionResponse
from app.services.exceptions import DomainError


class SpeechService:
    def __init__(self):
        self._model: Any = None

    def is_installed(self) -> bool:
        try:
            import faster_whisper  # noqa: F401
            return True
        except ImportError:
            return False

    def is_model_ready(self) -> bool:
        if self._model is not None:
            return True
        settings = get_settings()
        try:
            from huggingface_hub import try_to_load_from_cache
            repo_id = f"Systran/faster-whisper-{settings.STT_MODEL}"
            cached = try_to_load_from_cache(repo_id=repo_id, filename="model.bin")
            return cached is not None and os.path.exists(cached)
        except Exception:
            return False

    def _get_model(self):
        if self._model is not None:
            return self._model
        if not self.is_installed():
            raise DomainError(
                "WHISPER_NOT_INSTALLED",
                "faster-whisper is not installed. Use typed input or install faster-whisper.",
                503,
            )
        if not self.is_model_ready():
            settings = get_settings()
            raise DomainError(
                "WHISPER_MODEL_NOT_DOWNLOADED",
                f"Whisper model '{settings.STT_MODEL}' is not downloaded locally. "
                "Run setup_whisper.py or use typed input.",
                503,
            )
        from faster_whisper import WhisperModel

        settings = get_settings()
        self._model = WhisperModel(
            settings.STT_MODEL,
            device=settings.STT_DEVICE,
            compute_type=settings.STT_COMPUTE_TYPE,
        )
        return self._model

    def transcribe_bytes(
        self,
        audio_bytes: bytes,
        filename: str = "audio.wav",
        language_hint: str | None = None,
    ) -> TranscriptionResponse:
        settings = get_settings()
        if not audio_bytes:
            raise DomainError("EMPTY_AUDIO", "Uploaded audio file is empty.", 400)

        max_bytes = settings.STT_MAX_UPLOAD_MB * 1024 * 1024
        if len(audio_bytes) > max_bytes:
            raise DomainError(
                "AUDIO_TOO_LARGE",
                f"Audio file exceeds maximum size of {settings.STT_MAX_UPLOAD_MB} MB.",
                413,
            )

        suffix = Path(filename).suffix.lower() or ".wav"
        if suffix not in (".wav", ".webm", ".mp3", ".m4a", ".ogg"):
            raise DomainError(
                "UNSUPPORTED_AUDIO_FORMAT",
                f"Unsupported audio format '{suffix}'. Supported: wav, webm, mp3, m4a, ogg.",
                400,
            )

        model = self._get_model()
        start_time = time.perf_counter()
        tmp_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(audio_bytes)
                tmp_path = tmp.name

            # Validate actual decoded duration via PyAV before transcribing
            try:
                import av
                with av.open(tmp_path) as container:
                    if container.duration is not None:
                        dur_sec = float(container.duration) / 1_000_000.0
                        if dur_sec > settings.STT_MAX_AUDIO_SECONDS:
                            raise DomainError(
                                "AUDIO_DURATION_EXCEEDED",
                                f"Audio duration ({dur_sec:.1f}s) exceeds maximum {settings.STT_MAX_AUDIO_SECONDS}s.",
                                400,
                            )
            except DomainError:
                raise
            except Exception as exc:
                raise DomainError("INVALID_AUDIO_FILE", f"Could not decode audio: {exc}", 400) from exc

            lang_param = None if language_hint in (None, "", "auto", "hinglish") else language_hint
            catalog_prompt = (
                "Chawal, Atta, Cheeni, Dal, Fortune, Saffola, Parle-G, Good Day, "
                "Milk, Tea, Udhaar, Nakad, Cash, UPI, Ramesh, Suresh, Priya, Sharma ji."
            )
            segments, info = model.transcribe(
                tmp_path,
                task="transcribe",
                language=lang_param,
                beam_size=3,
                vad_filter=True,
                condition_on_previous_text=False,
                initial_prompt=catalog_prompt,
            )
            transcript = " ".join(seg.text.strip() for seg in segments).strip()
            latency_ms = int((time.perf_counter() - start_time) * 1000)

            return TranscriptionResponse(
                transcript=transcript,
                language=getattr(info, "language", None),
                language_probability=getattr(info, "language_probability", None),
                duration_seconds=getattr(info, "duration", None),
                processing_latency_ms=latency_ms,
                model=settings.STT_MODEL,
                device=settings.STT_DEVICE,
            )
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass


speech_service = SpeechService()
