from flask import Blueprint,render_template,request,redirect,url_for,flash
from models import get_db
from services.priority_service import score
from services.allocation_service import allocate_order
from services.picking_service import create_task
orders_bp=Blueprint('orders',__name__,url_prefix='/orders')
@orders_bp.route('/')
def index():
    db=get_db(); orders=db.execute('SELECT * FROM orders ORDER BY priority_score DESC,id DESC').fetchall(); db.close(); return render_template('orders/list.html',orders=orders)
@orders_bp.route('/create',methods=['GET','POST'])
def create():
    import datetime
    from services.priority_service import calculate_priority_score
    from utils.helpers import log_activity
    
    db=get_db()
    products=db.execute('SELECT * FROM products').fetchall()
    
    if request.method=='POST':
        customer = request.form['customer']
        pr = request.form['priority']
        address = request.form['address']
        tier = request.form.get('customer_tier', 'Standard')
        sla_hours = float(request.form.get('sla_hours', 24.0))
        
        # Calculate deadline
        now = datetime.datetime.now()
        deadline = (now + datetime.timedelta(hours=sla_hours)).isoformat()
        
        cur = db.execute("""
            INSERT INTO orders(customer, priority, status, address, requested_priority, calculated_priority, customer_tier, deadline, sla_hours) 
            VALUES(?,?,?,?,?,?,?,?,?)
        """, (customer, pr, 'Created', address, pr, pr, tier, deadline, sla_hours))
        
        oid = cur.lastrowid
        db.execute('INSERT INTO order_items(order_id,product_id,quantity) VALUES(?,?,?)',(oid,int(request.form['product_id']),int(request.form['quantity'])))
        db.commit()
        db.close()
        
        # Log activity
        log_activity(
            action="Order Created",
            entity="Order",
            entity_id=oid,
            details=f"Customer: {customer}, Tier: {tier}, SLA: {sla_hours} hours."
        )
        
        # Calculate priority right away
        calculate_priority_score(oid)
        
        return redirect(url_for('orders.details',order_id=oid))
        
    db.close()
    return render_template('orders/create.html',products=products)

@orders_bp.route('/<int:order_id>')
def details(order_id):
    import datetime
    from services.priority_service import calculate_priority_score
    breakdown = calculate_priority_score(order_id)
    
    db=get_db()
    order=db.execute('SELECT * FROM orders WHERE id=?',(order_id,)).fetchone()
    if not order:
        db.close()
        return redirect(url_for('orders.index'))
        
    items=db.execute("""
        SELECT oi.*, p.name, p.sku, p.location, i.quantity stock, i.reserved, i.damaged 
        FROM order_items oi 
        JOIN products p ON p.id=oi.product_id 
        JOIN inventory i ON i.product_id=p.id 
        WHERE order_id=?
    """,(order_id,)).fetchall()
    
    # Calculate SLA urgency risk
    now = datetime.datetime.now()
    sla_risk = "Safe"
    time_remaining = "No Deadline"
    if order['deadline']:
        try:
            deadline = datetime.datetime.fromisoformat(order['deadline'].replace('Z', ''))
            diff = (deadline - now).total_seconds()
            if diff < 0:
                sla_risk = "Overdue"
                time_remaining = "Passed"
            elif diff < 1800:
                sla_risk = "Critical"
                time_remaining = f"{int(diff/60)} mins left"
            elif diff < 3600:
                sla_risk = "Warning"
                time_remaining = f"{int(diff/60)} mins left"
            else:
                sla_risk = "Safe"
                time_remaining = f"{diff/3600:.1f} hours left"
        except Exception:
            pass
            
    # 1. Generate optimized picking route (Section 10)
    locations = sorted(list(set([item['location'] for item in items if item['location']])))
    picking_route = " → ".join(locations) + " → PACK" if locations else "No items to pick"
    
    # 2. Fetch order timeline (Section 6)
    timeline = db.execute("SELECT * FROM activity_logs WHERE entity='Order' AND entity_id=? ORDER BY id ASC", (order_id,)).fetchall()
    
    # 3. Fetch decision logs (Section 7)
    decisions = db.execute("SELECT * FROM decision_logs WHERE entity_type='Order' AND entity_id=? ORDER BY id DESC", (order_id,)).fetchall()
    
    # 4. Fetch open exceptions
    exceptions = db.execute("SELECT * FROM issues WHERE order_id=? ORDER BY id DESC", (order_id,)).fetchall()
    
    # 5. Fetch quality checks
    quality_check = db.execute("SELECT * FROM quality_checks WHERE order_id=?", (order_id,)).fetchone()
    
    db.close()
    return render_template('orders/details.html', order=order, items=items, picking_route=picking_route, 
                           timeline=timeline, decisions=decisions, exceptions=exceptions, quality_check=quality_check,
                           sla_risk=sla_risk, time_remaining=time_remaining, breakdown=breakdown)

@orders_bp.route('/<int:order_id>/recalculate', methods=['POST'])
def recalculate(order_id):
    from services.priority_service import calculate_priority_score
    calculate_priority_score(order_id)
    flash(f"Priority score for Order #{order_id} successfully recalculated!", "success")
    return redirect(url_for('orders.details', order_id=order_id))

@orders_bp.route('/<int:order_id>/allocate',methods=['POST'])
def allocate(order_id): 
    allocate_order(order_id)
    return redirect(url_for('orders.details',order_id=order_id))

@orders_bp.route('/<int:order_id>/pack-order',methods=['POST'])
def pack_order(order_id):
    db=get_db()
    db.execute('INSERT INTO packing_tasks(order_id) VALUES(?)',(order_id,))
    db.execute('UPDATE orders SET status="Packing" WHERE id=?',(order_id,))
    db.commit(); db.close()
    return redirect(url_for('packing.index'))
