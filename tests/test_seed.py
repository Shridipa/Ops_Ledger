import sqlite3
from app.db import init_db,connect

def test_seed_has_thirty_orders():
 init_db(); c=connect()
 assert c.execute("SELECT COUNT(*) FROM orders").fetchone()[0]==30
 assert c.execute("SELECT COUNT(*) FROM accounts WHERE tier='Enterprise'").fetchone()[0]>=1
 assert c.execute("SELECT COUNT(*) FROM orders WHERE id IN ('ORD-9001','ORD-9002')").fetchone()[0]==2
 c.close()
