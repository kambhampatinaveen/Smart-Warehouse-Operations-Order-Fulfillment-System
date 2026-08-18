from models import get_db

def metrics():
    db=get_db();
    m={
      'products':db.execute('SELECT COUNT(*) FROM products').fetchone()[0],
      'orders':db.execute('SELECT COUNT(*) FROM orders').fetchone()[0],
      'pending':db.execute("SELECT COUNT(*) FROM orders WHERE status NOT IN ('Dispatched','Delivered')").fetchone()[0],
      'low_stock':db.execute('SELECT COUNT(*) FROM products p JOIN inventory i ON p.id=i.product_id WHERE i.quantity-i.reserved-i.damaged<=p.reorder_level').fetchone()[0],
      'open_issues':db.execute("SELECT COUNT(*) FROM issues WHERE status='Open'").fetchone()[0],
      'dispatched':db.execute("SELECT COUNT(*) FROM orders WHERE status='Dispatched'").fetchone()[0]
    }
    statuses=db.execute('SELECT status,COUNT(*) count FROM orders GROUP BY status').fetchall(); db.close(); return m,statuses
