import pytest

from app.schemas.ai import ExtractedItem, LLMExtractionResult
from app.services.ai.mock_provider import MockLLMProvider
from tests.test_phase2_ai import _make_client_with_mock


def _ready_sale_session(client):
    sid = client.post("/api/v1/conversations").json()["session_id"]
    r = client.post(
        f"/api/v1/conversations/{sid}/messages",
        json={"transcript": "Ramesh ko 2 kilo chawal aur 1 litre Fortune tel diya, 100 rupaye cash liye, baaki udhaar."},
    ).json()
    assert r["conversation_state"] == "awaiting_confirmation"
    return sid


def _provider():
    def handler(t, _):
        if "chawal" in t.lower():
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
        return LLMExtractionResult(intent="UNKNOWN")

    return MockLLMProvider(handler=handler)


@pytest.mark.parametrize("phrase", ["Konfirm karo.", "Confirm it", "Haan, confirm karo.", "हाँ, कन्फर्म करो"])
def test_valid_spoken_confirmations_commit_once(db_session_factory, phrase):
    with _make_client_with_mock(db_session_factory, _provider()) as client:
        sid = _ready_sale_session(client)
        res = client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": phrase}).json()
        assert res["conversation_state"] == "committed"
        assert len(client.get("/api/v1/sales").json()) == 1


@pytest.mark.parametrize(
    "uncertain",
    ["Huh? Confirm it.", "हा, कन फिम करो!", "Should I confirm?", "Confirm karna hai kya?", "Don't confirm", "Abhi ruk jao"],
)
def test_uncertain_or_negative_confirmations_preserve_draft(db_session_factory, uncertain):
    with _make_client_with_mock(db_session_factory, _provider()) as client:
        sid = _ready_sale_session(client)
        res = client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": uncertain}).json()
        assert res["conversation_state"] == "awaiting_confirmation"
        assert res["requires_explicit_confirmation"] is True
        assert res["structured_preview"]["sale_total_paise"] == 27000
        assert len(client.get("/api/v1/sales").json()) == 0
