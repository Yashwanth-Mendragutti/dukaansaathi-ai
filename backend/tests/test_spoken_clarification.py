import pytest

from app.schemas.ai import ExtractedItem, LLMExtractionResult
from app.services.ai.mock_provider import MockLLMProvider
from tests.test_phase2_ai import _make_client_with_mock


def _sale_provider():
    def handler(t, _):
        if "chawal" in t.lower() and "tel" in t.lower():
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

    return MockLLMProvider(handler=handler)


def test_spoken_fortune_wala_and_nakad_mein_e2e(db_session_factory):
    with _make_client_with_mock(db_session_factory, _sale_provider()) as client:
        sid = client.post("/api/v1/conversations").json()["session_id"]

        m1 = client.post(
            f"/api/v1/conversations/{sid}/messages",
            json={"transcript": "Ramesh ko 2 kilo chawal aur 1 litre tel diya, 100 rupaye liye, baaki udhaar."},
        ).json()
        assert m1["conversation_state"] == "clarifying"
        assert "Fortune" in m1["clarification_question"]

        m2 = client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": "Fortune wala."}).json()
        assert m2["conversation_state"] == "clarifying"
        assert "cash" in m2["clarification_question"].lower()

        m3 = client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": "Nakad mein."}).json()
        assert m3["conversation_state"] == "awaiting_confirmation"
        assert m3["structured_preview"]["sale_total_paise"] == 27000
        assert m3["structured_preview"]["payment_method"] == "cash"
        assert len(client.get("/api/v1/sales").json()) == 0

        m4 = client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": "Haan, confirm karo."}).json()
        assert m4["conversation_state"] == "committed"

        daily = client.get("/api/v1/reports/daily").json()
        assert daily["gross_sales_paise"] == 27000
        assert daily["recorded_cash_collections_paise"] == 10000
        assert daily["sale_count"] == 1


@pytest.mark.parametrize(
    "product_answer,expected_total",
    [
        ("Saffola.", 30000),
        ("Saffola wala", 30000),
        ("Dusra wala", 30000),
        ("फॉर्च्यून", 27000),
        ("Pehla wala", 27000),
    ],
)
def test_spoken_product_clarification_variants(db_session_factory, product_answer, expected_total):
    with _make_client_with_mock(db_session_factory, _sale_provider()) as client:
        sid = client.post("/api/v1/conversations").json()["session_id"]
        client.post(
            f"/api/v1/conversations/{sid}/messages",
            json={"transcript": "Ramesh ko 2 kilo chawal aur 1 litre tel diya, 100 rupaye liye, baaki udhaar."},
        )
        m2 = client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": product_answer}).json()
        assert m2["conversation_state"] == "clarifying"
        assert "cash" in m2["clarification_question"].lower()

        m3 = client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": "UPI se"}).json()
        assert m3["conversation_state"] == "awaiting_confirmation"
        assert m3["structured_preview"]["sale_total_paise"] == expected_total
        assert m3["structured_preview"]["payment_method"] == "upi"
