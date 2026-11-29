"""
Verify actual human audio recordings in test_audio/ through /api/v1/voice/transcribe
and downstream Ollama qwen2.5:3b extraction.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from app.main import create_app
from app.services.ai.ollama_provider import OllamaProvider
from app.services.ai.extraction_service import extract_hybrid


def main() -> None:
    audio_dir = Path(__file__).resolve().parent.parent.parent / "test_audio"
    files = ["English_sale.wav", "hindi_sale.wav", "hinglish_sale.wav"]
    app = create_app()
    provider = OllamaProvider()
    ok, model_ok = provider.health_check()
    print(f"Ollama available={ok}, qwen2.5:3b available={model_ok}")

    with TestClient(app) as client:
        for fname in files:
            fpath = audio_dir / fname
            if not fpath.exists():
                print(f"MISSING: {fpath}")
                continue
            with open(fpath, "rb") as f:
                r = client.post("/api/v1/voice/transcribe", files={"file": (fname, f, "audio/wav")})
            print(f"\n=== {fname} (HTTP {r.status_code}) ===")
            data = r.json()
            print(f"Transcript: {data.get('transcript')}")
            print(f"Language: {data.get('language')} | Duration: {data.get('duration_seconds')}s | Latency: {data.get('processing_latency_ms')}ms")
            if ok and model_ok and data.get("transcript"):
                ext = extract_hybrid(data["transcript"], provider).extraction
                print(f"Downstream Extraction: intent={ext.intent}, cust={ext.customer_name}, items={[(i.spoken_product_name, i.quantity, i.unit) for i in ext.items]}, pay={ext.payment_amount_rupees}, method={ext.payment_method}, credit={ext.remaining_as_credit}")


if __name__ == "__main__":
    main()
