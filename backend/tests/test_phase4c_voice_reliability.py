import pytest

from app.schemas.ai import ExtractedItem, LLMExtractionResult
from app.services.ai.deterministic_parser import parse_deterministic_signals
from app.services.ai.extraction_service import extract_hybrid
from app.services.ai.mock_provider import MockLLMProvider
from app.services.ai.transcript_normalizer import normalize_transcript
from tests.test_phase2_ai import _make_client_with_mock


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Ramesh, Ka, Kitna, Udhaar, Baaki Hai.", "ramesh ka kitna udhaar baaki hai"),
        ("RAMESH KA KITNA UDHAAR BAAKI HAI", "ramesh ka kitna udhaar baaki hai"),
        ("Ramesh ka kitna udhaar baaki hai?", "ramesh ka kitna udhaar baaki hai"),
        ("Ramesh ka kit na Udhaar baqui hai.", "ramesh ka kitna udhaar baaki hai"),
        ("Ramesh, 150 Rupees, Diye Te.", "ramesh 150 rupees diye the"),
        ("2.5 kilo chawal, 100.50 rupaye.", "2.5 kg chawal 100.50 rupaye"),
    ],
)
def test_p4c_normalization_variants(raw, expected):
    assert normalize_transcript(raw) == expected


@pytest.mark.parametrize(
    "utterance",
    [
        "Ramesh, Ka, Kitna, Udhaar, Baaki Hai.",
        "Ramesh ka kitna udhaar baaki hai?",
        "RAMESH KA KITNA UDHAAR BAAKI HAI",
        "Ramesh, Kitna, Udhaar, Baaki, Hai.",
        "Ramesh ka kit na Udhaar baqui hai.",
        "Ramesh, Kak, Kikna, Udhaar, Bakiai.",
        "Cash kitna hai?",
        "Chawal stock mein hai?",
        "Confirm mat karo.",
        "Nahi, abhi save mat karo.",
    ],
)
def test_p4c_non_confirmation_utterances_never_confirm(utterance):
    det = parse_deterministic_signals(utterance)
    assert det.is_confirmation is False


def test_p4c_voice_vs_text_equivalence_and_failed_transcripts(db_session_factory):
    # Even if LLM would wrongly return CONFIRMATION or SALE, deterministic routing handles queries
    bad_llm = MockLLMProvider(handler=lambda t, _: LLMExtractionResult(intent="CONFIRMATION"))
    with _make_client_with_mock(db_session_factory, bad_llm) as client:
        sid = client.post("/api/v1/conversations").json()["session_id"]

        for q in [
            "Ramesh, Ka, Kitna, Udhaar, Baaki Hai.",
            "Ramesh ka kitna udhaar baaki hai?",
            "RAMESH KA KITNA UDHAAR BAAKI HAI",
            "Ramesh ka kit na Udhaar baqui hai.",
            "Ramesh, Kak, Kikna, Udhaar, Bakiai.",
        ]:
            r = client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": q}).json()
            assert r["intent"] == "BUSINESS_QUERY"
            assert r["query_result"]["outstanding_credit_paise"] == 0
            assert r["requires_explicit_confirmation"] is False

        # Purchase query -> unsupported purchase clarification
        pq = client.post(
            f"/api/v1/conversations/{sid}/messages",
            json={"transcript": "Today, how much did you buy?"},
        ).json()
        assert pq["intent"] == "BUSINESS_QUERY"
        assert pq["query_result"]["error"] == "UNSUPPORTED_PURCHASE_QUERY"


def test_p4c_incomplete_payment_statement_recovery(db_session_factory):
    def handler(t, _):
        if "chawal" in t:
            return LLMExtractionResult(
                intent="SALE",
                customer_name="Ramesh",
                items=[ExtractedItem(spoken_product_name="chawal", quantity=2, unit="kg")],
                payment_amount_rupees=100,
                payment_method="cash",
                remaining_as_credit=True,
            )
        return LLMExtractionResult(
            intent="SALE",
            customer_name="Ramesh",
            items=[],
            payment_amount_rupees=110,
        )

    with _make_client_with_mock(db_session_factory, MockLLMProvider(handler=handler)) as client:
        sid = client.post("/api/v1/conversations").json()["session_id"]
        client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": "Ramesh ko 2 kg chawal diya 100 cash"})
        client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": "Haan, confirm karo."})

        # Incomplete payment statement: "Ramesh, 110 Rupees, Diye Te."
        inc = client.post(
            f"/api/v1/conversations/{sid}/messages",
            json={"transcript": "Ramesh, 110 Rupees, Diye Te."},
        ).json()
        assert inc["conversation_state"] == "clarifying"
        assert "pichhli payment" in inc["clarification_question"]

        # Resolve as correction
        corr = client.post(
            f"/api/v1/conversations/{sid}/messages",
            json={"transcript": "Correction"},
        ).json()
        assert corr["intent"] == "PAYMENT_CORRECTION"
        assert corr["conversation_state"] == "awaiting_confirmation"
