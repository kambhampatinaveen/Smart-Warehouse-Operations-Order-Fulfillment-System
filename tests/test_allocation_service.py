from services.allocation_service import allocate_order

def test_allocate_order_nonexistent(db_conn):
    res = allocate_order(999)
    assert res == []

def test_allocate_order_full_success(db_conn):
    # Setup database with order, product, inventory, and order items
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (1, 'SKU-01', 'Product 1')")
    db_conn.execute("INSERT INTO inventory (product_id, quantity, reserved, damaged) VALUES (1, 10, 0, 0)")
    db_conn.execute("INSERT INTO orders (id, customer, calculated_priority) VALUES (10, 'Cust A', 'Normal')")
    db_conn.execute("INSERT INTO order_items (order_id, product_id, quantity, allocated) VALUES (10, 1, 4, 0)")
    db_conn.commit()

    res = allocate_order(10)
    # Returns [(product_id, allocated, remaining)]
    assert res == [(1, 4, 4)]

    # Check order status is Allocated
    order = db_conn.execute("SELECT status FROM orders WHERE id=10").fetchone()
    assert order['status'] == 'Allocated'

    # Check inventory reserved is 4
    inv = db_conn.execute("SELECT reserved FROM inventory WHERE product_id=1").fetchone()
    assert inv['reserved'] == 4

    # Check decision log for allocation success
    d_log = db_conn.execute("SELECT * FROM decision_logs WHERE entity_id=10 AND decision_type='Inventory Allocation Success'").fetchone()
    assert d_log is not None

def test_allocate_order_partial_allocation(db_conn):
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (2, 'SKU-02', 'Product 2')")
    db_conn.execute("INSERT INTO inventory (product_id, quantity, reserved, damaged) VALUES (2, 3, 0, 0)") # 3 available
    db_conn.execute("INSERT INTO orders (id, customer, calculated_priority) VALUES (20, 'Cust B', 'High')")
    db_conn.execute("INSERT INTO order_items (order_id, product_id, quantity, allocated) VALUES (20, 2, 5, 0)") # wants 5
    db_conn.commit()

    res = allocate_order(20)
    assert res == [(2, 3, 5)]

    # Status should be Partially Allocated
    order = db_conn.execute("SELECT status FROM orders WHERE id=20").fetchone()
    assert order['status'] == 'Partially Allocated'

    # Check decision log for shortage
    d_log = db_conn.execute("SELECT * FROM decision_logs WHERE entity_id=20 AND decision_type='Inventory Allocation Shortage'").fetchone()
    assert d_log is not None

    # Check notification warning created
    notif = db_conn.execute("SELECT * FROM notifications WHERE severity='Warning'").fetchone()
    assert notif is not None
    assert "Stock shortage" in notif['message']

def test_allocate_order_out_of_stock(db_conn):
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (3, 'SKU-03', 'Product 3')")
    db_conn.execute("INSERT INTO inventory (product_id, quantity, reserved, damaged) VALUES (3, 0, 0, 0)") # 0 available
    db_conn.execute("INSERT INTO orders (id, customer, calculated_priority) VALUES (30, 'Cust C', 'Urgent')")
    db_conn.execute("INSERT INTO order_items (order_id, product_id, quantity, allocated) VALUES (30, 3, 5, 0)")
    db_conn.commit()

    res = allocate_order(30)
    assert res == [(3, 0, 5)]

    # Status should be Out of Stock
    order = db_conn.execute("SELECT status FROM orders WHERE id=30").fetchone()
    assert order['status'] == 'Out of Stock'
