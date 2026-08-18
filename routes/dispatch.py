from flask import Blueprint,render_template,request,redirect,url_for,flash
from models import get_db
from utils.helpers import log_activity, log_decision, create_notification

dispatch_bp=Blueprint('dispatch',__name__,url_prefix='/dispatch')

@dispatch_bp.route('/')
def index():
    db=get_db()
    rows=db.execute("""
        SELECT d.*, o.customer, o.priority, o.calculated_priority, o.status order_status 
        FROM dispatches d 
        JOIN orders o ON o.id=d.order_id 
        ORDER BY d.id DESC
    """).fetchall()
    db.close()
    return render_template('dispatch/tracking.html',rows=rows)

@dispatch_bp.route('/<int:dispatch_id>/ship',methods=['POST'])
def ship(dispatch_id):
    db = get_db()
    d = db.execute('SELECT order_id FROM dispatches WHERE id=?', (dispatch_id,)).fetchone()
    if not d:
        db.close()
        return redirect(url_for('dispatch.index'))
        
    order_id = d['order_id']
    
    # Dispatch Gate Check 1: Open Exceptions
    open_exceptions = db.execute("SELECT COUNT(*) FROM issues WHERE order_id=? AND status='Open'", (order_id,)).fetchone()[0]
    # Dispatch Gate Check 2: Quality Check
    qc = db.execute("SELECT status FROM quality_checks WHERE order_id=?", (order_id,)).fetchone()
    qc_passed = qc and qc['status'] == 'Passed'
    
    if open_exceptions > 0:
        db.close()
        flash(f"Dispatch Blocked: Order #{order_id} has {open_exceptions} unresolved exceptions.", "danger")
        log_decision(
            decision_type="Dispatch Disapproval",
            entity_type="Order",
            entity_id=order_id,
            reason=f"Order has {open_exceptions} unresolved exceptions/issues.",
            recommendation="Block dispatch. Resolve exceptions in Exceptions Log first.",
            action_taken="Dispatch blocked at gate."
        )
        return redirect(url_for('dispatch.index'))
        
    if not qc_passed:
        db.close()
        flash(f"Dispatch Blocked: Order #{order_id} has not passed final quality check.", "danger")
        log_decision(
            decision_type="Dispatch Disapproval",
            entity_type="Order",
            entity_id=order_id,
            reason="Order has no 'Passed' quality check record.",
            recommendation="Block dispatch. Complete packing and quality check validation.",
            action_taken="Dispatch blocked at gate."
        )
        return redirect(url_for('dispatch.index'))
        
    # Proceed with Dispatch
    db.execute('UPDATE dispatches SET status="Dispatched",carrier=?,tracking=?,dispatched_at=CURRENT_TIMESTAMP WHERE id=?', 
               (request.form['carrier'], request.form['tracking'], dispatch_id))
    db.execute('UPDATE orders SET status="Dispatched" WHERE id=?', (order_id,))
    
    items = db.execute('SELECT product_id, allocated FROM order_items WHERE order_id=?', (order_id,)).fetchall()
    for i in items:
        db.execute('UPDATE inventory SET quantity=quantity-?, reserved=reserved-? WHERE product_id=?', 
                   (i['allocated'], i['allocated'], i['product_id']))
        
    db.commit()
    db.close()
    
    log_activity(
        action="Order Dispatched",
        entity="Order",
        entity_id=order_id,
        details=f"Shipped via {request.form['carrier']} (Tracking: {request.form['tracking']})."
    )
    log_activity(
        action="Inventory Adjusted",
        entity="Order",
        entity_id=order_id,
        details="Decreased physical and reserved inventory stock upon dispatch."
    )
    log_decision(
        decision_type="Order Dispatch Approval",
        entity_type="Order",
        entity_id=order_id,
        reason="Quality check passed and no open exceptions found.",
        recommendation="Approved for dispatch. Update inventory.",
        action_taken="Order dispatched, stock levels decremented."
    )
    
    flash(f"Order #{order_id} has been successfully dispatched!", "success")
    return redirect(url_for('dispatch.index'))
