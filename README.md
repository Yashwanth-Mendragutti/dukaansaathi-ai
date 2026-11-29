# DukaanSaathi AI

**Record every sale. Catch costly mistakes. Understand every rupee.**
*Bolkar Hisaab Karo. Galtiyon Se Bacho.*

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.136-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.6-3178C6?logo=typescript&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-qwen2.5%3A3b-000000)
![Faster-Whisper](https://img.shields.io/badge/Faster--Whisper-small%20CPU%20INT8-4B5563)
![Tests](https://img.shields.io/badge/Backend%20Tests-99%20Passed-16A34A)
![Docker](https://img.shields.io/badge/Docker%20Compose-Ready-2496ED?logo=docker&logoColor=white)

## Product Overview

**DukaanSaathi AI** is a multilingual, voice-first financial safety assistant prototype built for Indian kirana shopkeepers, street vendors, and small retailers. Rather than acting as a simple voice billing tool, it pairs local speech recognition and LLM intent extraction with a deterministic **Transaction Guardian** that validates every rupee, clarifies ambiguities, and requires explicit merchant confirmation before any financial write occurs.

## Problem Statement

Small merchants across India frequently track daily sales, partial payments, and customer credit (*udhaar*) using handwritten *khata* books or mental calculations. This leads to:
- Forgotten customer credit and unrecorded partial payments
- Accidental duplicate entries or wrong totals
- Inventory mismatches between physical stock and sales
- Difficulty correcting past mistakes without losing audit history

## Our Solution

DukaanSaathi AI lets merchants speak naturally in **Hindi, Hinglish, or English** while enforcing a strict financial trust boundary:
- **AI proposes** structured transaction interpretations.
- **Deterministic business rules validate** stock, units, prices, and credit limits.
- **Merchants explicitly confirm** every transaction preview before an atomic database commit.

## Why DukaanSaathi AI Is Different

- **AI Interpretation vs. Financial Authority:** The local LLM (`qwen2.5:3b`) never computes authoritative totals, never invents catalog prices, and never commits database records.
- **Context-Aware Clarification:** Ambiguous products (e.g., *tel* matching both *Fortune oil* and *Saffola oil*) and missing payment methods trigger focused one-at-a-time questions.
- **Auditable Corrections:** Payment corrections create signed adjustment entries and audit records while preserving original sale history and leaving inventory untouched.
- **Database-Grounded Queries:** Business questions (*"Aaj kitni bikri hui?"*, *"Ramesh ka kitna udhaar baaki hai?"*) execute deterministic SQLAlchemy queries rather than LLM-generated estimates.

## Product Screenshots

> *Note: The screenshots below show demonstration data captured across different prototype testing sessions and do not represent a single continuous financial state.*

### Home Dashboard
![DukaanSaathi AI Home Dashboard](docs/images/dashboard.png)
*Backend-grounded daily sales, cash/UPI collections, outstanding credit, low-stock alerts, and quick voice access.*

### Transaction Guardian — Context-Aware Clarification
| Product Clarification | Payment Method Clarification |
|---|---|
| ![Product Clarification](docs/images/product-clarification.png) | ![Payment Method Clarification](docs/images/payment-clarification.png) |
| *Detects ambiguous product aliases (Fortune vs. Saffola) before proceeding.* | *Enforces explicit payment method selection (Cash vs. UPI) for positive payments.* |

### Deterministic Preview & Explicit Confirmation
![Repayment Preview](docs/images/repayment-preview.png)
*Receipt-style repayment preview awaiting explicit merchant confirmation before any ledger write.*

### Digital Khata & Inventory
| Digital Khata | Verified Inventory |
|---|---|
| ![Digital Khata](docs/images/digital-khata.png) | ![Inventory](docs/images/inventory.png) |
| *Customer credit balances and auditable ledger entries.* | *Real-time stock in merchant-friendly units with low-stock indicators.* |

## Key Features

- **Multilingual Voice & Editable Transcripts:** Browser `MediaRecorder` → Faster-Whisper (`small`, CPU `int8`) with editable transcripts before processing.
- **Transaction Guardian:** Blocks insufficient stock, invalid units, overpayments, and anonymous credit sales; warns on possible duplicates.
- **Digital Khata & Credit Ledger:** Tracks customer balances, credit sales, partial payments, and repayments.
- **Verified Inventory:** Integer base-unit tracking (`gram`, `millilitre`, `piece`) with historical price snapshots on sale items.
- **Idempotent Atomic Commits:** SQLite `BEGIN IMMEDIATE` serialization with `Idempotency-Key` retry protection.

## How It Works

1. Merchant speaks or types a transaction in Hindi, Hinglish, or English.
2. Faster-Whisper transcribes audio locally; the merchant can review or edit the transcript.
3. Hybrid deterministic + `qwen2.5:3b` extraction proposes an intent and entities.
4. Transaction Guardian validates against the SQLite catalog and asks for clarification if needed.
5. Merchant reviews the receipt-style preview and explicitly confirms.
6. Backend atomically commits sale, payment, credit ledger, stock movement, and audit records.

## System Architecture

```mermaid
flowchart LR
    A["Merchant Voice / Text"] --> B["Faster-Whisper (CPU INT8)"]
    B --> C["Editable Transcript"]
    C --> D["Hybrid Parser + Ollama (qwen2.5:3b)"]
    D --> E["Entity Resolution & Clarification"]
    E --> F["Transaction Guardian (Deterministic Rules)"]
    F --> G["Explicit Merchant Confirmation"]
    G --> H["Atomic Engine (BEGIN IMMEDIATE + Idempotency)"]
    H --> I["SQLite Ledger, Stock & Audit Events"]
    I --> J["Dashboard, Khata, Inventory & Queries"]
```

## Technology Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, React Router, Lucide Icons
- **Backend:** Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.x, SQLite, Alembic, Uvicorn
- **Local AI & Speech:** Ollama (`qwen2.5:3b`), Faster-Whisper (`small`, CPU `int8`)
- **Deployment & Testing:** Docker Compose, Nginx, Pytest

## Docker Quick Start

Requires Docker Desktop or Docker Engine with Compose. **No API keys or `.env` file are required.**

```bash
docker compose up --build -d
```

Open **http://localhost:3000**.

- The application starts and remains usable via typed/structured entry even before local AI models are downloaded.
- Internet access is required for initial Docker image builds and first-time AI model downloads.

## Optional AI Model Provisioning

To enable full local AI intent extraction and speech transcription inside Docker, run these one-time commands:

```bash
docker compose exec ollama ollama pull qwen2.5:3b
```

```bash
docker compose exec backend python scripts/setup_whisper.py
```

## Three-Minute Demo Walkthrough

On a fresh seeded demo database:

1. Open **http://localhost:3000/voice** and speak or enter:
   *"Ramesh ko 2 kilo chawal aur 1 litre tel diya, 100 rupaye liye, baaki udhaar."*
2. Resolve product ambiguity: **"Fortune"** (Rice `2 kg × ₹60 = ₹120`, Fortune oil `1 L × ₹150 = ₹150`).
3. Resolve payment method: **"Cash"** (`₹270` total, `₹100` cash, `₹170` credit).
4. Confirm: **"Haan, confirm karo."**
5. Submit payment correction: *"Ramesh ne 100 nahi, 150 rupaye diye the."* → Confirm (`₹150` cash, `₹120` credit).
6. Submit credit repayment: *"Ramesh ne purane udhaar ke 50 rupaye cash diye."* → Confirm (`₹200` cash, `₹70` credit).
7. Ask business queries: *"Aaj kitni bikri hui?"* (**₹270**), *"Aaj cash kitna aaya?"* (**₹200**), *"Ramesh ka kitna udhaar baaki hai?"* (**₹70**), *"Chawal kitna stock mein hai?"* (**48 kg**).

*(Repayments reduce outstanding credit and increase cash collections without increasing gross sales; final sale count remains **1**.)*

## Verified Engineering Achievements

- **99/99** backend regression tests passing (`0` failed, `0` skipped)
- Financial demo scenarios A–F verified end-to-end
- Real `qwen2.5:3b` end-to-end conversational workflow verified
- **58/60** (`96.7%`) text-intent classification accuracy on the 60-utterance multilingual benchmark *(text intent benchmark, not overall speech recognition accuracy)*
- Physical microphone testing completed for supported voice workflows
- Clean-checkout Docker Compose deployment verified without `.env` or API keys, with database persistence across backend container restarts

## Testing and Local Development

```bash
# Backend regression suite (99 tests)
python -m pytest backend/tests -v

# Mandatory financial demo verification
python backend/scripts/verify_demo.py

# Frontend production build
cd frontend && npm run build
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Frontend Architecture](docs/FRONTEND_ARCHITECTURE.md)
- [API Contract](docs/API_CONTRACT.md)
- [Docker Deployment Guide](docs/DOCKER_DEPLOYMENT.md)
- [Local AI Configuration](docs/LOCAL_AI_CONFIGURATION.md)
- [Conversation State Architecture](docs/CONVERSATION_STATE_ARCHITECTURE.md)
- [Intent Reliability Benchmark](docs/INTENT_RELIABILITY_BENCHMARK.md)
- [Speech Model Comparison](docs/SPEECH_MODEL_COMPARISON.md)
- [Demo Runbook](docs/DEMO_RUNBOOK.md)
- [Release Readiness](docs/RELEASE_READINESS.md)

## Known Limitations

- Single-shop local hackathon prototype without production authentication or role-based access control.
- UPI payments are `merchant_reported` and not independently bank-verified.
- Only payment-amount corrections are supported; quantity and customer corrections are outside the current scope.
- Speech recognition may require manual transcript editing for noisy audio or heavy code-switching.
- CPU inference latency depends on host hardware; initial model provisioning requires internet access.
- Merchant adoption and business impact have not yet been validated through field trials.

## Future Roadmap (Planned)

- Merchant pilot testing and field feedback
- Improved regional-language speech recognition
- Production authentication and multi-shop support
- Expanded correction workflows (quantity and customer)
- Optional verified payment integrations

## Hackathon Information

- **Hackathon:** Scaler × Wispr Flow — Build for Bharat
- **Track:** Small Business
- **Repository:** https://github.com/Yashwanth-Mendragutti/dukaansaathi-ai
- **Demo Video:** [Watch DukaanSaathi AI 3-Minute Demo on YouTube](https://youtu.be/_8K1UuVF8Ok)

[![DukaanSaathi AI Demo Video](https://img.youtube.com/vi/_8K1UuVF8Ok/hqdefault.jpg)](https://youtu.be/_8K1UuVF8Ok)
