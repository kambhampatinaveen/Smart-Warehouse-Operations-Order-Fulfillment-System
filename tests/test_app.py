from flask import url_for

def test_app_starts(app):
    assert app is not None
    assert app.config['TESTING'] is True

def test_root_redirect(client):
    response = client.get('/')
    assert response.status_code == 302
    assert response.headers['Location'] == '/dashboard'

def test_page_not_found(client):
    response = client.get('/nonexistent-url-path')
    assert response.status_code == 404

def test_context_processor_badge_counts(client, db_conn):
    # Empty DB has counts = 0
    db_conn.execute("DELETE FROM orders")
    db_conn.execute("DELETE FROM products")
    db_conn.execute("DELETE FROM picking_tasks")
    db_conn.execute("DELETE FROM issues")
    db_conn.commit()

    with client:
        client.get('/dashboard')
        # Access badge counts via the template context processor directly
        from app import inject_badge_counts
        badges = inject_badge_counts()
        assert badges['orders_badge'] == 0
        assert badges['inventory_badge'] == 0
        assert badges['picking_badge'] == 0
        assert badges['exceptions_badge'] == 0

    # Insert items to increment badge counts
    db_conn.execute("INSERT INTO products (id, sku, name, reorder_level) VALUES (1, 'SKU-A', 'Product A', 5)")
    db_conn.execute("INSERT INTO inventory (product_id, quantity, reserved, damaged) VALUES (1, 2, 0, 0)") # 2 <= 5 -> low stock (inventory_badge = 1)
    
    # 2 active orders (status not Dispatched)
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (10, 'Cust 1', 'Created')")
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (11, 'Cust 2', 'Picking')")
    
    # 1 picking task status != Completed
    db_conn.execute("INSERT INTO picking_tasks (order_id, status) VALUES (10, 'Pending')")
    
    # 1 issue status = Open
    db_conn.execute("INSERT INTO issues (order_id, status) VALUES (10, 'Open')")
    db_conn.commit()

    badges = inject_badge_counts()
    assert badges['orders_badge'] == 2
    assert badges['inventory_badge'] == 1
    assert badges['picking_badge'] == 1
    assert badges['exceptions_badge'] == 1
