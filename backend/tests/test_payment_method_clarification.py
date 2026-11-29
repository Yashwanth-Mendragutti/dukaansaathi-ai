import pytest

from app.schemas.ai import ExtractedItem, LLMExtractionResult
from app.services.ai.mock_provider import MockLLMProvider
from tests.test_phase2_ai import _make_client_with_mock


def test_llm_cannot_invent_cash_when_transcript_has_no_method(db_session_factory):
    # Even if LLM hallucinates payment_method="cash", transcript has no payment method
    hallucinating_llm = MockLLMProvider(
        handler=lambda t, _: LLMExtractionResult(
            intent="SALE",
            customer_name="Ramesh",
            items=[
                ExtractedItem(spoken_product_name="chawal", quantity=2, unit="kg"),
                ExtractedItem(spoken_product_name="Fortune oil", quantity=1, unit="litre"),
            ],
            payment_amount_rupees=100,
            payment_method="cash",
            remaining_as_credit=True,
        )
    )
    with _make_client_with_mock(db_session_factory, hallucinating_llm) as client:
        sid = client.post("/api/v1/conversations").json()["session_id"]
        m1 = client.post(
            f"/api/v1/conversations/{sid}/messages",
            json={"transcript": "Ramesh ko 2 kilo chawal aur 1 litre Fortune oil diya, 100 rupaye liye, baaki udhaar."},
        ).json()
        assert m1["conversation_state"] == "clarifying"
        assert "cash" in m1["clarification_question"].lower()
        assert m1["structured_preview"]["payment_amount_paise"] == 10000
        assert len(client.get("/api/v1/sales").json()) == 0

        # Premature confirmation must not commit
        prem = client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": "Haan, confirm karo."}).json()
        assert prem["conversation_state"] != "committed"
        assert len(client.get("/api/v1/sales").json()) == 0

        # Clarify with UPI
        m2 = client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": "PhonePe se."}).json()
        assert m2["conversation_state"] == "awaiting_confirmation"
        assert m2["structured_preview"]["payment_method"] == "upi"
        assert m2["structured_preview"]["sale_total_paise"] == 27000
        assert m2["structured_preview"]["payment_amount_paise"] == 10000


def test_full_credit_zero_payment_skips_payment_method_clarification(db_session_factory):
    credit_llm = MockLLMProvider(
        handler=lambda t, _: LLMExtractionResult(
            intent="SALE",
            customer_name="Suresh",
            items=[ExtractedItem(spoken_product_name="chawal", quantity=1, unit="kg")],
            payment_amount_rupees=0,
            payment_method=None,
            remaining_as_credit=True,
        )
    )
    with _make_client_with_mock(db_session_factory, credit_llm) as client:
        sid = client.post("/api/v1/conversations").json()["session_id"]
        m1 = client.post(
            f"/api/v1/conversations/{sid}/messages",
            json={"transcript": "Suresh ko 1 kilo chawal diya, sab udhaar."},
        ).json()
        assert m1["conversation_state"] == "awaiting_confirmation"
        assert m1["structured_preview"]["sale_total_paise"] == 6000
        assert m1["structured_preview"]["payment_amount_paise"] == 0
        assert m1["structured_preview"]["credit_created_paise"] == 6000
