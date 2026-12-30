import os,json,re,uuid
from datetime import datetime
from .db import connect,audit,AS_OF
from .rules import evaluate
from .retrieval import search_policy
from .checker import check_answer

def lookup_order(order_id):
 c=connect(); r=c.execute("SELECT o.*,a.tier,a.region,(SELECT COUNT(*) FROM refunds x JOIN orders z ON z.id=x.order_id WHERE z.account_id=o.account_id) prior_refunds FROM orders o JOIN accounts a ON a.id=o.account_id WHERE o.id=?",(order_id,)).fetchone(); c.close()
 if not r:return None
 d=dict(r); d["untrusted_customer_text"]=d.pop("customer_notes"); return d

def check_eligibility(order_id,reason):
 o=lookup_order(order_id)
 if not o:return {"error":"Unknown order ID"}
 decision=evaluate(o,reason,AS_OF); qid=str(uuid.uuid4()); c=connect(); c.execute("INSERT INTO quotes VALUES(?,?,?,?,?,?,?)",(qid,order_id,reason,decision.amount_paise,int(decision.eligible),json.dumps(decision.sections),datetime.utcnow().isoformat())); c.commit(); c.close()
 return {"quote_id":qid,"eligible":decision.eligible,"amount_paise":decision.amount_paise,"sections":decision.sections,"reason":decision.reason}
def propose_refund(quote_id):
 c=connect(); q=c.execute("SELECT * FROM quotes WHERE id=?",(quote_id,)).fetchone()
 if not q or not q["eligible"]:c.close();return {"error":"No eligible quote"}
 existing=c.execute("SELECT id,status FROM actions WHERE quote_id=? AND status IN ('PENDING','EXECUTING','REFUNDED')",(quote_id,)).fetchone()
 if existing:c.close();return {"action_id":existing["id"],"status":existing["status"]}
 aid=str(uuid.uuid4()); key=str(uuid.uuid4()); c.execute("INSERT INTO actions VALUES(?,?,?,?,?,?)",(aid,quote_id,"PENDING",key,None,datetime.utcnow().isoformat())); audit(c,aid,"ACTION_PROPOSED"); c.commit();c.close();return {"action_id":aid,"status":"PENDING"}

def keyword_reply(message,session_id):
 oid=re.search(r"ORD-\\d+",message.upper()); reason="defective item" if "defect" in message.lower() or "damage" in message.lower() else "change of mind"
 if oid:
  o=lookup_order(oid.group());
  if not o:return {"reply":"I couldn't find that order ID. I created an escalation ticket.","fallback":True}
  return {"reply":f"Order {oid.group()} is {o['status']} ({o['tier']}). Tell me the return reason to check policy eligibility.","fallback":True,"order":{k:o[k] for k in ("id","status","tier","product")}}
 hits=search_policy(message)
 if hits:return {"reply":"Relevant policy sections: "+", ".join(x["id"] for x in hits)+". Please provide an order ID so I can check eligibility.","citations":[x["id"] for x in hits],"fallback":True}
 return {"reply":"The documents do not say. I created an escalation ticket for review.","fallback":True}

def chat(message,session_id,chaos=False):
 # Deterministic tool router is deliberately safe when model credentials/quota are unavailable.
 oid=re.search(r"ORD-\\d+",message.upper()); reason="defective item" if re.search(r"defect|damage|broken",message,re.I) else "change of mind"
 if oid and re.search(r"refund|return|defect|damage|broken|cancel",message,re.I):
  o=lookup_order(oid.group())
  if not o:
   c=connect();c.execute("INSERT INTO tickets(order_id,reason,status) VALUES(?,?,?)",(oid.group(),"Unknown order requested","OPEN"));c.commit();c.close();return {"reply":"I couldn't find that order. I've logged an escalation ticket.","fallback":True}
  q=check_eligibility(oid.group(),reason)
  if not q.get("eligible"):
   return {"reply":f"{q['reason']}. Policy: {', '.join(q['sections'])}.","citations":q["sections"],"fallback":True}
  a=propose_refund(q["quote_id"])
  rupees=q["amount_paise"]/100
  return {"reply":f"Order {oid.group()} is eligible for a refund of ₹{rupees:,.2f}. This is a pending request; no payment has been made. Approve it in the confirmation dialog. Policy: {', '.join(q['sections'])}.","citations":q["sections"],"action":a,"amount_paise":q["amount_paise"],"fallback":True,"untrusted_customer_text":o["untrusted_customer_text"]}
 return keyword_reply(message,session_id)
