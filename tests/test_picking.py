def test_picking_queue_view(client, db_conn):
    db_conn.execute("INSERT INTO orders (id, customer, priority_score) VALUES (10, 'Cust Pick', 50)")
    db_conn.execute("INSERT INTO picking_tasks (order_id, status) VALUES (10, 'Pending')")
    db_conn.commit()

    response = client.get('/picking/')
    assert response.status_code == 200
    assert "Cust Pick" in response.get_data(as_text=True)

def test_picking_start(client, db_conn):
    # Setup order
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (20, 'Cust Pick Start', 'Created')")
    db_conn.commit()

    response = client.post('/picking/start', data={'order_id': '20'})
    assert response.status_code == 302
    assert response.headers['Location'] == '/picking/'

    # Verify task was created
    task = db_conn.execute("SELECT * FROM picking_tasks WHERE order_id=20").fetchone()
    assert task is not None
    assert task['status'] == 'Pending'

def test_picking_complete(client, db_conn):
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (1, 'SKU-01', 'Product 1')")
    db_conn.execute("INSERT INTO workers (id, name, role, status, active_tasks) VALUES (1, 'Worker A', 'Picker', 'Busy', 1)")
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (30, 'Cust Pick Complete', 'Picking')")
    db_conn.execute("INSERT INTO order_items (order_id, product_id, quantity, allocated, picked) VALUES (30, 1, 5, 5, 0)")
    db_conn.execute("INSERT INTO picking_tasks (id, order_id, worker_id, status) VALUES (100, 30, 1, 'Pending')")
    db_conn.commit()

    response = client.post('/picking/100/complete')
    assert response.status_code == 302
    assert response.headers['Location'] == '/picking/'

    # Verify picking task status is completed
    task = db_conn.execute("SELECT status FROM picking_tasks WHERE id=100").fetchone()
    assert task['status'] == 'Completed'
