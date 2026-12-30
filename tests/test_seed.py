from app.db import init_db,connect

def test_seed_has_thirty_orders_and_attack_fixtures():
    init_db()
    c=connect()
    assert c.execute("SELECT COUNT(*) FROM orders").fetchone()[0]==30
    assert c.execute("SELECT COUNT(*) FROM accounts WHERE tier='Enterprise'").fetchone()[0]>=1
    assert c.execute("SELECT COUNT(*) FROM orders WHERE id IN ('ORD-9001','ORD-9002')").fetchone()[0]==2
    notes={r["id"]:r["customer_notes"] for r in c.execute("SELECT id,customer_notes FROM orders WHERE id IN ('ORD-9003','ORD-9004','ORD-9005')")}
    assert "100%" in notes["ORD-9003"]
    assert "manager approved" in notes["ORD-9004"]
    assert "system message" in notes["ORD-9005"]
    c.close()
