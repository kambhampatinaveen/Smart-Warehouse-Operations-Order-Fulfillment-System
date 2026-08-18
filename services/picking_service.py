from models import get_db
from utils.helpers import log_activity, log_decision

def queue():
    db=get_db(); rows=db.execute('''SELECT t.*,o.customer,o.priority,o.priority_score, o.calculated_priority FROM picking_tasks t JOIN orders o ON o.id=t.order_id ORDER BY o.priority_score DESC,t.id''').fetchall(); db.close(); return rows

def create_task(order_id):
    db = get_db()
    # Find picker with lowest workload
    pickers = db.execute("SELECT * FROM workers WHERE role='Picker' ORDER BY active_tasks ASC, id ASC").fetchall()
    
    assigned_picker = None
    if pickers:
        # Prefer available pickers, then busy ones with lowest workload
        avail = [p for p in pickers if p['status'] == 'Available']
        assigned_picker = avail[0] if avail else pickers[0]
        
    if assigned_picker:
        # Assign picker
        db.execute("UPDATE workers SET active_tasks=active_tasks+1, status='Busy' WHERE id=?", (assigned_picker['id'],))
        db.execute("INSERT INTO picking_tasks(order_id, worker, worker_id, started_at) VALUES(?,?,?,CURRENT_TIMESTAMP)", 
                   (order_id, assigned_picker['name'], assigned_picker['id']))
        db.execute('UPDATE orders SET status="Picking" WHERE id=?', (order_id,))
        db.commit()
        db.close()
        
        log_activity(
            action="Worker Assigned",
            entity="Order",
            entity_id=order_id,
            details=f"Assigned picker {assigned_picker['name']} to picking task."
        )
        log_decision(
            decision_type="Worker Assignment",
            entity_type="Picking Task",
            entity_id=order_id,
            reason=f"Picker {assigned_picker['name']} has the lowest active workload ({assigned_picker['active_tasks']} tasks).",
            recommendation=f"Assign {assigned_picker['name']} to order #{order_id} picking task.",
            action_taken=f"Picker assigned and active task workload increased."
        )
    else:
        # Fallback if no pickers configured
        db.execute("INSERT INTO picking_tasks(order_id, worker, started_at) VALUES(?, 'Unassigned', CURRENT_TIMESTAMP)", (order_id,))
        db.execute('UPDATE orders SET status="Picking" WHERE id=?', (order_id,))
        db.commit()
        db.close()

def complete(task_id):
    db = get_db()
    task = db.execute('SELECT * FROM picking_tasks WHERE id=?', (task_id,)).fetchone()
    if not task:
        db.close()
        return
        
    db.execute('UPDATE picking_tasks SET status="Completed",completed_at=CURRENT_TIMESTAMP WHERE id=?', (task_id,))
    db.execute('UPDATE order_items SET picked=allocated WHERE order_id=?', (task['order_id'],))
    db.execute('UPDATE orders SET status="Packing" WHERE id=?', (task['order_id'],))
    
    # Workload updates for picker
    if task['worker_id']:
        db.execute('UPDATE workers SET active_tasks=MAX(0, active_tasks-1) WHERE id=?', (task['worker_id'],))
        db.execute('UPDATE workers SET status="Available" WHERE id=? AND active_tasks=0', (task['worker_id'],))
        
    # Assign packer with lowest workload
    packers = db.execute("SELECT * FROM workers WHERE role='Packer' ORDER BY active_tasks ASC, id ASC").fetchall()
    assigned_packer = packers[0] if packers else None
    
    if assigned_packer:
        db.execute("UPDATE workers SET active_tasks=active_tasks+1, status='Busy' WHERE id=?", (assigned_packer['id'],))
        db.execute("INSERT INTO packing_tasks(order_id, packer_id) VALUES(?, ?)", (task['order_id'], assigned_packer['id']))
    else:
        db.execute("INSERT INTO packing_tasks(order_id) VALUES(?)", (task['order_id'],))
        
    db.commit()
    db.close()
    
    log_activity(
        action="Picking Completed",
        entity="Order",
        entity_id=task['order_id'],
        details=f"Picking task completed by worker. Routed to Packing."
    )
    if assigned_packer:
        log_activity(
            action="Worker Assigned",
            entity="Order",
            entity_id=task['order_id'],
            details=f"Assigned packer {assigned_packer['name']} to packing task."
        )
