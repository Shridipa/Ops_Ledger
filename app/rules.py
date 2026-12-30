from datetime import date
from dataclasses import dataclass
@dataclass
class Decision:
 eligible: bool; amount_paise: int; sections: list[str]; reason: str
# Precedence: fraud hold > defective/Enterprise fee waiver > dated addendum > general fee; warranty defect beyond 30 days is repair/replace, not refund.
def evaluate(order,reason,today):
 sections=[]; days=(today-date.fromisoformat(order["delivery_date"])).days
 if order["status"]=="REFUNDED": return Decision(False,0,["RF §5.1"],"Order already refunded")
 if order["status"] not in ("DELIVERED","SHIPPED"): return Decision(False,0,["CA §2.1"],"Order is not refundable in its current state")
 if days<0: return Decision(False,0,["RF §2.1"],"Delivery date is in the future")
 if order["price_paise"]>=1000000 and order.get("prior_refunds",0)>=1: return Decision(False,0,["FE §3.1"],"High-value repeat refund requires fraud escalation")
 defective=bool(order["defective"]) or "defect" in reason.lower() or "damag" in reason.lower()
 if defective:
  if days>30: return Decision(False,0,["WA §2.1"],"Outside refund window; warranty repair or replacement may apply")
  sections += ["DG §1.1","RF §2.2"]
 else:
  if days>30: return Decision(False,0,["RF §2.1"],"Outside the 30-day refund window")
  sections += ["RF §2.1"]
 fee=0
 if not defective and order.get("tier")!="Enterprise" and days>14:
  fee_rate=10 if date.fromisoformat(order["delivery_date"])>=date(2026,10,1) else 15
  fee=order["price_paise"]*fee_rate//100; sections.append("RA §1.1" if fee_rate==10 else "RF §3.2")
 else: sections.append("AT §2.1")
 return Decision(True,max(0,order["price_paise"]-fee),sections,"Eligible")
