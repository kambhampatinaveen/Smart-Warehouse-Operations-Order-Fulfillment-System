from services.inventory_service import inventory_rows, low_stock, update_stock, allocate_item

def test_inventory_rows(db_conn):
    # Insert custom product and inventory
    db_conn.execute("INSERT INTO products (id, sku, name, reorder_level) VALUES (10, 'TEST-SKU', 'Test Product Name', 5)")
    db_conn.execute("INSERT INTO inventory (product_id, quantity, reserved, damaged) VALUES (10, 20, 2, 1)")
    db_conn.commit()

    rows = inventory_rows()
    # Find our product row
    prod_row = next((r for r in rows if r['id'] == 10), None)
    assert prod_row is not None
    assert prod_row['sku'] == 'TEST-SKU'
    assert prod_row['quantity'] == 20
    assert prod_row['reserved'] == 2
    assert prod_row['damaged'] == 1
    assert prod_row['available'] == 17

def test_low_stock(db_conn):
    # Insert product where available is <= reorder level (10 - 2 - 4 = 4 <= 5)
    db_conn.execute("INSERT INTO products (id, sku, name, reorder_level) VALUES (21, 'SKU-LOW', 'Low Product', 5)")
    db_conn.execute("INSERT INTO inventory (product_id, quantity, reserved, damaged) VALUES (21, 10, 2, 4)")

    # Insert product where available is > reorder level (20 - 0 - 0 = 20 > 5)
    db_conn.execute("INSERT INTO products (id, sku, name, reorder_level) VALUES (22, 'SKU-OK', 'OK Product', 5)")
    db_conn.execute("INSERT INTO inventory (product_id, quantity, reserved, damaged) VALUES (22, 20, 0, 0)")
    db_conn.commit()

    low = low_stock()
    low_ids = [r['id'] for r in low]
    assert 21 in low_ids
    assert 22 not in low_ids

def test_update_stock(db_conn):
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (30, 'SKU-30', 'Prod 30')")
    db_conn.execute("INSERT INTO inventory (product_id, quantity) VALUES (30, 10)")
    db_conn.commit()

    update_stock(30, 5)
    row = db_conn.execute("SELECT quantity FROM inventory WHERE product_id=30").fetchone()
    assert row['quantity'] == 15

    update_stock(30, -8)
    row = db_conn.execute("SELECT quantity FROM inventory WHERE product_id=30").fetchone()
    assert row['quantity'] == 7

def test_allocate_item(db_conn):
    # Setup product, inventory, and order
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (40, 'SKU-40', 'Prod 40')")
    db_conn.execute("INSERT INTO inventory (product_id, quantity, reserved, damaged) VALUES (40, 10, 2, 1)") # 7 available
    db_conn.execute("INSERT INTO orders (id, customer) VALUES (400, 'Customer 400')")
    db_conn.execute("INSERT INTO order_items (order_id, product_id, quantity, allocated) VALUES (400, 40, 5, 0)")
    db_conn.commit()

    # Request 5 units (7 available) -> allocates 5 units
    allocated = allocate_item(order_id=400, product_id=40, qty=5)
    assert allocated == 5

    # Check database updates
    inv = db_conn.execute("SELECT reserved FROM inventory WHERE product_id=40").fetchone()
    assert inv['reserved'] == 7 # 2 initial + 5 allocated
    
    item = db_conn.execute("SELECT allocated FROM order_items WHERE order_id=400 AND product_id=40").fetchone()
    assert item['allocated'] == 5

def test_allocate_item_insufficient_stock(db_conn):
    # Setup product, inventory, and order
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (41, 'SKU-41', 'Prod 41')")
    db_conn.execute("INSERT INTO inventory (product_id, quantity, reserved, damaged) VALUES (41, 10, 6, 2)") # 2 available
    db_conn.execute("INSERT INTO orders (id, customer) VALUES (401, 'Customer 401')")
    db_conn.execute("INSERT INTO order_items (order_id, product_id, quantity, allocated) VALUES (401, 41, 5, 0)")
    db_conn.commit()

    # Request 5 units (2 available) -> allocates 2 units
    allocated = allocate_item(order_id=401, product_id=41, qty=5)
    assert allocated == 2

    # Check updates
    inv = db_conn.execute("SELECT reserved FROM inventory WHERE product_id=41").fetchone()
    assert inv['reserved'] == 8 # 6 initial + 2 allocated
    
    item = db_conn.execute("SELECT allocated FROM order_items WHERE order_id=401 AND product_id=41").fetchone()
    assert item['allocated'] == 2
