from app.agent import reason_from_message


def test_fallback_recognizes_faulty_as_defect():
    assert reason_from_message("ORD-9003 is faulty") == "defective item"


def test_fallback_recognizes_not_working_as_defect():
    assert reason_from_message("The product does not work") == "defective item"


def test_fallback_preserves_change_of_mind_reason():
    assert reason_from_message("I changed my mind") == "change of mind"


def test_fallback_preserves_previous_reason_for_order_only_turn():
    assert reason_from_message("ORD-9003", "defective item") == "defective item"
