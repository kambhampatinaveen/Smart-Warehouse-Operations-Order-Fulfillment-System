def test_dashboard_renders(client, db_conn):
    # Setup some test data to trigger shortages and out-of-stock logic
    # Product 1 is out of stock (qty = 0)
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (1, 'SKU-01', 'OOS Product')")
    db_conn.execute("INSERT INTO inventory (product_id, quantity) VALUES (1, 0)")
    
    # Product 2 has stock shortage for Order 10
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (2, 'SKU-02', 'Short Product')")
    db_conn.execute("INSERT INTO inventory (product_id, quantity, reserved) VALUES (2, 5, 0)") # 5 available
    db_conn.execute("INSERT INTO orders (id, customer, status, calculated_priority) VALUES (10, 'Cust Short', 'Created', 'High')")
    db_conn.execute("INSERT INTO order_items (order_id, product_id, quantity, allocated) VALUES (10, 2, 8, 0)") # needs 8
    
    # Add workers
    db_conn.execute("INSERT INTO workers (name, role, status) VALUES ('Alice', 'Picker', 'Busy')")
    db_conn.execute("INSERT INTO workers (name, role, status) VALUES ('Bob', 'Packer', 'Available')")
    
    # Add picking queue tasks to test overload warning (> 3 tasks)
    for i in range(4):
        db_conn.execute(f"INSERT INTO orders (id, customer) VALUES ({100+i}, 'Cust {i}')")
        db_conn.execute(f"INSERT INTO picking_tasks (order_id, status) VALUES ({100+i}, 'Pending')")
        
    db_conn.commit()

    response = client.get('/dashboard')
    assert response.status_code == 200
    
    # Confirm content contains expected terms
    html = response.get_data(as_text=True)
    assert "OOS Product" in html
    assert "Order #10" in html
    assert "Short Product" in html
    assert "Picking queue is overloaded" in html
