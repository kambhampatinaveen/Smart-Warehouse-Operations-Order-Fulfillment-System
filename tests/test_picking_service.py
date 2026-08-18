from services.picking_service import queue, create_task, complete

def test_queue(db_conn):
    # Setup test order and picking task
    db_conn.execute("INSERT INTO orders (id, customer, priority_score, status) VALUES (501, 'Cust A', 80, 'Created')")
    db_conn.execute("INSERT INTO orders (id, customer, priority_score, status) VALUES (502, 'Cust B', 95, 'Created')")
    db_conn.execute("INSERT INTO picking_tasks (id, order_id, status) VALUES (10, 501, 'Pending')")
    db_conn.execute("INSERT INTO picking_tasks (id, order_id, status) VALUES (11, 502, 'Pending')")
    db_conn.commit()

    q = queue()
    # Queue should be sorted by priority score DESC (95 then 80)
    assert len(q) >= 2
    task_ids = [t['id'] for t in q if t['order_id'] in (501, 502)]
    assert task_ids == [11, 10]

def test_create_task_assign_picker(db_conn):
    # Setup pickers
    db_conn.execute("INSERT INTO workers (id, name, role, status, active_tasks) VALUES (1, 'John', 'Picker', 'Available', 1)")
    db_conn.execute("INSERT INTO workers (id, name, role, status, active_tasks) VALUES (2, 'Doe', 'Picker', 'Available', 0)") # lower workload
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (600, 'Customer 600', 'Created')")
    db_conn.commit()

    create_task(600)

    # Doe should be assigned because they have 0 active tasks vs John's 1 task
    task = db_conn.execute("SELECT * FROM picking_tasks WHERE order_id=600").fetchone()
    assert task is not None
    assert task['worker_id'] == 2
    assert task['worker'] == 'Doe'

    # Doe should now have status='Busy' and active_tasks = 1
    doe = db_conn.execute("SELECT * FROM workers WHERE id=2").fetchone()
    assert doe['status'] == 'Busy'
    assert doe['active_tasks'] == 1

    # Order status should be Picking
    order = db_conn.execute("SELECT * FROM orders WHERE id=600").fetchone()
    assert order['status'] == 'Picking'

def test_create_task_no_pickers(db_conn):
    # Empty workers
    db_conn.execute("DELETE FROM workers")
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (601, 'Customer 601', 'Created')")
    db_conn.commit()

    create_task(601)

    # Task should be created with worker='Unassigned'
    task = db_conn.execute("SELECT * FROM picking_tasks WHERE order_id=601").fetchone()
    assert task is not None
    assert task['worker'] == 'Unassigned'
    assert task['worker_id'] is None

def test_complete_picking_task(db_conn):
    # Setup picker, packer, order, items, task
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (1, 'SKU-01', 'Product 1')")
    db_conn.execute("INSERT INTO workers (id, name, role, status, active_tasks) VALUES (10, 'Picker A', 'Picker', 'Busy', 1)")
    db_conn.execute("INSERT INTO workers (id, name, role, status, active_tasks) VALUES (20, 'Packer A', 'Packer', 'Available', 0)")
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (700, 'Customer 700', 'Picking')")
    db_conn.execute("INSERT INTO order_items (order_id, product_id, quantity, allocated, picked) VALUES (700, 1, 5, 5, 0)")
    db_conn.execute("INSERT INTO picking_tasks (id, order_id, worker_id, status) VALUES (50, 700, 10, 'Pending')")
    db_conn.commit()

    complete(50)

    # 1. Task should be Completed
    task = db_conn.execute("SELECT status FROM picking_tasks WHERE id=50").fetchone()
    assert task['status'] == 'Completed'

    # 2. Items picked = allocated
    item = db_conn.execute("SELECT picked FROM order_items WHERE order_id=700").fetchone()
    assert item['picked'] == 5

    # 3. Order status should be Packing
    order = db_conn.execute("SELECT status FROM orders WHERE id=700").fetchone()
    assert order['status'] == 'Packing'

    # 4. Picker active_tasks should be decremented and status back to Available
    picker = db_conn.execute("SELECT status, active_tasks FROM workers WHERE id=10").fetchone()
    assert picker['active_tasks'] == 0
    assert picker['status'] == 'Available'

    # 5. Packing task should be created and Packer A assigned
    pack_task = db_conn.execute("SELECT * FROM packing_tasks WHERE order_id=700").fetchone()
    assert pack_task is not None
    assert pack_task['packer_id'] == 20

    # 6. Packer workload incremented
    packer = db_conn.execute("SELECT status, active_tasks FROM workers WHERE id=20").fetchone()
    assert packer['active_tasks'] == 1
    assert packer['status'] == 'Busy'
