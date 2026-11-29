# DukaanSaathi AI — API Contract (v1)

Base URL: `http://127.0.0.1:8000`
Swagger UI: `http://127.0.0.1:8000/docs`

## Endpoints
- **Health:** `GET /api/health`
- **Products:**
  - `GET /api/v1/products`
  - `GET /api/v1/products/search?q=...`
  - `GET /api/v1/products/{product_id}`
  - `GET /api/v1/inventory/low-stock`
- **Customers:**
  - `GET /api/v1/customers`
  - `GET /api/v1/customers/search?q=...`
  - `GET /api/v1/customers/{customer_id}`
  - `GET /api/v1/customers/{customer_id}/ledger`
- **Drafts:**
  - `POST /api/v1/drafts`
  - `GET /api/v1/drafts/{draft_id}`
  - `PATCH /api/v1/drafts/{draft_id}`
  - `POST /api/v1/drafts/{draft_id}/confirm` (requires `Idempotency-Key` header)
  - `POST /api/v1/drafts/{draft_id}/cancel`
- **Sales & Audit:**
  - `GET /api/v1/sales`
  - `GET /api/v1/sales/{sale_id}`
  - `GET /api/v1/sales/{sale_id}/audit`
- **Corrections & Repayments:**
  - `POST /api/v1/sales/{sale_id}/correction-drafts`
  - `POST /api/v1/customers/{customer_id}/repayment-drafts`
- **Reports:**
  - `GET /api/v1/reports/daily?date=YYYY-MM-DD`
  - `GET /api/v1/reports/summary`

## Error Codes
- `400`: `MISSING_IDEMPOTENCY_KEY`, `CONFIRMATION_REQUIRED`, `INVALID_OPERATION_TYPE`
- `404`: `DRAFT_NOT_FOUND`, `PRODUCT_NOT_FOUND`, `CUSTOMER_NOT_FOUND`, `SALE_NOT_FOUND`
- `409`: `STALE_DRAFT_VERSION`, `IDEMPOTENCY_CONFLICT`, `DRAFT_ALREADY_COMMITTED`, `DRAFT_CANCELLED`, `DRAFT_EXPIRED`, `PREVIEW_CHANGED`, `INSUFFICIENT_STOCK`
- `422`: `VALIDATION_FAILED`, `WARNING_ACKNOWLEDGMENT_REQUIRED`
