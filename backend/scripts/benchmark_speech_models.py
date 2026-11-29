"""
Reusable Speech Model Benchmark: Faster-Whisper Base vs Small (CPU INT8).
"""
import gc
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from faster_whisper import WhisperModel

CATALOG_PROMPT = (
    "Chawal, Atta, Cheeni, Dal, Fortune, Saffola, Parle-G, Good Day, "
    "Milk, Tea, Udhaar, Nakad, Cash, UPI, Ramesh, Suresh, Priya, Sharma ji."
)

FILES = [
    ("English_sale.wav", "en"),
    ("hindi_sale.wav", "hi"),
    ("hinglish_sale.wav", None),
]


def benchmark_model(model_name: str) -> None:
    print(f"\n=== Benchmarking Faster-Whisper '{model_name}' (cpu, int8) ===")
    t0 = time.perf_counter()
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    init_sec = time.perf_counter() - t0
    print(f"Init latency: {init_sec:.2f}s")

    for fname, lang in FILES:
        fpath = Path(__file__).resolve().parent.parent.parent / "test_audio" / fname
        if not fpath.exists():
            print(f"  MISSING: {fpath}")
            continue
        latencies = []
        transcript = ""
        detected_lang = None
        for _ in range(3):
            t_start = time.perf_counter()
            segments, info = model.transcribe(
                str(fpath),
                task="transcribe",
                language=lang,
                beam_size=3,
                vad_filter=True,
                condition_on_previous_text=False,
                initial_prompt=CATALOG_PROMPT,
            )
            transcript = " ".join(s.text.strip() for s in segments).strip()
            latencies.append(round(time.perf_counter() - t_start, 2))
            detected_lang = getattr(info, "language", None)
        print(f"  {fname} (lang_hint={lang}, detected={detected_lang}): warm={latencies}s -> {transcript}")

    del model
    gc.collect()


if __name__ == "__main__":
    for m in ["base", "small"]:
        benchmark_model(m)
