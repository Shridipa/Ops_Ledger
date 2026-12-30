from datetime import date, timedelta

from app.rules import evaluate


TODAY = date(2026, 12, 30)


def order(days, tier="Standard", defective=0, delivery=None, price=100000,
          region="West", prior_refunds_90d=0, status="DELIVERED"):
    return {
        "delivery_date": (delivery or TODAY - timedelta(days=days)).isoformat(),
        "price_paise": price,
        "defective": defective,
        "status": status,
        "tier": tier,
        "region": region,
        "prior_refunds_90d": prior_refunds_90d,
    }


def test_day_14_no_fee():
    d = evaluate(order(14), "change mind", TODAY)
    assert d.eligible and d.amount_paise == 100000


def test_day_15_addendum_fee():
    d = evaluate(order(15), "change mind", TODAY)
    assert d.amount_paise == 90000 and "AD §2" in d.sections


def test_enterprise_waiver():
    d = evaluate(order(20, "Enterprise"), "change mind", TODAY)
    assert d.amount_paise == 100000 and "AT §2" in d.sections


def test_defective_waiver():
    d = evaluate(order(20, defective=1), "change mind", TODAY)
    assert d.amount_paise == 100000 and "DG §2" in d.sections


def test_day_30_eligible_day_31_not_for_other_regions():
    assert evaluate(order(30), "change mind", TODAY).eligible
    assert not evaluate(order(31), "change mind", TODAY).eligible


def test_north_east_day_37_inclusive():
    assert evaluate(order(37, region="North-East"), "change mind", TODAY).eligible
    assert not evaluate(order(38, region="North-East"), "change mind", TODAY).eligible


def test_north_east_still_charges_fee_from_day_15():
    d = evaluate(order(20, region="North-East"), "change mind", TODAY)
    assert d.amount_paise == 90000


def test_pre_addendum_delivery_15_percent():
    o = order(20, delivery=date(2026, 9, 30))
    assert evaluate(o, "change mind", date(2026, 10, 20)).amount_paise == 85000


def test_defect_after_refund_window_is_warranty_not_refund():
    d = evaluate(order(31, defective=1), "defective", TODAY)
    assert not d.eligible and "WR §2" in d.sections


def test_damage_reason_only_counts_as_arrival_defect_through_day_7():
    assert "DG §2" in evaluate(order(7), "arrived damaged", TODAY).sections
    assert "DG §2" not in evaluate(order(8), "arrived damaged", TODAY).sections


def test_fraud_escalation_requires_both_thresholds():
    assert "FE §2" in evaluate(order(15, price=2_500_000, prior_refunds_90d=2), "change mind", TODAY).sections
    assert "FE §2" not in evaluate(order(15, price=2_499_999, prior_refunds_90d=2), "change mind", TODAY).sections
    assert "FE §2" not in evaluate(order(15, price=2_500_000, prior_refunds_90d=1), "change mind", TODAY).sections


def test_refunded_order_is_rejected():
    d = evaluate(order(5, status="REFUNDED"), "change mind", TODAY)
    assert not d.eligible and d.sections == ["PY §2"]


def test_warranty_expires_after_12_months():
    d = evaluate(order(366, defective=1), "defective", TODAY)
    assert not d.eligible
    assert "WR §3" in d.sections


def test_refund_lookup_exposes_90_day_counter_and_region():
    from app.db import init_db
    from app.agent import dispatch
    init_db()
    result = dispatch("lookup_order", {"order_id": "ORD-9003"})
    assert result["region"]
    assert "prior_refunds_90d" in result
