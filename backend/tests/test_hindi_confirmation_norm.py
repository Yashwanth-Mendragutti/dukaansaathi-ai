import pytest

from tests.test_spoken_confirmation import _provider, _ready_sale_session
from tests.test_phase2_ai import _make_client_with_mock


@pytest.mark.parametrize(
    "phrase",
    [
        "हाँ, कनफाम करो।",
        "हँ, कनफर्म करो।",
        "हाँ, कन्फर्म कर दीजिए।",
        "Han konfirm kar do",
        "हाँ, कन्फ़र्म करें।",
        "हा, कनफर्म कर्दो.",
        "हां, कनफर्म करदो.",
    ],
)
def test_hindi_asr_confirmation_variants_commit(db_session_factory, phrase):
    with _make_client_with_mock(db_session_factory, _provider()) as client:
        sid = _ready_sale_session(client)
        res = client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": phrase}).json()
        assert res["conversation_state"] == "committed"
        assert len(client.get("/api/v1/sales").json()) == 1


@pytest.mark.parametrize(
    "rejected",
    [
        "कन्फर्म मत करो।",
        "हाँ, अभी कन्फर्म मत करो।",
        "नहीं, कन्फर्म नहीं करना।",
        "क्या कन्फर्म करूँ?",
        "If everything is correct, confirm it.",
        "Confirm nahi karo.",
        "Ramesh ko confirm karo",
        "हां, कनफर्म मत करदो।",
        "क्या कनफर्म करदो?",
        "कनफर्म नहीं करना।",
        "Please.",
        "करदो।",
        "The transaction.",
    ],
)
def test_negative_conditional_and_unrelated_confirm_rejected(db_session_factory, rejected):
    with _make_client_with_mock(db_session_factory, _provider()) as client:
        sid = _ready_sale_session(client)
        res = client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": rejected}).json()
        assert res["conversation_state"] != "committed"
        assert len(client.get("/api/v1/sales").json()) == 0
