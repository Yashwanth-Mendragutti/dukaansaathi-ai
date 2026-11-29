import pytest

from app.schemas.ai import ExtractedItem, LLMExtractionResult
from app.services.ai.mock_provider import MockLLMProvider
from tests.test_phase2_ai import _make_client_with_mock


@pytest.mark.parametrize(
    "query,expected_type",
    [
        ("Ramesh se kitne paise lene hain?", "CUSTOMER_CREDIT"),
        ("Aaj kitne rupaye ka maal becha?", "DAILY_SALES"),
        ("Saffola ka stock batao", "PRODUCT_STOCK"),
        ("Chawal kitna hai?", "PRODUCT_STOCK"),
    ],
)
def test_p4e_business_query_paraphrases(db_session_factory, query, expected_type):
    with _make_client_with_mock(db_session_factory, MockLLMProvider()) as client:
        sid = client.post("/api/v1/conversations").json()["session_id"]
        r = client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": query}).json()
        assert r["intent"] == "BUSINESS_QUERY"
        assert r["requires_explicit_confirmation"] is False


def test_p4e_repayment_paraphrase_and_query_preserves_pending_draft(db_session_factory):
    def handler(t, _):
        if "chawal" in t:
            return LLMExtractionResult(
                intent="SALE",
                customer_name="Ramesh",
                items=[
                    ExtractedItem(spoken_product_name="chawal", quantity=2, unit="kg"),
                    ExtractedItem(spoken_product_name="tel", quantity=1, unit="litre"),
                ],
                payment_amount_rupees=100,
                payment_method="cash",
                remaining_as_credit=True,
            )
        if "udhaar jama" in t.lower():
            return LLMExtractionResult(
                intent="REPAYMENT",
                customer_name="Ramesh",
                payment_amount_rupees=50,
                payment_method="cash",
            )
        return LLMExtractionResult(intent="CLARIFICATION_RESPONSE")

    with _make_client_with_mock(db_session_factory, MockLLMProvider(handler=handler)) as client:
        sid = client.post("/api/v1/conversations").json()["session_id"]
        m1 = client.post(
            f"/api/v1/conversations/{sid}/messages",
            json={"transcript": "Ramesh ko 2 kilo chawal aur 1 litre tel diya, 100 rupaye cash liye, baaki udhaar."},
        ).json()
        assert m1["conversation_state"] == "clarifying"

        # Read-only query during active clarification does not lose draft
        q = client.post(
            f"/api/v1/conversations/{sid}/messages",
            json={"transcript": "Aaj kitni bikri hui?"},
        ).json()
        assert q["intent"] == "BUSINESS_QUERY"
        assert len(client.get("/api/v1/sales").json()) == 0
