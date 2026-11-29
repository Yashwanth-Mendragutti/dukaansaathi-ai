"""
Phase 2 End-to-End Conversational Lifecycle Verification using:
- Isolated temporary SQLite database with demo seed data
- Actual FastAPI conversational API
- Actual local Ollama (qwen2.5:3b) provider
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.voice import get_llm_provider
from app.database import Base, build_engine, get_db
from app.main import create_app
from app.services.ai.ollama_provider import OllamaProvider
from scripts.seed_demo import seed_demo_data


def main() -> None:
    provider = OllamaProvider()
    ok, model_ok = provider.health_check()
    if not (ok and model_ok):
        print("Ollama or qwen2.5:3b unavailable.")
        sys.exit(1)

    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "phase2_e2e.db"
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
        app.dependency_overrides[get_llm_provider] = lambda: provider

        with TestClient(app) as client:
            # Step A: Initial ambiguous sale request
            s1 = client.post("/api/v1/conversations").json()["session_id"]
            r_a = client.post(
                f"/api/v1/conversations/{s1}/messages",
                json={"transcript": "Ramesh ko 2 kilo chawal aur 1 litre tel diya, 100 rupaye liye, baaki udhaar."},
            ).json()
            print("Step A:", r_a["conversation_state"], "|", r_a.get("clarification_question"))
            assert r_a["conversation_state"] == "clarifying"
            assert len(client.get("/api/v1/sales").json()) == 0

            # Step B: Clarify product -> Fortune
            r_b = client.post(f"/api/v1/conversations/{s1}/messages", json={"transcript": "Fortune"}).json()
            print("Step B:", r_b["conversation_state"], "|", r_b.get("clarification_question"))
            assert r_b["conversation_state"] == "clarifying"

            # Step C: Clarify payment method -> Cash
            r_c = client.post(f"/api/v1/conversations/{s1}/messages", json={"transcript": "Cash"}).json()
            print("Step C:", r_c["conversation_state"], "| preview:", r_c.get("structured_preview"))
            assert r_c["conversation_state"] == "awaiting_confirmation"
            assert r_c["structured_preview"]["sale_total_paise"] == 27000
            assert r_c["structured_preview"]["payment_amount_paise"] == 10000
            assert r_c["structured_preview"]["credit_created_paise"] == 17000
            assert len(client.get("/api/v1/sales").json()) == 0

            # Step D: Explicit confirmation + retry
            r_d = client.post(f"/api/v1/conversations/{s1}/messages", json={"transcript": "Haan, confirm karo."}).json()
            print("Step D:", r_d["conversation_state"], "|", r_d.get("structured_preview"))
            assert r_d["conversation_state"] == "committed"
            assert len(client.get("/api/v1/sales").json()) == 1

            # Retry confirmation
            r_d2 = client.post(f"/api/v1/conversations/{s1}/messages", json={"transcript": "Haan, confirm karo."}).json()
            print("Step D Retry:", r_d2["conversation_state"], "|", r_d2["suggested_response_text"])
            assert len(client.get("/api/v1/sales").json()) == 1

            # Step E: Payment correction
            r_e = client.post(
                f"/api/v1/conversations/{s1}/messages",
                json={"transcript": "Ramesh ne 100 nahi, 150 rupaye diye the."},
            ).json()
            print("Step E:", r_e["intent"], r_e["conversation_state"], "|", r_e.get("structured_preview"))
            assert r_e["conversation_state"] == "awaiting_confirmation"
            r_e_conf = client.post(f"/api/v1/conversations/{s1}/messages", json={"transcript": "Haan, confirm karo."}).json()
            assert r_e_conf["conversation_state"] == "committed"

            # Step F: Repayment
            s2 = client.post("/api/v1/conversations").json()["session_id"]
            r_f = client.post(
                f"/api/v1/conversations/{s2}/messages",
                json={"transcript": "Ramesh ne purane udhaar ke 50 rupaye cash diye."},
            ).json()
            print("Step F:", r_f["intent"], r_f["conversation_state"], "|", r_f.get("structured_preview"))
            if r_f["conversation_state"] == "awaiting_confirmation":
                r_f_conf = client.post(f"/api/v1/conversations/{s2}/messages", json={"transcript": "Haan, confirm karo."}).json()
                assert r_f_conf["conversation_state"] == "committed"

            # Step G: Business queries
            for q in [
                "Aaj kitni bikri hui?",
                "Aaj cash kitna aaya?",
                "Ramesh ka kitna udhaar baaki hai?",
                "Chawal kitna stock mein hai?",
            ]:
                rq = client.post(f"/api/v1/conversations/{s2}/messages", json={"transcript": q}).json()
                print(f"Step G [{q}]:", rq["suggested_response_text"], "|", rq.get("query_result"))

            # Final persisted assertions
            daily = client.get("/api/v1/reports/daily").json()
            ramesh = client.get("/api/v1/customers/search?q=Ramesh").json()[0]
            rice = client.get("/api/v1/products/search?q=chawal").json()[0]
            fortune = next(p for p in client.get("/api/v1/products/search?q=tel").json() if p["name"] == "Fortune oil")

            print("\nFINAL PERSISTED STATE:")
            print(f"Gross Sales: {daily['gross_sales_paise']}p, Cash: {daily['recorded_cash_collections_paise']}p, Sale Count: {daily['sale_count']}")
            print(f"Ramesh Credit: {ramesh['outstanding_credit_paise']}p, Rice: {rice['current_stock_base']}g, Fortune: {fortune['current_stock_base']}ml")

            assert daily["gross_sales_paise"] == 27000
            assert daily["recorded_cash_collections_paise"] == 20000
            assert daily["sale_count"] == 1
            assert ramesh["outstanding_credit_paise"] == 7000
            assert rice["current_stock_base"] == 48000
            assert fortune["current_stock_base"] == 19000
            print("ALL REAL-MODEL E2E ASSERTIONS PASSED!")

        engine.dispose()


if __name__ == "__main__":
    main()
