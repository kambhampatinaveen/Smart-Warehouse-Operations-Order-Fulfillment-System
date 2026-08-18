def test_inventory_list_view(client, db_conn):
    db_conn.execute("INSERT INTO products (sku, name) VALUES ('TEST-A', 'Product A')")
    db_conn.commit()
    
    # We must insert inventory row for products to render under inventory_rows()
    prod = db_conn.execute("SELECT id FROM products WHERE sku='TEST-A'").fetchone()
    db_conn.execute("INSERT INTO inventory (product_id, quantity) VALUES (?, 15)", (prod['id'],))
    db_conn.commit()

    response = client.get('/inventory/')
    assert response.status_code == 200
    assert "Product A" in response.get_data(as_text=True)

def test_inventory_low_stock_view(client, db_conn):
    db_conn.execute("INSERT INTO products (sku, name, reorder_level) VALUES ('TEST-B', 'Product B', 10)")
    db_conn.commit()
    prod = db_conn.execute("SELECT id FROM products WHERE sku='TEST-B'").fetchone()
    db_conn.execute("INSERT INTO inventory (product_id, quantity) VALUES (?, 5)", (prod['id'],)) # 5 <= 10 -> Low stock
    db_conn.commit()

    response = client.get('/inventory/low-stock')
    assert response.status_code == 200
    assert "Product B" in response.get_data(as_text=True)

def test_inventory_adjust(client, db_conn):
    db_conn.execute("INSERT INTO products (id, sku, name) VALUES (99, 'TEST-C', 'Product C')")
    db_conn.execute("INSERT INTO inventory (product_id, quantity) VALUES (99, 10)")
    db_conn.commit()

    response = client.post('/inventory/adjust/99', data={'delta': '15'})
    assert response.status_code == 302 # Redirect to /inventory/
    assert response.headers['Location'] == '/inventory/'

    # Check database
    row = db_conn.execute("SELECT quantity FROM inventory WHERE product_id=99").fetchone()
    assert row['quantity'] == 25

def test_inventory_add(client, db_conn):
    # GET view
    resp = client.get('/inventory/add')
    assert resp.status_code == 200
    
    # POST addition
    response = client.post('/inventory/add', data={
        'sku': 'NEW-SKU',
        'name': 'New Product Name',
        'category': 'Gadgets',
        'location': 'Zone Z',
        'reorder_level': '5',
        'reorder_qty': '20',
        'price': '999.0',
        'quantity': '50'
    })
    assert response.status_code == 302 # Redirect to list
    assert response.headers['Location'] == '/inventory/'

    # Verify db record
    prod = db_conn.execute("SELECT * FROM products WHERE sku='NEW-SKU'").fetchone()
    assert prod is not None
    assert prod['name'] == 'New Product Name'
    assert prod['reorder_level'] == 5
    assert prod['price'] == 999.0

    inv = db_conn.execute("SELECT * FROM inventory WHERE product_id=?", (prod['id'],)).fetchone()
    assert inv is not None
    assert inv['quantity'] == 50
