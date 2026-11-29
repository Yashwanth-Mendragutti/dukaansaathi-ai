from app.schemas.ai import LLMExtractionResult
from app.services.ai.mock_provider import MockLLMProvider
from tests.test_phase2_ai import _make_client_with_mock


def test_p4d_malformed_stock_query_never_defaults_to_credit(db_session_factory):
    bad_llm = MockLLMProvider(handler=lambda t, _: LLMExtractionResult(intent="BUSINESS_QUERY", query_type="CUSTOMER_CREDIT"))
    with _make_client_with_mock(db_session_factory, bad_llm) as client:
        sid = client.post("/api/v1/conversations").json()["session_id"]
        r = client.post(
            f"/api/v1/conversations/{sid}/messages",
            json={"transcript": "Saffola, Oil, How many kids are there?"},
        ).json()
        assert r["intent"] == "BUSINESS_QUERY"
        assert r["query_result"]["error"] == "UNCERTAIN_STOCK_QUERY"
        assert "saffola" in r["suggested_response_text"].lower()
        assert "outstanding_customer_credit_paise" not in r["query_result"]


def test_p4d_stock_query_returns_merchant_friendly_units(db_session_factory):
    with _make_client_with_mock(db_session_factory, MockLLMProvider()) as client:
        sid = client.post("/api/v1/conversations").json()["session_id"]
        r = client.post(
            f"/api/v1/conversations/{sid}/messages",
            json={"transcript": "Chawal kitna stock mein hai?"},
        ).json()
        assert "50 kg" in r["suggested_response_text"]
        assert r["query_result"]["products"][0]["current_stock_base"] == 50000
        assert r["query_result"]["products"][0]["display_stock"] == "50 kg"
