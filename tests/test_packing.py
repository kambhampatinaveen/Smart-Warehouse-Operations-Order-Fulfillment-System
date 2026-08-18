def test_packing_queue_view(client, db_conn):
    db_conn.execute("INSERT INTO orders (id, customer, priority_score) VALUES (10, 'Cust Pack', 50)")
    db_conn.execute("INSERT INTO packing_tasks (order_id, status) VALUES (10, 'Pending')")
    db_conn.commit()

    response = client.get('/packing/')
    assert response.status_code == 200
    assert "Cust Pack" in response.get_data(as_text=True)

def test_packing_pass(client, db_conn):
    db_conn.execute("INSERT INTO workers (id, name, role, status, active_tasks) VALUES (1, 'Packer A', 'Packer', 'Busy', 1)")
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (20, 'Cust Pack Pass', 'Packing')")
    db_conn.execute("INSERT INTO packing_tasks (id, order_id, packer_id, status) VALUES (101, 20, 1, 'Pending')")
    db_conn.commit()

    response = client.post('/packing/101/pass')
    assert response.status_code == 302
    assert response.headers['Location'] == '/packing/'

    # 1. Verify packing task status Completed
    task = db_conn.execute("SELECT status, checked FROM packing_tasks WHERE id=101").fetchone()
    assert task['status'] == 'Completed'
    assert task['checked'] == 1

    # 2. Verify order status Quality Passed
    order = db_conn.execute("SELECT status FROM orders WHERE id=20").fetchone()
    assert order['status'] == 'Quality Passed'

    # 3. Quality Check record created
    qc = db_conn.execute("SELECT status FROM quality_checks WHERE order_id=20").fetchone()
    assert qc['status'] == 'Passed'

    # 4. Dispatch record created
    disp = db_conn.execute("SELECT status FROM dispatches WHERE order_id=20").fetchone()
    assert disp['status'] == 'Ready'

    # 5. Worker workload updated
    w = db_conn.execute("SELECT status, active_tasks FROM workers WHERE id=1").fetchone()
    assert w['active_tasks'] == 0
    assert w['status'] == 'Available'

def test_packing_fail(client, db_conn):
    db_conn.execute("INSERT INTO workers (id, name, role, status, active_tasks) VALUES (2, 'Packer B', 'Packer', 'Busy', 1)")
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (30, 'Cust Pack Fail', 'Packing')")
    db_conn.execute("INSERT INTO packing_tasks (id, order_id, packer_id, status) VALUES (102, 30, 2, 'Pending')")
    db_conn.commit()

    response = client.post('/packing/102/fail', data={
        'issue_type': 'Wrong Item',
        'description': 'Wrong product SKU was packed'
    })
    assert response.status_code == 302
    assert response.headers['Location'] == '/packing/'

    # 1. Packing task status Failed
    task = db_conn.execute("SELECT status FROM packing_tasks WHERE id=102").fetchone()
    assert task['status'] == 'Failed'

    # 2. Order status Exception
    order = db_conn.execute("SELECT status FROM orders WHERE id=30").fetchone()
    assert order['status'] == 'Exception'

    # 3. Quality check record Failed
    qc = db_conn.execute("SELECT status, notes FROM quality_checks WHERE order_id=30").fetchone()
    assert qc['status'] == 'Failed'
    assert qc['notes'] == 'Wrong product SKU was packed'

    # 4. Issue ticket created
    issue = db_conn.execute("SELECT * FROM issues WHERE order_id=30").fetchone()
    assert issue is not None
    assert issue['issue_type'] == 'Wrong Item'
    assert issue['status'] == 'Open'
    assert "quarantine incorrect item" in issue['resolution']
