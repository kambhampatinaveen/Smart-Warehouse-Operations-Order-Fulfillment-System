import datetime
from services.priority_service import compute_priority_score_raw, calculate_priority_score

def test_compute_priority_score_raw():
    # Test cases mapping inputs to expected scoring outputs
    # 1. Urgent priority, Premium tier, deadline < 30m, hours waiting, stock shortage
    # pri_points(40) + tier_points(10) + sla_points(50) + waiting_points(min(20, 2*2)) + stock_risk(20 since stock=0)
    # Sum: 40 + 10 + 50 + 4 + 20 = 124 -> capped at 100, Calc priority: Critical
    res = compute_priority_score_raw(
        req_pri='Urgent',
        tier='Premium',
        deadline_hours=0.4,
        hours_waiting=2.0,
        required_qty=10,
        available_stock=0
    )
    assert res['final_score'] == 100
    assert res['calc_priority'] == 'Critical'
    assert res['pri_points'] == 40
    assert res['tier_points'] == 10
    assert res['sla_points'] == 50
    assert res['waiting_points'] == 4
    assert res['stock_risk_points'] == 20

    # 2. Low priority, Standard tier, deadline > 4h, waiting 0h, sufficient stock
    # pri_points(10) + tier_points(3) + sla_points(5) + waiting_points(0) + stock_risk(0)
    # Sum: 10 + 3 + 5 + 0 + 0 = 18 -> Low
    res = compute_priority_score_raw(
        req_pri='Low',
        tier='Standard',
        deadline_hours=5.0,
        hours_waiting=0.0,
        required_qty=5,
        available_stock=10
    )
    assert res['final_score'] == 18
    assert res['calc_priority'] == 'Low'

def test_calculate_priority_score(db_conn):
    # Insert a dummy product and inventory
    db_conn.execute("INSERT INTO products(id, sku, name) VALUES(1, 'SKU-99', 'Test Prod')")
    db_conn.execute("INSERT INTO inventory(product_id, quantity, reserved, damaged) VALUES(1, 10, 0, 0)")
    
    # Insert an order with deadline and created_at
    now = datetime.datetime.now()
    deadline = (now + datetime.timedelta(hours=1)).isoformat()
    created_at = (now - datetime.timedelta(hours=3)).isoformat()
    
    db_conn.execute("""
        INSERT INTO orders(id, customer, requested_priority, customer_tier, deadline, created_at, status)
        VALUES(101, 'Test Cust', 'High', 'Premium', ?, ?, 'Created')
    """, (deadline, created_at))
    db_conn.execute("INSERT INTO order_items(order_id, product_id, quantity) VALUES(101, 1, 5)")
    db_conn.commit()
    
    res = calculate_priority_score(101)
    assert res is not None
    assert res['calc_priority'] in ['Critical', 'High', 'Normal', 'Low']
    
    # Verify DB was updated
    order = db_conn.execute("SELECT * FROM orders WHERE id=101").fetchone()
    assert order['priority_score'] == res['final_score']
    assert order['calculated_priority'] == res['calc_priority']
    assert order['waiting_time_score'] == res['waiting_points']
    assert order['stock_risk_score'] == res['stock_risk_points']
    assert order['priority'] == res['calc_priority']
    
    # Check decision log was created
    d_log = db_conn.execute("SELECT * FROM decision_logs WHERE entity_id=101").fetchone()
    assert d_log is not None
    assert "Priority Calculation" in d_log['decision_type']

def test_calculate_priority_score_nonexistent(db_conn):
    res = calculate_priority_score(9999)
    assert res is None
