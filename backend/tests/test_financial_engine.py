from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy import func, select

from app.models import (
    AuditEvent,
    CreditEntry,
    Customer,
    Payment,
    Product,
    Sale,
    StockMovement,
    TransactionCorrection,
    TransactionDraft,
)
from app.services import transaction_engine
from scripts.seed_demo import seed_demo_data


def _get_product(client, sku_or_query: str) -> dict:
    res = client.get(f"/api/v1/products/search?q={sku_or_query}")
    assert res.status_code == 200
    return res.json()[0]


def _get_customer(client, name: str) -> dict:
    res = client.get(f"/api/v1/customers/search?q={name}")
    assert res.status_code == 200
    return res.json()[0]


def test_01_02_startup_without_api_keys_or_ollama(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["database"] == "connected"


def test_03_04_idempotent_seeding(db_session):
    initial_products = db_session.scalar(select(func.count(Product.id)))
    initial_customers = db_session.scalar(select(func.count(Customer.id)))
    initial_movements = db_session.scalar(select(func.count(StockMovement.id)))
    assert initial_products == 10
    assert initial_customers == 5
    assert initial_movements == 10

    # Re-seed should not duplicate
    seed_demo_data(db_session)
    assert db_session.scalar(select(func.count(Product.id))) == 10
    assert db_session.scalar(select(func.count(Customer.id))) == 5
    assert db_session.scalar(select(func.count(StockMovement.id))) == 10


def test_05_full_cash_sale(client):
    rice = _get_product(client, "chawal")
    d = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [{"product_id": rice["id"], "quantity": 1, "unit": "kg"}],
                "payment_amount_paise": 6000,
                "payment_method": "cash",
            },
        },
    ).json()
    assert d["confirmation_status"] == "ready"
    c = client.post(
        f"/api/v1/drafts/{d['id']}/confirm",
        headers={"Idempotency-Key": "t05"},
        json={"expected_draft_version": 1, "confirmed": True},
    )
    assert c.status_code == 200
    assert c.json()["total_amount_paise"] == 6000
    assert c.json()["credit_created_paise"] == 0


def test_06_partial_payment_credit_sale(client):
    ramesh = _get_customer(client, "Ramesh")
    rice = _get_product(client, "chawal")
    d = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "customer_id": ramesh["id"],
                "items": [{"product_id": rice["id"], "quantity": 2, "unit": "kg"}],
                "payment_amount_paise": 5000,
                "payment_method": "cash",
            },
        },
    ).json()
    c = client.post(
        f"/api/v1/drafts/{d['id']}/confirm",
        headers={"Idempotency-Key": "t06"},
        json={"expected_draft_version": 1, "confirmed": True},
    ).json()
    assert c["total_amount_paise"] == 12000
    assert c["credit_created_paise"] == 7000
    assert client.get(f"/api/v1/customers/{ramesh['id']}").json()["outstanding_credit_paise"] == 7000


def test_07_fully_unpaid_credit_sale(client):
    ramesh = _get_customer(client, "Ramesh")
    rice = _get_product(client, "chawal")
    d = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "customer_id": ramesh["id"],
                "items": [{"product_id": rice["id"], "quantity": 1, "unit": "kg"}],
                "is_credit_sale": True,
            },
        },
    ).json()
    assert d["confirmation_status"] == "ready"
    c = client.post(
        f"/api/v1/drafts/{d['id']}/confirm",
        headers={"Idempotency-Key": "t07"},
        json={"expected_draft_version": 1, "confirmed": True},
    ).json()
    assert c["credit_created_paise"] == 6000


def test_08_anonymous_credit_sale_rejected(client):
    rice = _get_product(client, "chawal")
    d = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [{"product_id": rice["id"], "quantity": 1, "unit": "kg"}],
                "is_credit_sale": True,
            },
        },
    ).json()
    assert d["confirmation_status"] == "blocked"
    assert any(f["code"] == "MISSING_CUSTOMER_FOR_CREDIT" for f in d["validation_findings"])


def test_09_insufficient_stock_rejected(client):
    rice = _get_product(client, "chawal")
    d = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [{"product_id": rice["id"], "quantity": 100, "unit": "kg"}],
                "payment_amount_paise": 600000,
                "payment_method": "cash",
            },
        },
    ).json()
    assert d["confirmation_status"] == "blocked"
    assert any(f["code"] == "INSUFFICIENT_STOCK" for f in d["validation_findings"])


def test_10_11_invalid_quantity_and_unsupported_unit(client):
    rice = _get_product(client, "chawal")
    d1 = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [{"product_id": rice["id"], "quantity": -2, "unit": "kg"}],
                "payment_amount_paise": 0,
            },
        },
    ).json()
    assert any(f["code"] == "INVALID_QUANTITY" for f in d1["validation_findings"])

    d2 = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [{"product_id": rice["id"], "quantity": 1, "unit": "litre"}],
                "payment_amount_paise": 0,
            },
        },
    ).json()
    assert any(f["code"] == "UNSUPPORTED_UNIT" for f in d2["validation_findings"])


def test_12_payment_exceeding_total_rejected(client):
    rice = _get_product(client, "chawal")
    d = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [{"product_id": rice["id"], "quantity": 1, "unit": "kg"}],
                "payment_amount_paise": 7000,
                "payment_method": "cash",
            },
        },
    ).json()
    assert d["confirmation_status"] == "blocked"
    assert any(f["code"] == "PAYMENT_EXCEEDS_TOTAL" for f in d["validation_findings"])


def test_13_14_server_price_and_fractional_rounding(client):
    # Sugar is 4500 paise per 1000g -> 333g = 333 * 4500 / 1000 = 1498.5 -> ROUND_HALF_UP = 1499
    sugar = _get_product(client, "sugar")
    d = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [{"product_id": sugar["id"], "quantity": 333, "unit": "gram"}],
                "payment_amount_paise": 1499,
                "payment_method": "cash",
            },
        },
    ).json()
    assert d["calculated_preview"]["sale_total_paise"] == 1499


def test_15_16_17_ambiguous_unknown_and_missing_method(client):
    d = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [
                    {"product_query": "tel", "quantity": 1, "unit": "litre"},
                    {"product_query": "nonexistent_xyz", "quantity": 1, "unit": "kg"},
                ],
                "payment_amount_paise": 10000,
            },
        },
    ).json()
    codes = {f["code"] for f in d["validation_findings"]}
    assert "AMBIGUOUS_PRODUCT" in codes
    assert "UNKNOWN_PRODUCT" in codes
    assert "MISSING_PAYMENT_METHOD" in codes


def test_18_19_20_21_draft_lifecycle(client):
    rice = _get_product(client, "chawal")
    d = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [{"product_id": rice["id"], "quantity": 1, "unit": "kg"}],
                "payment_amount_paise": 6000,
                "payment_method": "cash",
            },
        },
    ).json()
    assert client.get(f"/api/v1/products/{rice['id']}").json()["current_stock_base"] == 50000

    # Update increments version
    d2 = client.patch(
        f"/api/v1/drafts/{d['id']}",
        json={
            "payload": {
                "items": [{"product_id": rice["id"], "quantity": 2, "unit": "kg"}],
                "payment_amount_paise": 12000,
                "payment_method": "cash",
            }
        },
    ).json()
    assert d2["draft_version"] == 2

    # Stale version rejected
    stale = client.post(
        f"/api/v1/drafts/{d['id']}/confirm",
        headers={"Idempotency-Key": "stale-1"},
        json={"expected_draft_version": 1, "confirmed": True},
    )
    assert stale.status_code == 409
    assert stale.json()["error_code"] == "STALE_DRAFT_VERSION"

    # Cancel draft
    cancelled = client.post(f"/api/v1/drafts/{d['id']}/cancel").json()
    assert cancelled["confirmation_status"] == "cancelled"


def test_22_expired_draft_rejected(client, db_session_factory):
    rice = _get_product(client, "chawal")
    d = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [{"product_id": rice["id"], "quantity": 1, "unit": "kg"}],
                "payment_amount_paise": 6000,
                "payment_method": "cash",
            },
        },
    ).json()
    with db_session_factory() as db:
        draft_row = db.get(TransactionDraft, d["id"])
        draft_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()

    res = client.post(
        f"/api/v1/drafts/{d['id']}/confirm",
        headers={"Idempotency-Key": "exp-1"},
        json={"expected_draft_version": 1, "confirmed": True},
    )
    assert res.status_code == 409
    assert res.json()["error_code"] == "DRAFT_EXPIRED"


def test_23_24_25_idempotency_and_duplicate_confirmation(client):
    rice = _get_product(client, "chawal")
    d = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [{"product_id": rice["id"], "quantity": 1, "unit": "kg"}],
                "payment_amount_paise": 6000,
                "payment_method": "cash",
            },
        },
    ).json()

    r1 = client.post(
        f"/api/v1/drafts/{d['id']}/confirm",
        headers={"Idempotency-Key": "idem-same"},
        json={"expected_draft_version": 1, "confirmed": True},
    )
    assert r1.status_code == 200

    # Same key, same payload -> returns original response
    r2 = client.post(
        f"/api/v1/drafts/{d['id']}/confirm",
        headers={"Idempotency-Key": "idem-same"},
        json={"expected_draft_version": 1, "confirmed": True},
    )
    assert r2.status_code == 200
    assert r2.json() == r1.json()

    # Same key, different payload -> 409 conflict
    r3 = client.post(
        f"/api/v1/drafts/{d['id']}/confirm",
        headers={"Idempotency-Key": "idem-same"},
        json={"expected_draft_version": 99, "confirmed": True},
    )
    assert r3.status_code == 409
    assert r3.json()["error_code"] == "IDEMPOTENCY_CONFLICT"

    # Different key on already committed draft -> 409
    r4 = client.post(
        f"/api/v1/drafts/{d['id']}/confirm",
        headers={"Idempotency-Key": "idem-diff"},
        json={"expected_draft_version": 1, "confirmed": True},
    )
    assert r4.status_code == 409
    assert r4.json()["error_code"] == "DRAFT_ALREADY_COMMITTED"


def test_26_27_concurrent_confirmation_and_stock_contention(client):
    tea = _get_product(client, "tea")  # 5000g in stock
    d1 = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [{"product_id": tea["id"], "quantity": 4, "unit": "kg"}],
                "payment_amount_paise": 192000,
                "payment_method": "cash",
            },
        },
    ).json()
    d2 = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [{"product_id": tea["id"], "quantity": 4, "unit": "kg"}],
                "payment_amount_paise": 192000,
                "payment_method": "cash",
            },
        },
    ).json()

    def confirm(draft_id, key):
        return client.post(
            f"/api/v1/drafts/{draft_id}/confirm",
            headers={"Idempotency-Key": key},
            json={
                "expected_draft_version": 1,
                "confirmed": True,
                "acknowledged_warning_codes": ["UNUSUALLY_LARGE_QUANTITY"],
            },
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(confirm, d1["id"], "conc-1")
        f2 = pool.submit(confirm, d2["id"], "conc-2")
        res1, res2 = f1.result(), f2.result()

    statuses = sorted([res1.status_code, res2.status_code])
    assert statuses == [200, 422] or statuses == [200, 409]
    assert client.get(f"/api/v1/products/{tea['id']}").json()["current_stock_base"] == 1000


def test_26b_concurrent_same_draft_confirmation(client):
    rice = _get_product(client, "chawal")
    d = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [{"product_id": rice["id"], "quantity": 1, "unit": "kg"}],
                "payment_amount_paise": 6000,
                "payment_method": "cash",
            },
        },
    ).json()

    def confirm_same(key):
        return client.post(
            f"/api/v1/drafts/{d['id']}/confirm",
            headers={"Idempotency-Key": key},
            json={"expected_draft_version": 1, "confirmed": True},
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(confirm_same, "same-draft-1")
        f2 = pool.submit(confirm_same, "same-draft-2")
        r1, r2 = f1.result(), f2.result()

    assert sorted([r1.status_code, r2.status_code]) == [200, 409]
    assert len(client.get("/api/v1/sales").json()) == 1
    assert client.get(f"/api/v1/products/{rice['id']}").json()["current_stock_base"] == 49000


def test_28_29_duplicate_warning_and_acknowledgment(client):
    ramesh = _get_customer(client, "Ramesh")
    rice = _get_product(client, "chawal")
    payload = {
        "customer_id": ramesh["id"],
        "items": [{"product_id": rice["id"], "quantity": 1, "unit": "kg"}],
        "payment_amount_paise": 6000,
        "payment_method": "cash",
    }
    d1 = client.post("/api/v1/drafts", json={"operation_type": "sale", "payload": payload}).json()
    client.post(
        f"/api/v1/drafts/{d1['id']}/confirm",
        headers={"Idempotency-Key": "dup-1"},
        json={"expected_draft_version": 1, "confirmed": True},
    )

    d2 = client.post("/api/v1/drafts", json={"operation_type": "sale", "payload": payload}).json()
    assert d2["guardian_status"] == "Duplicate suspected"

    # Without acknowledgment -> 422
    no_ack = client.post(
        f"/api/v1/drafts/{d2['id']}/confirm",
        headers={"Idempotency-Key": "dup-2"},
        json={"expected_draft_version": 1, "confirmed": True},
    )
    assert no_ack.status_code == 422

    # With acknowledgment -> 200
    with_ack = client.post(
        f"/api/v1/drafts/{d2['id']}/confirm",
        headers={"Idempotency-Key": "dup-2"},
        json={
            "expected_draft_version": 1,
            "confirmed": True,
            "acknowledged_warning_codes": ["POSSIBLE_DUPLICATE_TRANSACTION"],
        },
    )
    assert with_ack.status_code == 200


def test_30_31_32_33_34_correction_and_repayment(client):
    ramesh = _get_customer(client, "Ramesh")
    rice = _get_product(client, "chawal")
    d = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "customer_id": ramesh["id"],
                "items": [{"product_id": rice["id"], "quantity": 2, "unit": "kg"}],
                "payment_amount_paise": 5000,
                "payment_method": "cash",
            },
        },
    ).json()
    sale_id = client.post(
        f"/api/v1/drafts/{d['id']}/confirm",
        headers={"Idempotency-Key": "corr-sale"},
        json={"expected_draft_version": 1, "confirmed": True},
    ).json()["sale_id"]

    # Invalid correction (> total)
    bad_corr = client.post(
        f"/api/v1/sales/{sale_id}/correction-drafts",
        params={"new_payment_amount_paise": 99999, "payment_method": "cash"},
    ).json()
    assert bad_corr["confirmation_status"] == "blocked"

    # Valid correction (5000 -> 8000)
    good_corr = client.post(
        f"/api/v1/sales/{sale_id}/correction-drafts",
        params={"new_payment_amount_paise": 8000, "payment_method": "cash"},
    ).json()
    client.post(
        f"/api/v1/drafts/{good_corr['id']}/confirm",
        headers={"Idempotency-Key": "corr-confirm"},
        json={"expected_draft_version": 1, "confirmed": True},
    )
    assert client.get(f"/api/v1/products/{rice['id']}").json()["current_stock_base"] == 48000
    assert client.get(f"/api/v1/customers/{ramesh['id']}").json()["outstanding_credit_paise"] == 4000

    # Excessive repayment (> 4000)
    bad_rep = client.post(
        f"/api/v1/customers/{ramesh['id']}/repayment-drafts",
        params={"amount_paise": 5000, "payment_method": "cash"},
    ).json()
    assert bad_rep["confirmation_status"] == "blocked"

    # Valid repayment (2000)
    good_rep = client.post(
        f"/api/v1/customers/{ramesh['id']}/repayment-drafts",
        params={"amount_paise": 2000, "payment_method": "cash"},
    ).json()
    client.post(
        f"/api/v1/drafts/{good_rep['id']}/confirm",
        headers={"Idempotency-Key": "rep-confirm"},
        json={"expected_draft_version": 1, "confirmed": True},
    )
    assert client.get(f"/api/v1/customers/{ramesh['id']}").json()["outstanding_credit_paise"] == 2000


def test_35_atomic_rollback_on_mid_transaction_failure(client, db_session_factory, monkeypatch):
    rice = _get_product(client, "chawal")
    d = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [{"product_id": rice["id"], "quantity": 1, "unit": "kg"}],
                "payment_amount_paise": 6000,
                "payment_method": "cash",
            },
        },
    ).json()

    def boom(*args, **kwargs):
        raise RuntimeError("Simulated mid-transaction crash")

    monkeypatch.setattr(transaction_engine, "_record_audit", boom)

    with pytest.raises(RuntimeError, match="Simulated mid-transaction crash"):
        client.post(
            f"/api/v1/drafts/{d['id']}/confirm",
            headers={"Idempotency-Key": "boom-1"},
            json={"expected_draft_version": 1, "confirmed": True},
        )

    # Verify complete rollback: stock unchanged, no sales, no payments
    assert client.get(f"/api/v1/products/{rice['id']}").json()["current_stock_base"] == 50000
    assert len(client.get("/api/v1/sales").json()) == 0


def test_36_37_38_39_40_reporting_audit_upi_and_price_snapshots(client, db_session_factory):
    rice = _get_product(client, "chawal")
    d1 = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "items": [{"product_id": rice["id"], "quantity": 1, "unit": "kg"}],
                "payment_amount_paise": 6000,
                "payment_method": "upi",
            },
        },
    ).json()
    sale_id = client.post(
        f"/api/v1/drafts/{d1['id']}/confirm",
        headers={"Idempotency-Key": "upi-1"},
        json={"expected_draft_version": 1, "confirmed": True},
    ).json()["sale_id"]

    sale = client.get(f"/api/v1/sales/{sale_id}").json()
    assert sale["payments"][0]["verification_status"] == "merchant_reported"
    assert len(client.get(f"/api/v1/sales/{sale_id}/audit").json()) == 1

    # Draft created before catalog price change (with customer so partial credit is valid)
    ramesh = _get_customer(client, "Ramesh")
    d2 = client.post(
        "/api/v1/drafts",
        json={
            "operation_type": "sale",
            "payload": {
                "customer_id": ramesh["id"],
                "items": [{"product_id": rice["id"], "quantity": 1, "unit": "kg"}],
                "payment_amount_paise": 6000,
                "payment_method": "cash",
            },
        },
    ).json()

    with db_session_factory() as db:
        prod = db.get(Product, rice["id"])
        prod.unit_price_paise = 6500
        db.commit()

    # Historical sale unchanged
    assert client.get(f"/api/v1/sales/{sale_id}").json()["total_amount_paise"] == 6000

    # Draft confirmation detects price change -> 409 PREVIEW_CHANGED
    res = client.post(
        f"/api/v1/drafts/{d2['id']}/confirm",
        headers={"Idempotency-Key": "price-chg-1"},
        json={"expected_draft_version": 1, "confirmed": True},
    )
    assert res.status_code == 409
    assert res.json()["error_code"] == "PREVIEW_CHANGED"

    daily = client.get("/api/v1/reports/daily").json()
    assert daily["gross_sales_paise"] == 6000
    assert daily["recorded_upi_collections_paise"] == 6000
    assert daily["sale_count"] == 1
