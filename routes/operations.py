import datetime
from flask import Blueprint, render_template, request
from utils.helpers import log_activity, log_decision

operations_bp = Blueprint('operations', __name__, url_prefix='/operations')

@operations_bp.route('/simulator', methods=['GET', 'POST'])
def simulator():
    from services.priority_service import compute_priority_score_raw
    result = None
    if request.method == 'POST':
        # Retrieve form data
        available_stock = int(request.form.get('available_stock', 7))
        
        # Order A
        tier_a = request.form.get('tier_a', 'Premium')
        qty_a = int(request.form.get('qty_a', 10))
        pri_a = request.form.get('pri_a', 'Urgent')
        deadline_a = request.form.get('deadline_a', '1 Hour')
        
        # Order B
        tier_b = request.form.get('tier_b', 'Standard')
        qty_b = int(request.form.get('qty_b', 5))
        pri_b = request.form.get('pri_b', 'Normal')
        deadline_b = request.form.get('deadline_b', '6 Hours')
        
        # Map deadline strings to hours for priority calculations
        deadline_map = {
            '30 Minutes': 0.4,
            '1 Hour': 0.9,
            '2 Hours': 1.9,
            '4 Hours': 3.9,
            '6 Hours': 6.0,
            '24 Hours': 23.9
        }
        hours_a = deadline_map.get(deadline_a, 1.9)
        hours_b = deadline_map.get(deadline_b, 6.0)
        
        # Fixed waiting time offsets to mirror user examples
        waiting_a = 1.0  # +2 points
        waiting_b = 10.0 # +20 points
        
        # Compute scores using unified engine
        breakdown_a = compute_priority_score_raw(pri_a, tier_a, hours_a, waiting_a, qty_a, available_stock)
        breakdown_b = compute_priority_score_raw(pri_b, tier_b, hours_b, waiting_b, qty_b, available_stock)
        
        score_a = breakdown_a['final_score']
        score_b = breakdown_b['final_score']
        priority_a = breakdown_a['calc_priority']
        priority_b = breakdown_b['calc_priority']
        
        # Simulate allocation decision based on calculated score
        if score_a >= score_b:
            alloc_a = min(qty_a, available_stock)
            shortage_a = qty_a - alloc_a
            remaining_stock = max(0, available_stock - alloc_a)
            alloc_b = min(qty_b, remaining_stock)
            shortage_b = qty_b - alloc_b
            
            decision_a = "ALLOCATE AVAILABLE STOCK TO ORDER A" if alloc_a > 0 else "HOLD"
            reason_a = "Order A has the highest calculated priority and has insufficient stock."
            decision_b = "ALLOCATE AVAILABLE STOCK TO ORDER B" if alloc_b > 0 else "HOLD"
            reason_b = "Available inventory has been allocated to the higher-priority Order A." if alloc_b == 0 else "Remaining inventory allocated to Order B."
        else:
            alloc_b = min(qty_b, available_stock)
            shortage_b = qty_b - alloc_b
            remaining_stock = max(0, available_stock - alloc_b)
            alloc_a = min(qty_a, remaining_stock)
            shortage_a = qty_a - alloc_a
            
            decision_b = "ALLOCATE AVAILABLE STOCK TO ORDER B" if alloc_b > 0 else "HOLD"
            reason_b = "Order B has the highest calculated priority and has insufficient stock."
            decision_a = "ALLOCATE AVAILABLE STOCK TO ORDER A" if alloc_a > 0 else "HOLD"
            reason_a = "Available inventory has been allocated to the higher-priority Order B." if alloc_a == 0 else "Remaining inventory allocated to Order A."
            
        explanation = (
            f"Final Decision:\n"
            f"- {alloc_a} units → Order A\n"
            f"- {alloc_b} units → Order B\n"
            f"- Order A shortage → {shortage_a} units\n"
            f"- Order B status → {'HOLD' if alloc_b == 0 else 'Shortage: ' + str(shortage_b) + ' units'}"
        )
        
        result = {
            'available_stock': available_stock,
            'tier_a': tier_a,
            'qty_a': qty_a,
            'pri_a': pri_a,
            'deadline_a': deadline_a,
            'score_a': score_a,
            'priority_a': priority_a.upper(),
            'alloc_a': alloc_a,
            'shortage_a': shortage_a,
            'decision_a': decision_a,
            'reason_a': reason_a,
            
            'tier_b': tier_b,
            'qty_b': qty_b,
            'pri_b': pri_b,
            'deadline_b': deadline_b,
            'score_b': score_b,
            'priority_b': priority_b.upper(),
            'alloc_b': alloc_b,
            'shortage_b': shortage_b,
            'decision_b': decision_b,
            'reason_b': reason_b,
            
            'explanation': explanation
        }
        
        # Log simulator execution (explainable decision)
        log_decision(
            decision_type="What-if Simulation",
            entity_type="Simulation",
            reason=f"User ran simulation: Qty A={qty_a}, Qty B={qty_b}, Stock={available_stock}, Score A={score_a}, Score B={score_b}",
            recommendation=explanation,
            action_taken="Simulated allocation strategy displayed to operator"
        )
        log_activity(
            action="Simulation Executed",
            details=f"Ran simulator with scores {score_a} vs {score_b}"
        )
        
    return render_template('operations/simulator.html', result=result)
