# DukaanSaathi AI — Conversation State Architecture

## State Machine
- `idle`: Ready for new sale, repayment, payment correction, or business query.
- `clarifying`: Active draft (`active_draft_id`, `active_draft_version`) has an unresolved field (`active_clarification_field`, `active_clarification_options`) or `pending_payment_clarification` (correction vs repayment).
- `awaiting_confirmation`: Draft is `ready`; requires explicit merchant confirmation (`Haan, confirm karo.` or UI button) + `Idempotency-Key`.
- `committed`: Draft committed atomically; `recent_sale_id` preserved for subsequent corrections.
- `cancelled` / `expired`: Draft closed with zero financial side effects.

## Safety Guarantees
- Read-only `BUSINESS_QUERY` utterances during `clarifying` or `awaiting_confirmation` are answered without mutating or losing `active_draft_id`.
- `CONFIRMATION` is strictly matched against `CONFIRMATION_PHRASES` and rejected if `state != "awaiting_confirmation"`.
- Incomplete payment statements (`customer + amount`, no items) enter `clarifying` (`pending_payment_clarification`) instead of creating an empty-item sale.
