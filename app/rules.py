from datetime import date
from dataclasses import dataclass


@dataclass
class Decision:
    eligible: bool
    amount_paise: int
    sections: list[str]
    reason: str


def evaluate(order, reason, today):
    """Evaluate refund eligibility using the policy files in /policies."""
    sections = []
    delivered = date.fromisoformat(order["delivery_date"])
    days = (today - delivered).days
    status = order["status"]

    if status == "REFUNDED":
        return Decision(False, 0, ["PY §2"], "Order already refunded")
    if status not in ("DELIVERED", "SHIPPED"):
        return Decision(False, 0, ["RF §2"], "Order is not refundable in its current state")
    if days < 0:
        return Decision(False, 0, ["RF §2"], "Delivery date is in the future")

    # FE §2: both conditions must be true; the caller supplies refunds in
    # the preceding 90-day window, not the account's lifetime total.
    if order["price_paise"] >= 2_500_000 and order.get("prior_refunds_90d", 0) >= 2:
        return Decision(False, 0, ["FE §2"], "High-value repeat refund requires fraud escalation")

    region = (order.get("region") or "").strip().lower().replace("_", "-")
    north_east = region in {"north-east", "northeast", "north east", "north-eastern"}
    refund_limit = 37 if north_east else 30
    if days > refund_limit:
        if bool(order.get("defective")) and days <= 365:
            return Decision(False, 0, ["WR §1", "WR §2"], "Outside the refund window; warranty repair or replacement may apply")
        return Decision(False, 0, ["RG §1", "RF §2"] if north_east else ["RF §2"],
                        f"Outside the {refund_limit}-day refund window")

    # A recorded defective flag is treated as verified. Damage described in
    # the reason qualifies as an arrival defect only through day 7 (DG §1).
    reason_lower = (reason or "").lower()
    reported_damage = any(word in reason_lower for word in ("damage", "damaged", "broken"))
    reported_defect = "defect" in reason_lower or "defective" in reason_lower
    defective = bool(order.get("defective")) or reported_defect or (reported_damage and days <= 7)

    if defective:
        sections.extend(["DG §1", "DG §2", "RF §2"])
    else:
        sections.append("RG §1" if north_east else "RF §2")

    fee = 0
    if not defective and order.get("tier") != "Enterprise" and days >= 15:
        fee_rate = 10 if delivered >= date(2026, 10, 1) else 15
        # Integer half-up rounding to the nearest paisa.
        fee = (order["price_paise"] * fee_rate + 50) // 100
        sections.append("AD §2" if fee_rate == 10 else "RF §3")
    elif order.get("tier") == "Enterprise":
        sections.append("AT §2")
    else:
        sections.append("RF §3")

    return Decision(True, max(0, order["price_paise"] - fee), sections, "Eligible")
