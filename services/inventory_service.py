from models import get_db

def inventory_rows():
    db=get_db(); rows=db.execute('''SELECT p.*, i.quantity, i.reserved, i.damaged, (i.quantity-i.reserved-i.damaged) available FROM products p JOIN inventory i ON p.id=i.product_id ORDER BY p.name''').fetchall(); db.close(); return rows

def low_stock(): return [r for r in inventory_rows() if r['available'] <= r['reorder_level']]

def update_stock(product_id, delta):
    db=get_db(); db.execute('UPDATE inventory SET quantity=quantity+? WHERE product_id=?',(delta,product_id)); db.commit(); db.close()

def allocate_item(order_id, product_id, qty):
    db=get_db(); row=db.execute('SELECT i.quantity,i.reserved,i.damaged FROM inventory i WHERE product_id=?',(product_id,)).fetchone()
    available=max(0,row['quantity']-row['reserved']-row['damaged']) if row else 0
    alloc=min(qty,available)
    if alloc: db.execute('UPDATE inventory SET reserved=reserved+? WHERE product_id=?',(alloc,product_id))
    db.execute('UPDATE order_items SET allocated=allocated+? WHERE order_id=? AND product_id=?',(alloc,order_id,product_id)); db.commit(); db.close(); return alloc
