"""
Explicit setup script to download and verify the Faster-Whisper multilingual 'base' model.
Does not run automatically during backend startup.
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from faster_whisper import WhisperModel
from huggingface_hub import try_to_load_from_cache
from app.config import get_settings


def main() -> None:
    settings = get_settings()
    print(f"Downloading/loading Faster-Whisper model='{settings.STT_MODEL}' device={settings.STT_DEVICE} compute_type={settings.STT_COMPUTE_TYPE}...")
    t0 = time.perf_counter()
    model = WhisperModel(
        settings.STT_MODEL,
        device=settings.STT_DEVICE,
        compute_type=settings.STT_COMPUTE_TYPE,
    )
    init_sec = time.perf_counter() - t0
    repo_id = f"Systran/faster-whisper-{settings.STT_MODEL}"
    cached = try_to_load_from_cache(repo_id=repo_id, filename="model.bin")
    size_mb = os.path.getsize(cached) / (1024 * 1024) if cached and os.path.exists(cached) else 0.0
    print(f"Model loaded in {init_sec:.2f}s")
    print(f"Cache path: {cached}")
    print(f"model.bin size: {size_mb:.2f} MB")
    del model


if __name__ == "__main__":
    main()
