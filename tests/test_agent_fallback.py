from app.agent import (
    extract_order_id,
    is_policy_question,
    keyword_reply,
    reason_from_message,
)


def test_fallback_recognizes_faulty_as_defect():
    assert reason_from_message("ORD-9003 is faulty") == "defective item"


def test_fallback_recognizes_not_working_as_defect():
    assert reason_from_message("The product does not work") == "defective item"


def test_fallback_preserves_change_of_mind_reason():
    assert reason_from_message("I changed my mind") == "change of mind"


def test_fallback_preserves_previous_reason_for_order_only_turn():
    assert reason_from_message("ORD-9003", "defective item") == "defective item"


def test_order_ids_accept_space_and_hyphen():
    assert extract_order_id("ORD 9001") == "ORD-9001"
    assert extract_order_id("ord-9002") == "ORD-9002"
    assert extract_order_id("please check ORD9003") == "ORD-9003"


def test_general_faulty_product_question_is_policy_intent():
    assert is_policy_question(
        "If a customer receives a faulty product, can they get money back after the normal return period?"
    )


def test_policy_question_does_not_reuse_previous_order(monkeypatch):
    state = {
        "current_order": "ORD-9003",
        "reason": "change of mind",
        "pending_action": None,
    }
    monkeypatch.setattr(
        "app.agent.search_policy",
        lambda query: [
            {
                "id": "WR §2 Remedy",
                "text": "A defective product may qualify for warranty repair or replacement.",
                "score": 0.02,
            }
        ],
    )
    monkeypatch.setattr(
        "app.agent.lookup_order",
        lambda order_id: (_ for _ in ()).throw(
            AssertionError("Policy question must not look up the previous order")
        ),
    )

    result = keyword_reply(
        "If a customer receives a faulty product, can they get money back after the normal return period?",
        "test-session",
        state,
    )

    assert "WR §2 Remedy" in result["reply"]
    assert "general policy information" in result["reply"]
    assert result["citations"] == ["WR §2 Remedy"]
    assert result["fallback"] is True
