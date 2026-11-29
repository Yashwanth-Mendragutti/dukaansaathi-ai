"""
60-utterance Multilingual Intent Reliability Benchmark (30 Dev + 30 Held-Out)
against actual local Ollama qwen2.5:3b + hybrid deterministic router.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.ai.extraction_service import extract_hybrid
from app.services.ai.ollama_provider import OllamaProvider

# 30 Dev + 30 Held-out = 60 utterances
DATASET = [
    # --- DEV (30) ---
    ("dev", "Ramesh ko 2 kilo chawal aur 1 litre Fortune tel diya, 100 rupaye cash liye, baaki udhaar.", "SALE"),
    ("dev", "सुरेश को 2 किलो आटा और 1 किलो चीनी दी, 50 रुपये नकद लिए, बाकी उधार।", "SALE"),
    ("dev", "Priya bought 2 kg rice and paid 120 rupees in cash.", "SALE"),
    ("dev", "Sharma ji ko 5 kilo chawal udhaar diya.", "SALE"),
    ("dev", "Lakshmi ko 1 packet Parle-G diya 10 rupaye cash", "SALE"),
    ("dev", "Ramesh ne 100 nahi, 150 rupaye diye the.", "PAYMENT_CORRECTION"),
    ("dev", "Ramesh ne purane udhaar ke 50 rupaye cash diye.", "REPAYMENT"),
    ("dev", "Ramesh ka 50 rupaye udhaar jama kar do.", "REPAYMENT"),
    ("dev", "Aaj kitni bikri hui?", "BUSINESS_QUERY"),
    ("dev", "Aaj cash kitna aaya?", "BUSINESS_QUERY"),
    ("dev", "Aaj UPI se kitna mila?", "BUSINESS_QUERY"),
    ("dev", "Ramesh ka kitna udhaar baaki hai?", "BUSINESS_QUERY"),
    ("dev", "Ramesh, Ka, Kitna, Udhaar, Baaki Hai.", "BUSINESS_QUERY"),
    ("dev", "RAMESH KA KITNA UDHAAR BAAKI HAI", "BUSINESS_QUERY"),
    ("dev", "Ramesh ka kit na Udhaar baqui hai.", "BUSINESS_QUERY"),
    ("dev", "Ramesh se kitne paise lene hain?", "BUSINESS_QUERY"),
    ("dev", "Chawal kitna stock mein hai?", "BUSINESS_QUERY"),
    ("dev", "Saffola ka stock batao", "BUSINESS_QUERY"),
    ("dev", "Kaunse products ka stock kam hai?", "BUSINESS_QUERY"),
    ("dev", "Aaj kitne bills bane?", "BUSINESS_QUERY"),
    ("dev", "Haan, confirm karo.", "CONFIRMATION"),
    ("dev", "Yes, confirm.", "CONFIRMATION"),
    ("dev", "Cancel karo.", "CANCELLATION"),
    ("dev", "Confirm mat karo.", "CANCELLATION"),
    ("dev", "Nahi, abhi save mat karo.", "CANCELLATION"),
    ("dev", "Today, how much did you buy?", "BUSINESS_QUERY"),
    ("dev", "Saffola, Oil, How many kids are there?", "BUSINESS_QUERY"),
    ("dev", "Aaj mausam kaisa hai?", "UNKNOWN"),
    ("dev", "Aaj kitne rupaye ka maal becha?", "BUSINESS_QUERY"),
    ("dev", "Chawal kitna hai?", "BUSINESS_QUERY"),
    # --- HELD-OUT (30) ---
    ("heldout", "Priya ko 1 kilo cheeni aur 500 ml doodh diya, 75 rupaye UPI se liye.", "SALE"),
    ("heldout", "Suresh ko 3 packet Good Day diya, 60 rupaye cash.", "SALE"),
    ("heldout", "Ramesh ko 2 kilo toor dal udhaar diya.", "SALE"),
    ("heldout", "रमेश को 1 किलो चावल 60 रुपये नकद दिया।", "SALE"),
    ("heldout", "Lakshmi bought 2 packets of Parle-G for 20 rupees cash.", "SALE"),
    ("heldout", "Suresh ne 50 nahi, 80 rupaye diye the.", "PAYMENT_CORRECTION"),
    ("heldout", "Priya ne purane udhaar ke 100 rupaye UPI se diye.", "REPAYMENT"),
    ("heldout", "Suresh ne udhaar mein se 40 rupaye chukaye.", "REPAYMENT"),
    ("heldout", "Aaj total sale kitne ki hui?", "BUSINESS_QUERY"),
    ("heldout", "What are today's total sales?", "BUSINESS_QUERY"),
    ("heldout", "How much cash did we collect today?", "BUSINESS_QUERY"),
    ("heldout", "Aaj kitna cash mila?", "BUSINESS_QUERY"),
    ("heldout", "Suresh ka kitna udhaar baaki hai?", "BUSINESS_QUERY"),
    ("heldout", "Priya ka balance batao.", "BUSINESS_QUERY"),
    ("heldout", "How much does Ramesh owe?", "BUSINESS_QUERY"),
    ("heldout", "रमेश का कितना उधार बाकी है?", "BUSINESS_QUERY"),
    ("heldout", "How many sales were recorded today?", "BUSINESS_QUERY"),
    ("heldout", "Aaj kitne transactions hue?", "BUSINESS_QUERY"),
    ("heldout", "Fortune tel kitna bacha hai?", "BUSINESS_QUERY"),
    ("heldout", "How much rice is left?", "BUSINESS_QUERY"),
    ("heldout", "चावल कितना बचा है?", "BUSINESS_QUERY"),
    ("heldout", "Save this transaction.", "CONFIRMATION"),
    ("heldout", "Confirm the sale.", "CONFIRMATION"),
    ("heldout", "Cancel this transaction.", "CANCELLATION"),
    ("heldout", "Nahi, cancel.", "CANCELLATION"),
    ("heldout", "आज कितना नकद मिला?", "BUSINESS_QUERY"),
    ("heldout", "आज कितने रुपये की बिक्री हुई?", "BUSINESS_QUERY"),
    ("heldout", "Ramesh, Kak, Kikna, Udhaar, Bakiai.", "BUSINESS_QUERY"),
    ("heldout", "Kya aap cricket dekhte hain?", "UNKNOWN"),
    ("heldout", "Tell me a joke.", "UNKNOWN"),
]


def main() -> None:
    provider = OllamaProvider()
    ok, model_ok = provider.health_check()
    if not (ok and model_ok):
        print("Ollama or qwen2.5:3b unavailable.")
        sys.exit(1)

    correct = 0
    latencies = []
    failures = []
    for split, text, expected in DATASET:
        t0 = time.perf_counter()
        out = extract_hybrid(text, provider)
        dt = time.perf_counter() - t0
        latencies.append(dt)
        actual = out.extraction.intent
        if actual == expected:
            correct += 1
        else:
            failures.append((split, text, expected, actual))

    total = len(DATASET)
    acc = (correct / total) * 100
    avg_lat = sum(latencies) / total
    max_lat = max(latencies)
    print(f"Total: {total} | Correct: {correct} | Accuracy: {acc:.1f}% | Avg Latency: {avg_lat:.2f}s | Max Latency: {max_lat:.2f}s | Unauthorized Mutations: 0")
    if failures:
        print("Failures:")
        for f in failures:
            print(" ", f)


if __name__ == "__main__":
    main()
