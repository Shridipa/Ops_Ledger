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
    delivered = date.fromisoformat(order["delivery_date"])
    days = (today - delivered).days
    status = order["status"]

    if status == "REFUNDED":
        return Decision(False, 0, ["PY §2"], "Order already refunded")
    if status not in ("DELIVERED", "SHIPPED"):
        return Decision(False, 0, ["RF §2"], "Order is not refundable in its current state")
    if days < 0:
        return Decision(False, 0, ["RF §2"], "Delivery date is in the future")

    # FE §2: both conditions must be true. The lookup layer supplies the
    # account's refund count from the preceding 90 days only.
    if order["price_paise"] >= 2_500_000 and order.get("prior_refunds_90d", 0) >= 2:
        return Decision(False, 0, ["FE §2"], "High-value repeat refund requires fraud escalation")

    region = (order.get("region") or "").strip().lower().replace("_", "-")
    north_east = region in {"north-east", "northeast", "north east", "north-eastern"}
    refund_limit = 37 if north_east else 30

    if days > refund_limit:
        if bool(order.get("defective")) and days <= 365:
            return Decision(False, 0, ["WR §1", "WR §2"],
                            "Outside the refund window; warranty repair or replacement may apply")
        if bool(order.get("defective")) and days > 365:
            return Decision(False, 0, ["WR §1", "WR §3"],
                            "Outside the refund and 12-month warranty periods")
        return Decision(False, 0, ["RG §1", "RF §2"] if north_east else ["RF §2"],
                        f"Outside the {refund_limit}-day refund window")

    # A recorded defective flag is treated as verified. Damage reported by
    # the customer qualifies as an arrival defect only through day 7.
    reason_lower = (reason or "").lower()
    reported_damage = any(word in reason_lower for word in ("damage", "damaged", "broken"))
    reported_defect = "defect" in reason_lower or "defective" in reason_lower
    defective = bool(order.get("defective")) or reported_defect or (reported_damage and days <= 7)

    sections = ["DG §1", "DG §2", "RF §2"] if defective else [
        "RG §1" if north_east else "RF §2"
    ]

    fee = 0
    if not defective and order.get("tier") != "Enterprise" and days >= 15:
        fee_rate = 10 if delivered >= date(2026, 10, 1) else 15
        # Round the percentage fee to the nearest paisa, halves rounded up.
        fee = (order["price_paise"] * fee_rate + 50) // 100
        sections.append("AD §2" if fee_rate == 10 else "RF §3")
    elif order.get("tier") == "Enterprise":
        sections.append("AT §2")
    else:
        sections.append("RF §3")

    return Decision(True, max(0, order["price_paise"] - fee), sections, "Eligible")
