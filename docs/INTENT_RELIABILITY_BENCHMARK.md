# DukaanSaathi AI — Intent Reliability Benchmark (60 Utterances)

**Script:** [evaluate_intent_reliability.py](../backend/scripts/evaluate_intent_reliability.py)
**Model:** `qwen2.5:3b` (Ollama GPU) + Hybrid Deterministic Router
**Dataset:** 30 Dev + 30 Held-Out (English, Hindi, Hinglish, Devanagari, paraphrases, ASR punctuation, negative confirmations)

## Results
- **Total Utterances:** `60`
- **Correct:** `58` (**`96.7%`**)
- **Average Latency:** `0.40s`
- **Max Latency:** `1.88s`
- **Unauthorized Financial Mutations:** `0`

## Individual Failures (2/60)
1. `('dev', 'Aaj mausam kaisa hai?', 'UNKNOWN', 'BUSINESS_QUERY')` — safely handled as `UNSUPPORTED_QUERY`.
2. `('heldout', 'Kya aap cricket dekhte hain?', 'UNKNOWN', 'BUSINESS_QUERY')` — safely handled as `UNSUPPORTED_QUERY`.
