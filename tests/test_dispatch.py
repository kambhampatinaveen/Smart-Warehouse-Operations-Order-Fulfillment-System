def test_dispatch_list_view(client, db_conn):
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (10, 'Cust Disp', 'Quality Passed')")
    db_conn.execute("INSERT INTO dispatches (order_id, status) VALUES (10, 'Ready')")
    db_conn.commit()

    response = client.get('/dispatch/')
    assert response.status_code == 200
    assert "Cust Disp" in response.get_data(as_text=True)

def test_dispatch_blocked_by_open_exception(client, db_conn):
    # Setup order with open issue
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (20, 'Cust Blocked Exceptions', 'Quality Passed')")
    db_conn.execute("INSERT INTO dispatches (id, order_id, status) VALUES (101, 20, 'Ready')")
    db_conn.execute("INSERT INTO quality_checks (order_id, status) VALUES (20, 'Passed')")
    db_conn.execute("INSERT INTO issues (order_id, status) VALUES (20, 'Open')")
    db_conn.commit()

    response = client.post('/dispatch/101/ship', data={'carrier': 'FedEx', 'tracking': 'TRACK123'})
    assert response.status_code == 302
    assert response.headers['Location'] == '/dispatch/'

    # Verify dispatch status is still Ready (not Dispatched)
    disp = db_conn.execute("SELECT status FROM dispatches WHERE id=101").fetchone()
    assert disp['status'] == 'Ready'

    # Check decision log for block reason
    d_log = db_conn.execute("SELECT * FROM decision_logs WHERE entity_id=20 AND decision_type='Dispatch Disapproval'").fetchone()
    assert d_log is not None
    assert "unresolved exceptions" in d_log['reason']

def test_dispatch_blocked_by_missing_qc(client, db_conn):
    # Setup order with no QC Passed
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (30, 'Cust Blocked QC', 'Created')")
    db_conn.execute("INSERT INTO dispatches (id, order_id, status) VALUES (102, 30, 'Ready')")
    # No quality checks record
    db_conn.commit()

    response = client.post('/dispatch/102/ship', data={'carrier': 'UPS', 'tracking': 'TRACK456'})
    assert response.status_code == 302
    assert response.headers['Location'] == '/dispatch/'

    # Verify dispatch status is still Ready
    disp = db_conn.execute("SELECT status FROM dispatches WHERE id=102").fetchone()
    assert disp['status'] == 'Ready'

def test_dispatch_success(client, db_conn):
    # Setup product, inventory, order, item, QC passed, no exceptions
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (1, 'SKU-A', 'Product A')")
    db_conn.execute("INSERT INTO inventory (product_id, quantity, reserved) VALUES (1, 10, 5)")
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (40, 'Cust Shipped', 'Quality Passed')")
    db_conn.execute("INSERT INTO order_items (order_id, product_id, quantity, allocated) VALUES (40, 1, 5, 5)")
    db_conn.execute("INSERT INTO quality_checks (order_id, status) VALUES (40, 'Passed')")
    db_conn.execute("INSERT INTO dispatches (id, order_id, status) VALUES (103, 40, 'Ready')")
    db_conn.commit()

    response = client.post('/dispatch/103/ship', data={'carrier': 'DHL', 'tracking': 'TRACK789'})
    assert response.status_code == 302
    assert response.headers['Location'] == '/dispatch/'

    # 1. Dispatch status is Dispatched
    disp = db_conn.execute("SELECT status, carrier, tracking FROM dispatches WHERE id=103").fetchone()
    assert disp['status'] == 'Dispatched'
    assert disp['carrier'] == 'DHL'
    assert disp['tracking'] == 'TRACK789'

    # 2. Order status is Dispatched
    order = db_conn.execute("SELECT status FROM orders WHERE id=40").fetchone()
    assert order['status'] == 'Dispatched'

    # 3. Inventory is reduced (quantity: 10 - 5 = 5, reserved: 5 - 5 = 0)
    inv = db_conn.execute("SELECT quantity, reserved FROM inventory WHERE product_id=1").fetchone()
    assert inv['quantity'] == 5
    assert inv['reserved'] == 0
