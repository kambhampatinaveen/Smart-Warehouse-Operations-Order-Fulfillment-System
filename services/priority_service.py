import datetime
from models import get_db
from utils.helpers import log_decision, log_activity

SCORES={'Urgent':100,'High':75,'Normal':50,'Low':25}
def score(priority): return SCORES.get(priority,50)

def recommendation(order):
    return f"{order['calculated_priority']} priority: place this order at position {1 if order['calculated_priority'] in ('Critical','High') else 3} in the fulfillment queue."

def compute_priority_score_raw(req_pri, tier, deadline_hours, hours_waiting, required_qty, available_stock):
    # 1. Requested Priority
    pri_points = {'Urgent': 40, 'High': 30, 'Normal': 20, 'Low': 10}.get(req_pri, 20)
    
    # 2. Customer Tier
    tier_points = 10 if tier == 'Premium' else 3
    
    # 3. SLA / Deadline Urgency
    sla_points = 5
    if deadline_hours is not None:
        if deadline_hours < 0:
            sla_points = 60
        elif deadline_hours < 0.5:  # 30 mins
            sla_points = 50
        elif deadline_hours < 1.0:  # 1 hour
            sla_points = 40
        elif deadline_hours < 2.0:  # 2 hours
            sla_points = 30
        elif deadline_hours < 4.0:  # 4 hours
            sla_points = 20
        else:
            sla_points = 5
            
    # 4. Waiting Time
    waiting_points = min(20, int(hours_waiting * 2))
    
    # 5. Stock Risk
    stock_risk_points = 0
    if available_stock < required_qty:
        stock_risk_points += 10
        if available_stock == 0:
            stock_risk_points += 10
            
    raw_score = pri_points + tier_points + sla_points + waiting_points + stock_risk_points
    final_score = min(100, raw_score)
    
    # Classification: 90-100 Critical, 75-89 High, 50-74 Normal, 0-49 Low
    if final_score >= 90:
        calc_priority = 'Critical'
    elif final_score >= 75:
        calc_priority = 'High'
    elif final_score >= 50:
        calc_priority = 'Normal'
    else:
        calc_priority = 'Low'
        
    return {
        'pri_points': pri_points,
        'tier_points': tier_points,
        'sla_points': sla_points,
        'waiting_points': waiting_points,
        'stock_risk_points': stock_risk_points,
        'final_score': final_score,
        'calc_priority': calc_priority
    }

def calculate_priority_score(order_id):
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    if not order:
        db.close()
        return None
    
    req_pri = order['requested_priority'] or order['priority'] or 'Normal'
    tier = order['customer_tier'] or 'Standard'
    
    # Calculate deadline hours
    deadline_str = order['deadline']
    deadline_hours = 24.0
    now = datetime.datetime.now()
    if deadline_str:
        try:
            deadline = datetime.datetime.fromisoformat(deadline_str.replace('Z', ''))
            deadline_hours = (deadline - now).total_seconds() / 3600.0
        except Exception:
            pass
            
    # Calculate waiting hours
    created_at_str = order['created_at']
    hours_waiting = 0.0
    if created_at_str:
        try:
            created_at = datetime.datetime.fromisoformat(created_at_str.replace('Z', ''))
            hours_waiting = (now - created_at).total_seconds() / 3600.0
        except Exception:
            pass
            
    # Calculate stock levels
    items = db.execute("""
        SELECT oi.quantity, i.quantity stock, i.reserved, i.damaged 
        FROM order_items oi 
        JOIN inventory i ON i.product_id=oi.product_id 
        WHERE oi.order_id=?
    """, (order_id,)).fetchall()
    
    required_qty = 0
    available_stock = 99999
    if items:
        required_qty = items[0]['quantity']
        available_stock = max(0, items[0]['stock'] - items[0]['reserved'] - items[0]['damaged'])
        
    res = compute_priority_score_raw(req_pri, tier, deadline_hours, hours_waiting, required_qty, available_stock)
    
    final_score = res['final_score']
    calc_priority = res['calc_priority']
    waiting_points = res['waiting_points']
    stock_risk_points = res['stock_risk_points']
    pri_points = res['pri_points']
    tier_points = res['tier_points']
    sla_points = res['sla_points']
    
    # Update order in DB
    db.execute("""
        UPDATE orders 
        SET priority_score=?, calculated_priority=?, 
            waiting_time_score=?, stock_risk_score=?,
            priority=?
        WHERE id=?
    """, (final_score, calc_priority, waiting_points, stock_risk_points, calc_priority, order_id))
    db.commit()
    db.close()
    
    # Log calculation to Decision Log
    reason = f"Requested priority: {req_pri} ({pri_points}pts). Tier: {tier} ({tier_points}pts). SLA Urgency: +{sla_points}. Waiting Time: +{waiting_points}. Stock Risk: +{stock_risk_points}."
    rec = f"Order #{order_id} Priority score is calculated as {final_score}/100. Categorized as {calc_priority}."
    log_decision(
        decision_type="Priority Calculation",
        entity_type="Order",
        entity_id=order_id,
        reason=reason,
        recommendation=rec,
        action_taken=f"Categorized as {calc_priority}"
    )
    log_activity(
        action="Priority Calculated",
        entity="Order",
        entity_id=order_id,
        details=f"Calculated priority score {final_score}/100 ({calc_priority})"
    )
    
    return res
