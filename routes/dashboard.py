from flask import Blueprint, render_template
from models import get_db
from services.analytics_service import metrics

dashboard_bp=Blueprint('dashboard',__name__)

@dashboard_bp.route('/dashboard')
def index():
    m, statuses = metrics()
    
    db = get_db()
    
    # 1. Fetch active workers counts
    busy_workers = db.execute("SELECT COUNT(*) FROM workers WHERE status='Busy'").fetchone()[0]
    total_workers = db.execute("SELECT COUNT(*) FROM workers").fetchone()[0]
    available_workers = db.execute("SELECT COUNT(*) FROM workers WHERE status='Available'").fetchone()[0]
    
    # 2. Fetch queue bottlenecks
    picking_queue_count = db.execute("SELECT COUNT(*) FROM picking_tasks WHERE status != 'Completed'").fetchone()[0]
    packing_queue_count = db.execute("SELECT COUNT(*) FROM packing_tasks WHERE status != 'Completed'").fetchone()[0]
    bottlenecks_count = 0
    if picking_queue_count > 3: bottlenecks_count += 1
    if packing_queue_count > 3: bottlenecks_count += 1
    
    # 3. Dynamic Decision Center Recommendations
    decisions = []
    shortages = db.execute("""
        SELECT DISTINCT o.id, o.calculated_priority, p.name 
        FROM orders o 
        JOIN order_items oi ON oi.order_id=o.id 
        JOIN products p ON p.id=oi.product_id 
        JOIN inventory i ON i.product_id=p.id 
        WHERE o.status IN ('Created', 'Partially Allocated', 'Out of Stock') 
          AND (i.quantity - i.reserved - i.damaged) < (oi.quantity - oi.allocated)
    """).fetchall()
    for s in shortages:
        decisions.append({
            'severity': 'Critical',
            'problem': f"Order #{s['id']} has a stock shortage.",
            'reason': f"Insufficent available stock of '{s['name']}' in warehouse.",
            'recommendation': f"Allocate available stock to Order #{s['id']} because it has '{s['calculated_priority']}' priority. Hold lower-priority demand and create a shortage/backorder.",
            'link': f"/orders/{s['id']}"
        })
        
    out_of_stock = db.execute("""
        SELECT p.id, p.name 
        FROM products p 
        JOIN inventory i ON i.product_id=p.id 
        WHERE i.quantity = 0
    """).fetchall()
    for oos in out_of_stock:
        decisions.append({
            'severity': 'Critical',
            'problem': f"'{oos['name']}' is out of stock.",
            'reason': "Total physical quantity is zero.",
            'recommendation': "Create a replenishment request immediately.",
            'link': "/inventory/"
        })
        
    if picking_queue_count > 3:
        decisions.append({
            'severity': 'High',
            'problem': "Picking queue is overloaded.",
            'reason': f"There are {picking_queue_count} pending picking tasks in the queue.",
            'recommendation': "Assign another available picker.",
            'link': "/picking/"
        })
        
    if packing_queue_count > 3:
        decisions.append({
            'severity': 'Medium',
            'problem': "Packing queue has multiple waiting orders.",
            'reason': f"There are {packing_queue_count} pending packing tasks in the queue.",
            'recommendation': "Assign available packer.",
            'link': "/packing/"
        })
        
    # 4. Fetch critical orders counts
    critical_orders_count = db.execute("SELECT COUNT(*) FROM orders WHERE calculated_priority='Critical' AND status NOT IN ('Dispatched')").fetchone()[0]
    
    # 5. Fetch priority breakdown overview counts
    p_counts = {'Critical': 0, 'High': 0, 'Normal': 0, 'Low': 0}
    p_rows = db.execute("""
        SELECT calculated_priority, COUNT(*) c 
        FROM orders 
        WHERE status NOT IN ('Dispatched') 
        GROUP BY calculated_priority
    """).fetchall()
    for r in p_rows:
        cp = r['calculated_priority']
        if cp in p_counts:
            p_counts[cp] = r['c']
            
    # 6. Fetch Top Priority Order
    top_order = db.execute("""
        SELECT * FROM orders 
        WHERE status NOT IN ('Dispatched') 
        ORDER BY priority_score DESC, id DESC 
        LIMIT 1
    """).fetchone()
    
    top_priority_reason = ""
    if top_order:
        top_priority_reason = f"Requested priority: {top_order['requested_priority'] or top_order['priority']} · Customer Tier: {top_order['customer_tier']} · SLA Urgency: +{top_order['priority_score'] - top_order['waiting_time_score'] - top_order['stock_risk_score'] - (40 if (top_order['requested_priority'] or top_order['priority']) == 'Urgent' else 30 if (top_order['requested_priority'] or top_order['priority']) == 'High' else 20 if (top_order['requested_priority'] or top_order['priority']) == 'Normal' else 10) - (10 if top_order['customer_tier'] == 'Premium' else 3)}pts · Stock Risk: +{top_order['stock_risk_score']}pts."
        
    # 7. Pipeline stage counts for Order Pipeline visualization (Screenshot layout)
    pipe_counts = {
        'Created': db.execute("SELECT COUNT(*) FROM orders WHERE status='Created'").fetchone()[0],
        'Allocated': db.execute("SELECT COUNT(*) FROM orders WHERE status='Allocated'").fetchone()[0],
        'Picking': db.execute("SELECT COUNT(*) FROM orders WHERE status='Picking'").fetchone()[0],
        'Packing': db.execute("SELECT COUNT(*) FROM orders WHERE status='Packing'").fetchone()[0],
        'QC': db.execute("SELECT COUNT(*) FROM orders WHERE status='Quality Passed'").fetchone()[0],
        'Ready': db.execute("SELECT COUNT(*) FROM dispatches WHERE status='Ready'").fetchone()[0],
        'Dispatched': db.execute("SELECT COUNT(*) FROM dispatches WHERE status='Dispatched'").fetchone()[0]
    }
    
    # Helper stats mapping directly to the screenshot
    total_active = db.execute("SELECT COUNT(*) FROM orders WHERE status != 'Dispatched'").fetchone()[0]
    pending_fulfillment = db.execute("SELECT COUNT(*) FROM orders WHERE status IN ('Allocated', 'Picking', 'Packing')").fetchone()[0]
    low_stock_skus = db.execute("SELECT COUNT(*) FROM products p JOIN inventory i ON p.id=i.product_id WHERE i.quantity-i.reserved-i.damaged <= p.reorder_level").fetchone()[0]
    open_exceptions = db.execute("SELECT COUNT(*) FROM issues WHERE status='Open'").fetchone()[0]
    
    db.close()
    
    # Add new values to metrics
    m['busy_workers'] = busy_workers
    m['bottlenecks'] = bottlenecks_count
    m['critical_orders'] = critical_orders_count
    
    import datetime
    updated_time = datetime.datetime.now().strftime("%I:%M %p")
    
    return render_template('dashboard.html', metrics=m, statuses=statuses, decisions=decisions,
                           priority_counts=p_counts, top_order=top_order, top_priority_reason=top_priority_reason,
                           pipe_counts=pipe_counts, total_active=total_active, pending_fulfillment=pending_fulfillment,
                           low_stock_skus=low_stock_skus, open_exceptions=open_exceptions,
                           total_workers=total_workers, available_workers=available_workers,
                           updated_time=updated_time)
