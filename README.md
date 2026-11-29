# DukaanSaathi AI

**Record every sale. Catch costly mistakes. Understand every rupee.**
*Bolkar Hisaab Karo. Galtiyon Se Bacho.*

DukaanSaathi AI is a voice-first financial safety assistant prototype designed for Indian kirana shopkeepers, street vendors, and small retailers, built for the **Scaler × Wispr Flow — Build for Bharat** hackathon.

## Problem & Solution
Small merchants often track daily sales and customer credit (*udhaar*) in handwritten *khata* books or mental math, leading to forgotten credit, wrong totals, and stock mismatches. DukaanSaathi AI lets merchants speak naturally in Hindi, Hinglish, or English while a deterministic **Transaction Guardian** validates every rupee, clarifies ambiguities, and requires explicit confirmation before committing any financial record.

## Key Features
- **Multilingual Voice & Text Entry:** Faster-Whisper (`small`, CPU `int8`) + local Ollama (`qwen2.5:3b`) with editable transcripts.
- **Transaction Guardian:** Deterministic validation for unknown/ambiguous products, insufficient stock, missing payment methods, and duplicate transactions.
- **Explicit Confirmation & Idempotency:** Atomic SQLite (`BEGIN IMMEDIATE`) commits with `Idempotency-Key` protection.
- **Digital Khata & Payment Corrections:** Auditable customer credit ledger, repayments, and signed payment-amount adjustments.
- **Database-Grounded Business Queries:** Instant answers for daily sales, cash/UPI collections, customer credit, and stock.

## Quick Start (Docker — Recommended for Judges)
Requires Docker Desktop (no API keys or `.env` file required):

```powershell
docker compose up --build -d
```
Open **http://localhost:3000**.

### Optional AI Model Provisioning (One-Time, Requires Internet)
```powershell
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec backend python scripts/setup_whisper.py
```
The application starts and remains usable via typed/structured entry even before AI models are downloaded.

## 3-Minute Demo Walkthrough
1. Open **http://localhost:3000/voice** and speak/enter: *"Ramesh ko 2 kilo chawal aur 1 litre tel diya, 100 rupaye liye, baaki udhaar."*
2. Resolve product ambiguity (**Fortune**) and payment method (**Cash**).
3. Review the **₹270** preview (`₹100` cash, `₹170` credit) and confirm (**"Haan, confirm karo."**).
4. Correct payment: *"Ramesh ne 100 nahi, 150 rupaye diye the."* → Confirm.
5. Record repayment: *"Ramesh ne purane udhaar ke 50 rupaye cash diye."* → Confirm.
6. Ask: *"Aaj kitni bikri hui?"* (`₹270`), *"Aaj cash kitna aaya?"* (`₹200`), *"Ramesh ka kitna udhaar baaki hai?"* (`₹70`).

## Regression Tests & Local Development
```powershell
# Backend tests (99 tests)
python -m pytest backend/tests -v

# Financial demo verification
python backend/scripts/verify_demo.py

# Frontend production build
cd frontend && npm run build
```

## Known Limitations
- Single-shop local hackathon prototype without production authentication/RBAC.
- UPI payments are `merchant_reported` (no external bank/NPCI verification).
- Only payment-amount corrections are supported; quantity and customer corrections are out of scope.
- First-time Docker AI model provisioning requires internet access; CPU inference latency depends on hardware.
