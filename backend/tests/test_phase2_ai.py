from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from app.api.voice import get_llm_provider
from app.database import get_db
from app.main import create_app
from app.schemas.ai import ExtractedItem, LLMExtractionResult
from app.services.ai.extraction_service import extract_hybrid
from app.services.ai.llm_provider import LLMProviderError
from app.services.ai.mock_provider import MockLLMProvider
from app.services.ai.speech_service import speech_service
from scripts.seed_demo import seed_demo_data


def _make_client_with_mock(db_session_factory, mock_provider):
    with db_session_factory() as session:
        seed_demo_data(session)

    app = create_app()

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_llm_provider] = lambda: mock_provider
    return TestClient(app)


def test_p2_01_to_07_extraction_and_schema_validation():
    # English, Hindi, Hinglish, multiple products, partial cash, full credit, missing method
    def handler(transcript, _):
        if "Priya" in transcript:
            return LLMExtractionResult(
                intent="SALE",
                customer_name="Priya",
                items=[ExtractedItem(spoken_product_name="rice", quantity=2, unit="kg")],
                payment_amount_rupees=120,
                payment_method="cash",
                remaining_as_credit=False,
            )
        if "सुरेश" in transcript:
            return LLMExtractionResult(
                intent="SALE",
                customer_name="सुरेश",
                items=[
                    ExtractedItem(spoken_product_name="आटा", quantity=2, unit="kg"),
                    ExtractedItem(spoken_product_name="चीनी", quantity=1, unit="kg"),
                ],
                payment_amount_rupees=50,
                payment_method="cash",
                remaining_as_credit=True,
            )
        return LLMExtractionResult(
            intent="SALE",
            customer_name="Sharma ji",
            items=[ExtractedItem(spoken_product_name="chawal", quantity=5, unit="kg")],
            payment_amount_rupees=0,
            payment_method=None,
            remaining_as_credit=True,
        )

    provider = MockLLMProvider(handler=handler)
    r1 = extract_hybrid("Priya bought 2 kg rice and paid 120 rupees in cash.", provider)
    assert r1.extraction.intent == "SALE" and r1.extraction.payment_method == "cash"

    r2 = extract_hybrid("सुरेश को 2 किलो आटा और 1 किलो चीनी दी, 50 रुपये नकद लिए, बाकी उधार।", provider)
    assert len(r2.extraction.items) == 2 and r2.extraction.customer_name == "सुरेश"

    r3 = extract_hybrid("Sharma ji ko 5 kilo chawal udhaar diya.", provider)
    assert r3.extraction.remaining_as_credit is True and r3.extraction.payment_method is None


def test_p2_08_09_10_invalid_schema_and_disagreement():
    with pytest.raises(ValidationError):
        LLMExtractionResult.model_validate({"intent": "SALE", "payment_method": "bitcoin"})

    # Disagreement: deterministic says upi ("upi"), LLM says cash
    provider = MockLLMProvider(
        handler=lambda t, _: LLMExtractionResult(
            intent="SALE",
            customer_name="Ramesh",
            items=[ExtractedItem(spoken_product_name="chawal", quantity=1, unit="kg")],
            payment_amount_rupees=60,
            payment_method="cash",
        )
    )
    out = extract_hybrid("Ramesh ko 1 kg chawal diya, 60 rupaye upi se liye", provider)
    assert "payment_method" in out.disputed_fields
    assert out.extraction.payment_method is None


def test_p2_11_to_26_conversational_sale_clarification_and_confirmation(db_session_factory):
    def handler(transcript, _):
        if "chawal" in transcript and "tel" in transcript:
            return LLMExtractionResult(
                intent="SALE",
                customer_name="Ramesh",
                items=[
                    ExtractedItem(spoken_product_name="chawal", quantity=2, unit="kg"),
                    ExtractedItem(spoken_product_name="tel", quantity=1, unit="litre"),
                ],
                payment_amount_rupees=100,
                payment_method=None,
                remaining_as_credit=True,
            )
        return LLMExtractionResult(intent="CLARIFICATION_RESPONSE")

    with _make_client_with_mock(db_session_factory, MockLLMProvider(handler=handler)) as client:
        sess_id = client.post("/api/v1/conversations").json()["session_id"]

        # Generic confirmation before any draft -> does NOT commit
        g = client.post(f"/api/v1/conversations/{sess_id}/messages", json={"transcript": "Haan, confirm karo."}).json()
        assert g["conversation_state"] == "idle"

        # Turn 1: Ambiguous tel + missing payment method
        m1 = client.post(
            f"/api/v1/conversations/{sess_id}/messages",
            json={"transcript": "Ramesh ko 2 kilo chawal aur 1 litre tel diya, 100 rupaye liye, baaki udhaar."},
        ).json()
        assert m1["conversation_state"] == "clarifying"
        assert "Fortune" in m1["clarification_question"]

        # Turn 2: Resolve product -> Fortune
        m2 = client.post(f"/api/v1/conversations/{sess_id}/messages", json={"transcript": "Fortune"}).json()
        assert m2["conversation_state"] == "clarifying"
        assert "cash" in m2["clarification_question"].lower()

        # Turn 3: Resolve payment method -> Cash
        m3 = client.post(f"/api/v1/conversations/{sess_id}/messages", json={"transcript": "Cash"}).json()
        assert m3["conversation_state"] == "awaiting_confirmation"
        assert m3["structured_preview"]["sale_total_paise"] == 27000
        assert m3["structured_preview"]["credit_created_paise"] == 17000

        # No financial writes before confirmation
        assert len(client.get("/api/v1/sales").json()) == 0

        # Turn 4: Confirm
        m4 = client.post(
            f"/api/v1/conversations/{sess_id}/messages",
            json={"transcript": "Haan, confirm karo."},
        ).json()
        assert m4["conversation_state"] == "committed"
        assert len(client.get("/api/v1/sales").json()) == 1


def test_p2_27_to_37_correction_repayment_and_business_queries(db_session_factory):
    def handler(transcript, _):
        if "chawal" in transcript and "Fortune" in transcript:
            return LLMExtractionResult(
                intent="SALE",
                customer_name="Ramesh",
                items=[
                    ExtractedItem(spoken_product_name="chawal", quantity=2, unit="kg"),
                    ExtractedItem(spoken_product_name="Fortune tel", quantity=1, unit="litre"),
                ],
                payment_amount_rupees=100,
                payment_method="cash",
                remaining_as_credit=True,
            )
        if "150" in transcript:
            return LLMExtractionResult(
                intent="PAYMENT_CORRECTION",
                customer_name="Ramesh",
                payment_amount_rupees=150,
                payment_method="cash",
            )
        if "purane udhaar" in transcript:
            return LLMExtractionResult(
                intent="REPAYMENT",
                customer_name="Ramesh",
                payment_amount_rupees=50,
                payment_method="cash",
            )
        if "bikri" in transcript:
            return LLMExtractionResult(intent="BUSINESS_QUERY", query_type="DAILY_SALES")
        if "cash" in transcript:
            return LLMExtractionResult(intent="BUSINESS_QUERY", query_type="CASH_COLLECTIONS")
        if "udhaar baaki" in transcript:
            return LLMExtractionResult(intent="BUSINESS_QUERY", query_type="CUSTOMER_CREDIT", query_target="Ramesh")
        if "stock" in transcript:
            return LLMExtractionResult(intent="BUSINESS_QUERY", query_type="PRODUCT_STOCK", query_target="chawal")
        return LLMExtractionResult(intent="BUSINESS_QUERY", query_type="UNSUPPORTED")

    with _make_client_with_mock(db_session_factory, MockLLMProvider(handler=handler)) as client:
        s1 = client.post("/api/v1/conversations").json()["session_id"]
        client.post(
            f"/api/v1/conversations/{s1}/messages",
            json={"transcript": "Ramesh ko 2 kilo chawal aur 1 litre Fortune tel diya, 100 rupaye cash liye, baaki udhaar."},
        )
        client.post(f"/api/v1/conversations/{s1}/messages", json={"transcript": "Haan, confirm karo."})

        # Payment correction
        c1 = client.post(
            f"/api/v1/conversations/{s1}/messages",
            json={"transcript": "Ramesh ne 100 nahi, 150 rupaye diye the."},
        ).json()
        assert c1["conversation_state"] == "awaiting_confirmation"
        client.post(f"/api/v1/conversations/{s1}/messages", json={"transcript": "Haan, confirm karo."})

        # Repayment
        s2 = client.post("/api/v1/conversations").json()["session_id"]
        r1 = client.post(
            f"/api/v1/conversations/{s2}/messages",
            json={"transcript": "Ramesh ne purane udhaar ke 50 rupaye cash diye."},
        ).json()
        assert r1["conversation_state"] == "awaiting_confirmation"
        client.post(f"/api/v1/conversations/{s2}/messages", json={"transcript": "Haan, confirm karo."})

        # Business queries
        q1 = client.post(f"/api/v1/conversations/{s2}/messages", json={"transcript": "Aaj kitni bikri hui?"}).json()
        assert q1["query_result"]["gross_sales_paise"] == 27000

        q2 = client.post(f"/api/v1/conversations/{s2}/messages", json={"transcript": "Aaj cash kitna aaya?"}).json()
        assert q2["query_result"]["recorded_cash_collections_paise"] == 20000

        q3 = client.post(f"/api/v1/conversations/{s2}/messages", json={"transcript": "Ramesh ka kitna udhaar baaki hai?"}).json()
        assert q3["query_result"]["outstanding_credit_paise"] == 7000

        q4 = client.post(f"/api/v1/conversations/{s2}/messages", json={"transcript": "Chawal kitna stock mein hai?"}).json()
        assert q4["query_result"]["products"][0]["current_stock_base"] == 48000


def test_p2_38_to_45_resilience_and_graceful_degradation(db_session_factory, monkeypatch):
    # Ollama unavailable
    with _make_client_with_mock(db_session_factory, MockLLMProvider(available=False, model_available=False)) as client:
        st = client.get("/api/v1/ai/status").json()
        assert st["ollama_available"] is False
        assert "manual_structured_entry" in st["fallback_modes"]

        s = client.post("/api/v1/conversations").json()["session_id"]
        res = client.post(f"/api/v1/conversations/{s}/messages", json={"transcript": "Ramesh ko 2 kilo chawal diya"}).json()
        assert res["intent"] == "UNKNOWN"
        assert res["error_details"] is not None

        # Empty audio upload -> 400
        up = client.post("/api/v1/voice/transcribe", files={"file": ("empty.wav", b"", "audio/wav")})
        assert up.status_code == 400

        # Unsupported audio format -> 400
        up2 = client.post("/api/v1/voice/transcribe", files={"file": ("bad.txt", b"hello", "text/plain")})
        assert up2.status_code == 400

        # Whisper model not downloaded -> 503 actionable error
        monkeypatch.setattr(speech_service, "is_model_ready", lambda: False)
        up3 = client.post("/api/v1/voice/transcribe", files={"file": ("ok.wav", b"RIFF1234", "audio/wav")})
        assert up3.status_code == 503
        assert up3.json()["error_code"] == "WHISPER_MODEL_NOT_DOWNLOADED"

    # LLM timeout
    timeout_provider = MockLLMProvider(raise_error=LLMProviderError("LLM_TIMEOUT", "Timed out"))
    out = extract_hybrid("Ramesh ko chawal diya", timeout_provider)
    assert out.used_fallback is True
    assert "Timed out" in (out.ai_error or "")
