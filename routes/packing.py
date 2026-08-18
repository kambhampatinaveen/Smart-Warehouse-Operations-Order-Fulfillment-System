from flask import Blueprint,render_template,request,redirect,url_for
from models import get_db
from utils.helpers import log_activity, log_decision, create_notification

packing_bp=Blueprint('packing',__name__,url_prefix='/packing')

@packing_bp.route('/')
def index():
    db=get_db()
    tasks=db.execute("""
        SELECT pt.*, o.customer, o.priority, o.calculated_priority, w.name packer_name 
        FROM packing_tasks pt 
        JOIN orders o ON o.id=pt.order_id 
        LEFT JOIN workers w ON w.id=pt.packer_id
        ORDER BY pt.id
    """).fetchall()
    db.close()
    return render_template('packing/queue.html',tasks=tasks)

@packing_bp.route('/<int:task_id>/pass', methods=['POST'])
def pack_pass(task_id):
    db = get_db()
    task = db.execute('SELECT * FROM packing_tasks WHERE id=?', (task_id,)).fetchone()
    if not task:
        db.close()
        return redirect(url_for('packing.index'))
        
    order_id = task['order_id']
    
    # 1. Update packing task and order
    db.execute('UPDATE packing_tasks SET status="Completed", checked=1 WHERE id=?', (task_id,))
    db.execute('UPDATE orders SET status="Quality Passed" WHERE id=?', (order_id,))
    
    # 2. Insert quality check record
    db.execute("INSERT INTO quality_checks(order_id, status, notes) VALUES(?, 'Passed', 'Checklist items verified.')", (order_id,))
    
    # 3. Create dispatch record
    db.execute('INSERT OR IGNORE INTO dispatches(order_id, status) VALUES(?, "Ready")', (order_id,))
    
    # 4. Update worker workload
    if task['packer_id']:
        db.execute('UPDATE workers SET active_tasks=MAX(0, active_tasks-1) WHERE id=?', (task['packer_id'],))
        db.execute('UPDATE workers SET status="Available" WHERE id=? AND active_tasks=0', (task['packer_id'],))
        
    db.commit()
    db.close()
    
    log_activity(
        action="Quality Check Passed",
        entity="Order",
        entity_id=order_id,
        details="Order passed quality check and is ready for dispatch."
    )
    log_decision(
        decision_type="Quality Check",
        entity_type="Order",
        entity_id=order_id,
        reason="Operator verified all quality checklist criteria are satisfied.",
        recommendation="Passed. Create dispatch record.",
        action_taken="Order status set to 'Quality Passed' and ready for dispatch."
    )
    
    return redirect(url_for('packing.index'))

@packing_bp.route('/<int:task_id>/fail', methods=['POST'])
def pack_fail(task_id):
    db = get_db()
    task = db.execute('SELECT * FROM packing_tasks WHERE id=?', (task_id,)).fetchone()
    if not task:
        db.close()
        return redirect(url_for('packing.index'))
        
    order_id = task['order_id']
    issue_type = request.form.get('issue_type', 'Quality Failure')
    description = request.form.get('description', 'Failed quality check during packing.')
    
    # 1. Update packing task and order
    db.execute('UPDATE packing_tasks SET status="Failed" WHERE id=?', (task_id,))
    db.execute('UPDATE orders SET status="Exception" WHERE id=?', (order_id,))
    
    # 2. Insert quality check record
    db.execute("INSERT INTO quality_checks(order_id, status, notes) VALUES(?, 'Failed', ?)", (order_id, description))
    
    # 3. Insert issue exception
    db.execute("""
        INSERT INTO issues(order_id, issue_type, quantity, description, status) 
        VALUES(?, ?, 1, ?, 'Open')
    """, (order_id, issue_type, description))
    issue_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    
    # 4. Generate recommendation resolution
    rec = "Block dispatch and repeat quality check after correction."
    if issue_type == "Damaged":
        rec = "Replace damaged item from available stock."
    elif issue_type == "Missing Item":
        rec = "Search alternate warehouse location and create relocation/picking task."
    elif issue_type == "Wrong Item":
        rec = "Stop dispatch, quarantine incorrect item, and create re-picking task."
        
    db.execute("UPDATE issues SET resolution=? WHERE id=?", (rec, issue_id))
    
    # 5. Update worker workload
    if task['packer_id']:
        db.execute('UPDATE workers SET active_tasks=MAX(0, active_tasks-1) WHERE id=?', (task['packer_id'],))
        db.execute('UPDATE workers SET status="Available" WHERE id=? AND active_tasks=0', (task['packer_id'],))
        
    db.commit()
    db.close()
    
    log_activity(
        action="Quality Check Failed",
        entity="Order",
        entity_id=order_id,
        details=f"Quality check failed: {issue_type}. Created open issue."
    )
    log_decision(
        decision_type="Quality Check Failure",
        entity_type="Order",
        entity_id=order_id,
        reason=f"Failed quality check: {description}.",
        recommendation=rec,
        action_taken=f"Blocked dispatch and created open issue (ID: {issue_id})."
    )
    create_notification(f"Quality Check Failed for Order #{order_id} ({issue_type}).", "Critical")
    
    return redirect(url_for('packing.index'))
