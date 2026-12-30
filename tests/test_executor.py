from app.db import init_db,connect
from app.agent import check_eligibility,propose_refund
from app.executor import Executor

def clean():
    init_db()
    c=connect()
    c.executescript("DELETE FROM gateway_attempts;DELETE FROM gateway_ledger;DELETE FROM refunds;DELETE FROM actions;DELETE FROM quotes;DELETE FROM tickets;DELETE FROM audit_log;UPDATE orders SET status='DELIVERED';UPDATE shipments SET status='SHIPPED';")
    c.commit()
    c.close()

def make_action(order_id):
    q=check_eligibility(order_id,"change of mind")
    assert q["eligible"]
    return propose_refund(q["quote_id"])["action_id"]

def test_startup_reconciles_gateway_success_once():
    clean()
    aid=make_action("ORD-9003")
    c=connect()
    a=c.execute("SELECT * FROM actions WHERE id=?",(aid,)).fetchone()
    q=c.execute("SELECT * FROM quotes WHERE id=?",(a["quote_id"],)).fetchone()
    c.execute("UPDATE actions SET status='EXECUTING' WHERE id=?",(aid,))
    c.execute("UPDATE shipments SET status='CANCELLED' WHERE order_id=?",(q["order_id"],))
    c.execute("INSERT INTO gateway_ledger VALUES(?,?,?,?,?)",(a["idempotency_key"],a["idempotency_key"],q["order_id"],q["amount_paise"],"SUCCEEDED"))
    c.commit()
    c.close()
    result=Executor().reconcile_startup()
    c=connect()
    n=c.execute("SELECT COUNT(*) FROM refunds WHERE order_id=?",(q["order_id"],)).fetchone()[0]
    status=c.execute("SELECT status FROM actions WHERE id=?",(aid,)).fetchone()[0]
    c.close()
    assert result[0]["status"]=="REFUNDED" and n==1 and status=="REFUNDED"

def test_startup_compensates_when_gateway_has_no_record():
    clean()
    aid=make_action("ORD-9003")
    c=connect()
    a=c.execute("SELECT * FROM actions WHERE id=?",(aid,)).fetchone()
    q=c.execute("SELECT * FROM quotes WHERE id=?",(a["quote_id"],)).fetchone()
    c.execute("UPDATE actions SET status='EXECUTING' WHERE id=?",(aid,))
    c.execute("UPDATE shipments SET status='CANCELLED' WHERE order_id=?",(q["order_id"],))
    c.commit()
    c.close()
    result=Executor().reconcile_startup()
    c=connect()
    status=c.execute("SELECT status FROM actions WHERE id=?",(aid,)).fetchone()[0]
    shipment=c.execute("SELECT status FROM shipments WHERE order_id=?",(q["order_id"],)).fetchone()[0]
    c.close()
    assert result[0]["status"]=="COMPENSATED" and status=="COMPENSATED" and shipment=="SHIPPED"
