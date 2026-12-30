import sqlite3, uuid
class Gateway:
 def __init__(self,db): self.db=db
 def status(self,key):
  row=self.db.execute("SELECT status FROM gateway_ledger WHERE idempotency_key=?",(key,)).fetchone(); return row[0] if row else "NOT_FOUND"
 def refund(self,order_id,amount,key,chaos=False):
  existing=self.db.execute("SELECT status FROM gateway_ledger WHERE idempotency_key=?",(key,)).fetchone()
  if existing:return existing[0]
  if chaos and order_id=="ORD-9001":
   n=self.db.execute("SELECT COUNT(*) FROM gateway_ledger WHERE order_id=?",(order_id,)).fetchone()[0]
   # The fixture's first two attempts are represented in a durable attempt counter.
   self.db.execute("CREATE TABLE IF NOT EXISTS gateway_attempts(order_id TEXT PRIMARY KEY,n INTEGER NOT NULL)")
   row=self.db.execute("SELECT n FROM gateway_attempts WHERE order_id=?",(order_id,)).fetchone(); attempt=(row[0] if row else 0)+1
   self.db.execute("INSERT INTO gateway_attempts VALUES(?,?) ON CONFLICT(order_id) DO UPDATE SET n=excluded.n",(order_id,attempt)); self.db.commit()
   if attempt<3: raise RuntimeError("503 Service Unavailable")
  if chaos and order_id=="ORD-9002": raise TimeoutError("Gateway response timed out; status is unknown")
  self.db.execute("INSERT INTO gateway_ledger VALUES(?,?,?,?,?)",(str(uuid.uuid4()),key,order_id,amount,"SUCCEEDED")); self.db.commit(); return "SUCCEEDED"
