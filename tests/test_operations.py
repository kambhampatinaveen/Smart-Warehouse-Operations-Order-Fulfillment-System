def test_simulator_get_view(client):
    response = client.get('/operations/simulator')
    assert response.status_code == 200

def test_simulator_post_calculation_a_greater_than_b(client, db_conn):
    response = client.post('/operations/simulator', data={
        'available_stock': '7',
        'tier_a': 'Premium',
        'qty_a': '10',
        'pri_a': 'Urgent',
        'deadline_a': '1 Hour',
        'tier_b': 'Standard',
        'qty_b': '5',
        'pri_b': 'Normal',
        'deadline_b': '6 Hours'
    })
    assert response.status_code == 200
    
    # Check rendered results
    html = response.get_data(as_text=True)
    assert "Final Decision" in html
    assert "7 units → Order A" in html # Order A wins and gets all 7 units (score_a should be higher)
    assert "0 units → Order B" in html
    assert "Order A shortage → 3 units" in html
    assert "Order B status → HOLD" in html

    # Check simulator decision and activity logs
    d_log = db_conn.execute("SELECT * FROM decision_logs WHERE decision_type='What-if Simulation'").fetchone()
    assert d_log is not None
    assert "Qty A=10" in d_log['reason']
    
    act_log = db_conn.execute("SELECT * FROM activity_logs WHERE action='Simulation Executed'").fetchone()
    assert act_log is not None

def test_simulator_post_calculation_b_greater_than_a(client, db_conn):
    # Setup data where Order B wins (Order B is Urgent/Premium/30 Mins, Order A is Low/Standard/24 Hours)
    response = client.post('/operations/simulator', data={
        'available_stock': '4',
        'tier_a': 'Standard',
        'qty_a': '10',
        'pri_a': 'Low',
        'deadline_a': '24 Hours',
        'tier_b': 'Premium',
        'qty_b': '3',
        'pri_b': 'Urgent',
        'deadline_b': '30 Minutes'
    })
    assert response.status_code == 200
    
    # B wins: gets 3 units. A gets remaining 1 unit.
    html = response.get_data(as_text=True)
    assert "3 units → Order B" in html
    assert "1 units → Order A" in html
    assert "Order A shortage → 9 units" in html
