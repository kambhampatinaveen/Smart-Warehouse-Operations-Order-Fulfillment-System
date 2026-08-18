from models import get_db
from services.inventory_service import allocate_item
from utils.helpers import log_activity, log_decision, create_notification

def allocate_order(order_id):
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    if not order:
        db.close()
        return []
    
    items = db.execute("SELECT * FROM order_items WHERE order_id=?", (order_id,)).fetchall()
    result = []
    
    # Track metrics for decision logs
    fully_allocated = True
    partially_allocated = False
    out_of_stock = True
    
    for item in items:
        remaining = item['quantity'] - item['allocated']
        product = db.execute("SELECT name FROM products WHERE id=?", (item['product_id'],)).fetchone()
        product_name = product['name'] if product else f"Product #{item['product_id']}"
        
        if remaining > 0:
            allocated = allocate_item(order_id, item['product_id'], remaining)
            new_allocated = item['allocated'] + allocated
            shortage = item['quantity'] - new_allocated
            
            result.append((item['product_id'], allocated, remaining))
            
            if new_allocated > 0:
                out_of_stock = False
            if shortage > 0:
                fully_allocated = False
                if new_allocated > 0:
                    partially_allocated = True
            
            # Log specific decision for this item allocation
            if shortage > 0:
                reason = f"Order #{order_id} ({order['calculated_priority']}) requested {item['quantity']} units of {product_name}, but only {new_allocated} units could be allocated."
                rec = f"Allocate {allocated} available units to Order #{order_id} because of its priority status. Hold other lower-priority demand."
                log_decision(
                    decision_type="Inventory Allocation Shortage",
                    entity_type="Order",
                    entity_id=order_id,
                    reason=reason,
                    recommendation=rec,
                    action_taken=f"Allocated {allocated} units, shortage of {shortage} units remains."
                )
                log_activity(
                    action="Partial Allocation",
                    entity="Order",
                    entity_id=order_id,
                    details=f"Allocated {allocated} units of {product_name}. Shortage of {shortage} units."
                )
                create_notification(f"Stock shortage for Order #{order_id} on {product_name}.", "Warning")
            else:
                log_decision(
                    decision_type="Inventory Allocation Success",
                    entity_type="Order",
                    entity_id=order_id,
                    reason=f"Sufficient stock available for {product_name}.",
                    recommendation=f"Proceed to Packing for Order #{order_id}.",
                    action_taken=f"Allocated all {item['quantity']} units."
                )
                log_activity(
                    action="Stock Allocated",
                    entity="Order",
                    entity_id=order_id,
                    details=f"Fully allocated {item['quantity']} units of {product_name}."
                )
                
    # Update order status based on allocation completeness
    new_status = 'Allocated'
    if out_of_stock:
        new_status = 'Out of Stock'
    elif not fully_allocated:
        new_status = 'Partially Allocated'
        
    db = get_db()
    db.execute('UPDATE orders SET status=? WHERE id=?', (new_status, order_id))
    db.commit()
    db.close()
    
    return result
