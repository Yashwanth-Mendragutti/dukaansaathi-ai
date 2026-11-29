"""
Executable end-to-end verification script for DukaanSaathi AI Phase 1.
Exercises Scenarios A through F against a fresh, isolated temporary SQLite database.
"""
import tempfile
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.database import Base, build_engine, get_db
from app.main import create_app
from scripts.seed_demo import seed_demo_data


def run_verification() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "demo_verify.db"
        engine = build_engine(f"sqlite:///{db_path.as_posix()}")
        Base.metadata.create_all(bind=engine)
        TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

        with TestingSessionLocal() as db:
            seed_demo_data(db)

        app = create_app()

        def override_get_db():
            db = TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        client = TestClient(app)

        # Health check
        r = client.get("/api/health")
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "ok"

        # Lookup Ramesh, Rice, Fortune oil
        ramesh = client.get("/api/v1/customers/search?q=Ramesh").json()[0]
        rice = client.get("/api/v1/products/search?q=chawal").json()[0]
        oils = client.get("/api/v1/products/search?q=tel").json()
        assert len(oils) == 2, f"Expected 2 oils for 'tel', got {len(oils)}"
        fortune_oil = next(o for o in oils if o["name"] == "Fortune oil")

        # Scenario A: Ambiguous product + missing payment method
        draft_a = client.post(
            "/api/v1/drafts",
            json={
                "operation_type": "sale",
                "payload": {
                    "customer_id": ramesh["id"],
                    "items": [
                        {"product_query": "chawal", "quantity": 2, "unit": "kg"},
                        {"product_query": "tel", "quantity": 1, "unit": "litre"},
                    ],
                    "payment_amount_paise": 10000,
                },
            },
        )
        assert draft_a.status_code == 201, draft_a.text
        da_json = draft_a.json()
        assert da_json["confirmation_status"] == "needs_clarification"
        codes = {f["code"] for f in da_json["validation_findings"]}
        assert "AMBIGUOUS_PRODUCT" in codes
        assert "MISSING_PAYMENT_METHOD" in codes

        # Scenario B: Resolve to Fortune oil + cash
        draft_b = client.patch(
            f"/api/v1/drafts/{da_json['id']}",
            json={
                "payload": {
                    "customer_id": ramesh["id"],
                    "items": [
                        {"product_id": rice["id"], "quantity": 2000, "unit": "gram"},
                        {"product_id": fortune_oil["id"], "quantity": 1000, "unit": "millilitre"},
                    ],
                    "payment_amount_paise": 10000,
                    "payment_method": "cash",
                }
            },
        )
        assert draft_b.status_code == 200, draft_b.text
        db_json = draft_b.json()
        assert db_json["confirmation_status"] == "ready"
        preview = db_json["calculated_preview"]
        assert preview["sale_total_paise"] == 27000
        assert preview["payment_amount_paise"] == 10000
        assert preview["credit_created_paise"] == 17000

        # Verify no financial side effects before confirmation
        assert client.get(f"/api/v1/products/{rice['id']}").json()["current_stock_base"] == 50000
        assert client.get(f"/api/v1/products/{fortune_oil['id']}").json()["current_stock_base"] == 20000
        assert client.get(f"/api/v1/customers/{ramesh['id']}").json()["outstanding_credit_paise"] == 0
        assert len(client.get("/api/v1/sales").json()) == 0

        # Scenario C: Explicit confirmation
        confirm_c = client.post(
            f"/api/v1/drafts/{da_json['id']}/confirm",
            headers={"Idempotency-Key": "demo-sale-1"},
            json={"expected_draft_version": db_json["draft_version"], "confirmed": True},
        )
        assert confirm_c.status_code == 200, confirm_c.text
        sale_id = confirm_c.json()["sale_id"]

        assert client.get(f"/api/v1/products/{rice['id']}").json()["current_stock_base"] == 48000
        assert client.get(f"/api/v1/products/{fortune_oil['id']}").json()["current_stock_base"] == 19000
        assert client.get(f"/api/v1/customers/{ramesh['id']}").json()["outstanding_credit_paise"] == 17000

        # Scenario D: Duplicate confirmation retry with same Idempotency-Key
        confirm_d = client.post(
            f"/api/v1/drafts/{da_json['id']}/confirm",
            headers={"Idempotency-Key": "demo-sale-1"},
            json={"expected_draft_version": db_json["draft_version"], "confirmed": True},
        )
        assert confirm_d.status_code == 200, confirm_d.text
        assert confirm_d.json() == confirm_c.json()
        assert len(client.get("/api/v1/sales").json()) == 1

        # Scenario E: Payment correction (10000 -> 15000 paise)
        corr_draft = client.post(
            f"/api/v1/sales/{sale_id}/correction-drafts",
            params={"new_payment_amount_paise": 15000, "payment_method": "cash", "reason": "Ramesh ne 150 diye the"},
        )
        assert corr_draft.status_code == 201, corr_draft.text
        cd_json = corr_draft.json()
        assert cd_json["confirmation_status"] == "ready"

        # Before confirmation, credit still 17000
        assert client.get(f"/api/v1/customers/{ramesh['id']}").json()["outstanding_credit_paise"] == 17000

        corr_confirm = client.post(
            f"/api/v1/drafts/{cd_json['id']}/confirm",
            headers={"Idempotency-Key": "demo-corr-1"},
            json={"expected_draft_version": cd_json["draft_version"], "confirmed": True},
        )
        assert corr_confirm.status_code == 200, corr_confirm.text

        sale_after = client.get(f"/api/v1/sales/{sale_id}").json()
        assert sale_after["total_amount_paise"] == 27000
        assert sale_after["effective_paid_paise"] == 15000
        assert client.get(f"/api/v1/customers/{ramesh['id']}").json()["outstanding_credit_paise"] == 12000
        assert client.get(f"/api/v1/products/{rice['id']}").json()["current_stock_base"] == 48000
        assert client.get(f"/api/v1/products/{fortune_oil['id']}").json()["current_stock_base"] == 19000

        # Scenario F: Credit repayment (5000 paise cash)
        rep_draft = client.post(
            f"/api/v1/customers/{ramesh['id']}/repayment-drafts",
            params={"amount_paise": 5000, "payment_method": "cash"},
        )
        assert rep_draft.status_code == 201, rep_draft.text
        rd_json = rep_draft.json()
        rep_confirm = client.post(
            f"/api/v1/drafts/{rd_json['id']}/confirm",
            headers={"Idempotency-Key": "demo-rep-1"},
            json={"expected_draft_version": rd_json["draft_version"], "confirmed": True},
        )
        assert rep_confirm.status_code == 200, rep_confirm.text

        assert client.get(f"/api/v1/customers/{ramesh['id']}").json()["outstanding_credit_paise"] == 7000
        daily = client.get("/api/v1/reports/daily").json()
        assert daily["gross_sales_paise"] == 27000
        assert daily["recorded_cash_collections_paise"] == 20000
        assert daily["sale_count"] == 1

        engine.dispose()
        print("ALL MANDATORY DEMO SCENARIOS (A-F) VERIFIED SUCCESSFULLY!")
        print(f"Final Ground Truth: Gross Sales={daily['gross_sales_paise']}p, Cash={daily['recorded_cash_collections_paise']}p, Ramesh Credit=7000p, Sale Count={daily['sale_count']}")


if __name__ == "__main__":
    run_verification()
