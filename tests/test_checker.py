from app.agent import _has_weak_retrieval_without_eligibility
from app.checker import check_answer


def test_checker_accepts_equivalent_currency_decimal_formatting():
    evidence = [{
        "sections": ["RF §2"],
        "numbers": ["ORD-9001", "313750", "3137.5"],
    }]

    result = check_answer(
        "Order ORD-9001 is eligible for ₹3,137.50. Policy: RF §2.",
        evidence,
    )

    assert result["ok"] is True
    assert result["unsupported_numbers"] == []


def test_checker_still_rejects_unsupported_amounts():
    evidence = [{"sections": ["RF §2"], "numbers": ["3137.5"]}]

    result = check_answer("The refund is ₹3,137.51. Policy: RF §2.", evidence)

    assert result["ok"] is False
    assert result["unsupported_numbers"] == ["₹3,137.51"]


def test_checker_matches_percentage_format_and_rejects_wrong_percentage():
    evidence = [{"sections": ["RF §3"], "numbers": ["15%"]}]

    assert check_answer("The fee is 15%. Policy: RF §3.", evidence)["ok"] is True
    assert check_answer("The fee is 10%. Policy: RF §3.", evidence)["ok"] is False


def test_weak_optional_search_does_not_override_eligible_quote():
    evidence = [{"weak_retrieval": True}]
    trace = [{
        "tool": "check_eligibility",
        "result": {"eligible": True, "amount_paise": 313750},
    }]

    assert _has_weak_retrieval_without_eligibility(evidence, trace) is False


def test_weak_search_still_escalates_without_eligible_quote():
    evidence = [{"weak_retrieval": True}]
    trace = [{"tool": "lookup_order", "result": {"id": "ORD-9001"}}]

    assert _has_weak_retrieval_without_eligibility(evidence, trace) is True
