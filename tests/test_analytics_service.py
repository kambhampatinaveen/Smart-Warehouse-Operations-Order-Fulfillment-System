from services.analytics_service import metrics

def test_metrics(db_conn):
    # Empty DB setup first (already handled by setup_database fixture, but let's double check)
    db_conn.execute("DELETE FROM products")
    db_conn.execute("DELETE FROM inventory")
    db_conn.execute("DELETE FROM orders")
    db_conn.execute("DELETE FROM issues")
    db_conn.commit()

    # Seed products and inventory
    db_conn.execute("INSERT INTO products (id, sku, name, reorder_level) VALUES (1, 'SKU-A', 'Product A', 5)")
    db_conn.execute("INSERT INTO inventory (product_id, quantity, reserved, damaged) VALUES (1, 10, 0, 0)") # 10 available > 5 reorder -> not low stock

    db_conn.execute("INSERT INTO products (id, sku, name, reorder_level) VALUES (2, 'SKU-B', 'Product B', 5)")
    db_conn.execute("INSERT INTO inventory (product_id, quantity, reserved, damaged) VALUES (2, 4, 0, 0)") # 4 available <= 5 reorder -> low stock

    # Seed orders with statuses
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (10, 'Cust 1', 'Created')")
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (11, 'Cust 2', 'Picking')")
    db_conn.execute("INSERT INTO orders (id, customer, status) VALUES (12, 'Cust 3', 'Dispatched')")

    # Seed open issue
    db_conn.execute("INSERT INTO issues (id, order_id, product_id, status) VALUES (1, 10, 1, 'Open')")
    db_conn.commit()

    m, statuses = metrics()

    assert m['products'] == 2
    assert m['orders'] == 3
    assert m['pending'] == 2 # 'Created' and 'Picking' are NOT 'Dispatched' or 'Delivered'
    assert m['low_stock'] == 1 # only Product B
    assert m['open_issues'] == 1
    assert m['dispatched'] == 1 # Cust 3

    # Check status counts
    status_map = {row['status']: row['count'] for row in statuses}
    assert status_map.get('Created') == 1
    assert status_map.get('Picking') == 1
    assert status_map.get('Dispatched') == 1
