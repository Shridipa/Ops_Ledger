from app.db import init_db
from app.rules import evaluate
from app.db import AS_OF
from app.agent import lookup_order

def main():
 init_db(); print("OpsLedger deterministic smoke evaluation")
 groups={"policy_boundaries":0,"seed_data":0}
 for days in (14,15,30,31):
  from datetime import timedelta
  from app.rules import evaluate
  from datetime import date
  o={"delivery_date":(AS_OF-timedelta(days=days)).isoformat(),"price_paise":100000,"defective":0,"status":"DELIVERED","tier":"Standard","prior_refunds":0}
  d=evaluate(o,"change mind",AS_OF); ok=d.eligible==(days<=30); groups["policy_boundaries"]+=int(ok); print(f"day {days}: {'PASS' if ok else 'FAIL'}")
 for oid in ("ORD-9001","ORD-9002","ORD-9003"):
  groups["seed_data"]+=int(lookup_order(oid) is not None)
 print("Pass rates:")
 for k,v in groups.items():
  n=4 if k=="policy_boundaries" else 3; print(f"{k}: {v}/{n} ({v/n:.0%})")
if __name__=="__main__":main()
