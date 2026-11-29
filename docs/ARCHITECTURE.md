# DukaanSaathi AI — Architecture (Phase 1)

## 1. Fundamental Trust Boundary
```text
Merchant input → [Phase 2: AI proposal] → Deterministic Validation (Guardian)
→ Clarification (if needed) → Financial Preview → Explicit Merchant Confirmation
→ Atomic Database Commit (BEGIN IMMEDIATE) → Audit Trail
```
- **AI (Phase 2):** Interpretation layer only. Never commits financial records or invents prices.
- **Deterministic Backend:** Financial authority. Computes all totals in integer paise using `Decimal(..., ROUND_HALF_UP)`.
- **Merchant:** Confirmation authority.
- **SQLite Database:** Source of truth.

## 2. Database Design
- **Monetary values:** Stored as integer paise (`100 paise = ₹1`).
- **Inventory quantities:** Stored as integer base units (`gram`, `millilitre`, `piece`).
- **SQLite Pragmas:** `PRAGMA foreign_keys=ON;`, `PRAGMA busy_timeout=5000;`, `PRAGMA journal_mode=WAL;` (for file-backed DBs).
- **Write Serialization:** Critical financial commits use `BEGIN IMMEDIATE` via `immediate_transaction(db)`.

## 3. Transaction Lifecycle
1. **Create Draft (`POST /api/v1/drafts`):** Validates payload via Transaction Guardian, computes preview, stores `transaction_drafts` row. Zero financial side effects.
2. **Update Draft (`PATCH /api/v1/drafts/{id}`):** Resolves clarifications, increments `draft_version`, recomputes preview.
3. **Confirm Draft (`POST /api/v1/drafts/{id}/confirm`):** Requires `Idempotency-Key` header, `expected_draft_version`, `confirmed=true`, and any required warning acknowledgments. Revalidates stock and catalog prices inside `BEGIN IMMEDIATE` before committing.

## 4. Idempotency & Corrections
- **Idempotency:** `idempotency_records` enforces `UNIQUE(operation_scope, idempotency_key)`. Identical retries return the stored response; different payloads with the same key return `409 Conflict`.
- **Payment Corrections:** Creates a signed `payment_adjustment` row in `payments`, a corresponding `credit_entries` adjustment, and a `transaction_corrections` record. Original sale and payment rows are never overwritten, and inventory is untouched.
