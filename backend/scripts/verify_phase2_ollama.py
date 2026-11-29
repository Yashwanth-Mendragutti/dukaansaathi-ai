"""
Actual local Ollama (qwen2.5:3b) integration verification for DukaanSaathi AI Phase 2.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.ai.ollama_provider import OllamaProvider
from app.services.ai.extraction_service import extract_hybrid


SAMPLES = [
    ("Ex1 Hinglish Sale", "Ramesh ko 2 kilo chawal aur 1 litre Fortune tel diya, 100 rupaye cash liye, baaki udhaar."),
    ("Ex2 Hindi Sale", "सुरेश को 2 किलो आटा और 1 किलो चीनी दी, 50 रुपये नकद लिए, बाकी उधार।"),
    ("Ex3 English Sale", "Priya bought 2 kg rice and paid 120 rupees in cash."),
    ("Ex4 Ambiguous Oil + Missing Method", "Ramesh ko 2 litre tel diya, 100 rupaye liye, baaki udhaar."),
    ("Ex5 Full Credit Sale", "Sharma ji ko 5 kilo chawal udhaar diya."),
    ("Payment Correction", "Ramesh ne 100 nahi, 150 rupaye diye the."),
    ("Customer Repayment", "Ramesh ne purane udhaar ke 50 rupaye cash diye."),
    ("Business Query", "Aaj kitni bikri hui?"),
    ("Unsupported Input", "Aaj mausam kaisa hai?"),
]


def main() -> None:
    provider = OllamaProvider()
    ok, model_ok = provider.health_check()
    print(f"Ollama available={ok}, qwen2.5:3b available={model_ok}")
    if not (ok and model_ok):
        print("Ollama or qwen2.5:3b not available. Exiting.")
        sys.exit(1)

    latencies = []
    for label, text in SAMPLES:
        t0 = time.perf_counter()
        out = extract_hybrid(text, provider)
        dt = time.perf_counter() - t0
        latencies.append(dt)
        ext = out.extraction
        print(
            f"[{label}] ({dt:.2f}s) intent={ext.intent} cust={ext.customer_name} "
            f"items={[(i.spoken_product_name, i.quantity, i.unit) for i in ext.items]} "
            f"pay={ext.payment_amount_rupees} method={ext.payment_method} "
            f"credit={ext.remaining_as_credit} query={ext.query_type}"
        )

    avg = sum(latencies) / len(latencies)
    print(f"\nCompleted {len(SAMPLES)} real Ollama extractions. Average latency: {avg:.2f}s")


if __name__ == "__main__":
    main()
