# DukaanSaathi AI — Speech Model Comparison (`base` vs `small`, CPU INT8)

| Model | File | Warm Latencies (s) | Actual Transcript | Critical Fields |
|---|---|---|---|---|
| `base` | `English_sale.wav` | `0.97, 0.87, 0.84` | `"Priya bought two kilograms of rice and paid 120 rupees in cash."` | PASS |
| `base` | `hindi_sale.wav` | `1.07, 1.06, 1.04` | `"Suresh, 2 Kg, Atta, Cheeni, Dal, Fortune, Suresh, Rs. 50 Kg, Udhaar."` | PARTIAL (hallucinations) |
| `base` | `hinglish_sale.wav` | `1.72, 1.74, 1.71` | `"Ramesh got 2 kg Chawal and 1 litre fortune-tale, 100 Rs cash, Liyya, Baki Udhaar."` | PARTIAL (`fortune-tale`) |
| **`small`** | `English_sale.wav` | `2.57, 2.48, 2.62` | `"Priya bought 2 kgs of rice and paid Rs.120 in cash."` | **PASS (100%)** |
| **`small`** | `hindi_sale.wav` | `2.93, 2.82, 2.82` | `"Suresh ko 2 kg, Atta aur 1 kg cheeni di, 50 rupiah Nakad liye, Baaki Udhaar."` | **PASS (zero hallucinations)** |
| **`small`** | `hinglish_sale.wav` | `5.39, 5.04, 5.28` | `"Ramesh, 2 kg, Chawal, 1 liter, Fortune, Oil, 100 Rs. Cash, Baki Udhaar."` | **PASS (`Fortune, Oil` preserved)** |

**Selected Model:** `Systran/faster-whisper-small` (`CPU`, `INT8`, `task="transcribe"`, `vad_filter=True`, `beam_size=3`, `condition_on_previous_text=False`). `base` remains supported via `STT_MODEL=base`.
