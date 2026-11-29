import pytest

from tests.test_spoken_confirmation import _provider, _ready_sale_session
from tests.test_phase2_ai import _make_client_with_mock


@pytest.mark.parametrize(
    "phrase",
    [
        "Yes, confirm it.",
        "हा, कनफोम करो।",
        "हाँ, कन्फर्म कर दो।",
        "पुष्टि करें।",
        "Yes, please confirm.",
    ],
)
def test_multilingual_confirmations_commit_once(db_session_factory, phrase):
    with _make_client_with_mock(db_session_factory, _provider()) as client:
        sid = _ready_sale_session(client)
        res = client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": phrase}).json()
        assert res["conversation_state"] == "committed"
        assert len(client.get("/api/v1/sales").json()) == 1


@pytest.mark.parametrize(
    "blocked",
    [
        "अभी कन्फर्म मत करो।",
        "नहीं, कन्फर्म मत करो।",
        "Don't confirm it.",
        "Do not confirm.",
        "Maybe confirm it.",
        "Confirm it if the amount is correct.",
    ],
)
def test_negative_and_conditional_confirmations_never_commit(db_session_factory, blocked):
    with _make_client_with_mock(db_session_factory, _provider()) as client:
        sid = _ready_sale_session(client)
        res = client.post(f"/api/v1/conversations/{sid}/messages", json={"transcript": blocked}).json()
        assert res["conversation_state"] != "committed"
        assert len(client.get("/api/v1/sales").json()) == 0
