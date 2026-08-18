import datetime

def test_orders_list(client, db_conn):
    db_conn.execute("INSERT INTO orders (id, customer, priority_score) VALUES (1, 'Cust A', 50)")
    db_conn.commit()

    response = client.get('/orders/')
    assert response.status_code == 200
    assert "Cust A" in response.get_data(as_text=True)

def test_order_create(client, db_conn):
    # Setup product first
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (1, 'SKU-01', 'Test Product')")
    db_conn.execute("INSERT INTO inventory (product_id, quantity) VALUES (1, 10)")
    db_conn.commit()

    # GET order creation view
    response_get = client.get('/orders/create')
    assert response_get.status_code == 200

    # POST order creation
    response_post = client.post('/orders/create', data={
        'customer': 'New Customer',
        'priority': 'High',
        'address': 'Vijayawada',
        'customer_tier': 'Premium',
        'sla_hours': '12',
        'product_id': '1',
        'quantity': '5'
    })
    
    # Check redirect to details
    assert response_post.status_code == 302
    assert '/orders/' in response_post.headers['Location']

    # Get order ID from redirect URL
    order_id = int(response_post.headers['Location'].split('/')[-1])
    
    # Verify order is created
    order = db_conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    assert order is not None
    assert order['customer'] == 'New Customer'
    assert order['customer_tier'] == 'Premium'
    assert order['sla_hours'] == 12.0
    
    # Check order item is created
    item = db_conn.execute("SELECT * FROM order_items WHERE order_id=?", (order_id,)).fetchone()
    assert item is not None
    assert item['product_id'] == 1
    assert item['quantity'] == 5

def test_order_details_view(client, db_conn):
    # Setup product, inventory, order, item, timelines, decisions, issues, quality checks
    db_conn.execute("INSERT INTO products (id, sku, name, location) VALUES (1, 'SKU-01', 'Test Product', 'A-01')")
    db_conn.execute("INSERT INTO inventory (product_id, quantity) VALUES (1, 10)")
    db_conn.execute("""
        INSERT INTO orders (id, customer, priority, customer_tier, deadline, created_at, status) 
        VALUES (10, 'Cust Details', 'Normal', 'Standard', '2026-08-18T23:30:00', '2026-08-18T20:30:00', 'Created')
    """)
    db_conn.execute("INSERT INTO order_items (order_id, product_id, quantity) VALUES (10, 1, 3)")
    db_conn.execute("INSERT INTO activity_logs (entity, entity_id, action, details) VALUES ('Order', 10, 'Created', 'Created order')")
    db_conn.execute("INSERT INTO decision_logs (entity_type, entity_id, decision_type, reason) VALUES ('Order', 10, 'Test Decision', 'Test Reason')")
    db_conn.execute("INSERT INTO issues (order_id, product_id, issue_type, status) VALUES (10, 1, 'Missing Item', 'Open')")
    db_conn.execute("INSERT INTO quality_checks (order_id, status, notes) VALUES (10, 'Passed', 'Notes here')")
    db_conn.commit()

    response = client.get('/orders/10')
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Cust Details" in html
    assert "A-01" in html # Check picking route
    assert "Created order" in html # Check timeline
    assert "Test Reason" in html # Check decisions

def test_order_details_nonexistent_redirects(client):
    response = client.get('/orders/9999')
    assert response.status_code == 302
    assert response.headers['Location'] == '/orders/'

def test_order_recalculate(client, db_conn):
    # Setup order and item
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (1, 'SKU-01', 'Product 1')")
    db_conn.execute("INSERT INTO inventory (product_id, quantity) VALUES (1, 10)")
    db_conn.execute("INSERT INTO orders (id, customer, priority_score) VALUES (20, 'Cust Recalc', 10)")
    db_conn.execute("INSERT INTO order_items (order_id, product_id, quantity) VALUES (20, 1, 2)")
    db_conn.commit()

    response = client.post('/orders/20/recalculate')
    assert response.status_code == 302
    assert response.headers['Location'] == '/orders/20'

    # Verify score was calculated and updated
    order = db_conn.execute("SELECT priority_score FROM orders WHERE id=20").fetchone()
    assert order['priority_score'] > 10 # Should compute score based on rules (points for Normal, Standard tier, etc.)

def test_order_allocate(client, db_conn):
    # Setup order and inventory
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (1, 'SKU-01', 'Product 1')")
    db_conn.execute("INSERT INTO inventory (product_id, quantity) VALUES (1, 10)")
    db_conn.execute("INSERT INTO orders (id, customer, calculated_priority) VALUES (30, 'Cust Alloc', 'Normal')")
    db_conn.execute("INSERT INTO order_items (order_id, product_id, quantity) VALUES (30, 1, 5)")
    db_conn.commit()

    response = client.post('/orders/30/allocate')
    assert response.status_code == 302
    assert response.headers['Location'] == '/orders/30'

    # Verify allocation status
    order = db_conn.execute("SELECT status FROM orders WHERE id=30").fetchone()
    assert order['status'] == 'Allocated'

def test_order_pack(client, db_conn):
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (40, 'Cust Pack', 'Allocated')")
    db_conn.commit()

    response = client.post('/orders/40/pack-order')
    assert response.status_code == 302
    assert response.headers['Location'] == '/packing/'

    # Verify order is Packing and task is created
    order = db_conn.execute("SELECT status FROM orders WHERE id=40").fetchone()
    assert order['status'] == 'Packing'

    task = db_conn.execute("SELECT * FROM packing_tasks WHERE order_id=40").fetchone()
    assert task is not None
