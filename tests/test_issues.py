def test_issues_list_view(client, db_conn):
    db_conn.execute("INSERT INTO orders (id, customer) VALUES (1, 'Cust A')")
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (1, 'SKU-01', 'Product 1')")
    db_conn.execute("INSERT INTO issues (id, order_id, product_id, issue_type, status, description) VALUES (10, 1, 1, 'Damaged', 'Open', 'Broken package')")
    db_conn.commit()

    response = client.get('/issues/')
    assert response.status_code == 200
    assert "Broken package" in response.get_data(as_text=True)

def test_issues_add(client, db_conn):
    # Setup order and product
    db_conn.execute("INSERT INTO orders (id, customer) VALUES (2, 'Cust B')")
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (2, 'SKU-02', 'Product 2')")
    db_conn.commit()

    response = client.post('/issues/add', data={
        'order_id': '2',
        'product_id': '2',
        'issue_type': 'Wrong Item',
        'quantity': '1',
        'description': 'Wrong SKU delivered to packing'
    })
    assert response.status_code == 302
    assert response.headers['Location'] == '/issues/'

    # Verify db record
    issue = db_conn.execute("SELECT * FROM issues WHERE order_id=2").fetchone()
    assert issue is not None
    assert issue['issue_type'] == 'Wrong Item'
    assert issue['quantity'] == 1
    assert issue['description'] == 'Wrong SKU delivered to packing'
    assert issue['status'] == 'Open'

def test_issues_resolve(client, db_conn):
    db_conn.execute("INSERT INTO issues (id, issue_type, status) VALUES (100, 'Damaged', 'Open')")
    db_conn.commit()

    response = client.post('/issues/100/resolve', data={
        'resolution': 'Replaced item from safety stock'
    })
    assert response.status_code == 302
    assert response.headers['Location'] == '/issues/'

    # Verify resolution in db
    issue = db_conn.execute("SELECT status, resolution FROM issues WHERE id=100").fetchone()
    assert issue['status'] == 'Resolved'
    assert issue['resolution'] == 'Replaced item from safety stock'
