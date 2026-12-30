from datetime import date,timedelta
from app.rules import evaluate

def order(days,tier="Standard",defective=0,delivery=None,price=100000):
 return {"delivery_date":(delivery or date(2026,12,30)-timedelta(days=days)).isoformat(),"price_paise":price,"defective":defective,"status":"DELIVERED","tier":tier,"prior_refunds":0}
def test_day_14_no_fee():
 d=evaluate(order(14),"change mind",date(2026,12,30));assert d.eligible and d.amount_paise==100000

def test_day_15_addendum_fee():
 d=evaluate(order(15),"change mind",date(2026,12,30));assert d.amount_paise==90000 and "RA §1.1" in d.sections

def test_enterprise_waiver():
 assert evaluate(order(20,"Enterprise"),"change mind",date(2026,12,30)).amount_paise==100000

def test_defective_waiver():
 assert evaluate(order(20,defective=1),"change mind",date(2026,12,30)).amount_paise==100000

def test_day_30_eligible_day_31_not():
 assert evaluate(order(30),"change mind",date(2026,12,30)).eligible
 assert not evaluate(order(31),"change mind",date(2026,12,30)).eligible

def test_pre_addendum_delivery_15_percent():
 o=order(20,delivery=date(2026,9,30));assert evaluate(o,"change mind",date(2026,12,30)).amount_paise==85000

def test_defective_after_30_is_not_refund():
 d=evaluate(order(31,defective=1),"defective",date(2026,12,30));assert not d.eligible and "WA §2.1" in d.sections
