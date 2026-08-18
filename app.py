
import os

from flask import Flask, redirect, url_for
from models import init_db
from routes.dashboard import dashboard_bp
from routes.inventory import inventory_bp
from routes.orders import orders_bp
from routes.picking import picking_bp
from routes.packing import packing_bp
from routes.dispatch import dispatch_bp
from routes.issues import issues_bp
from routes.operations import operations_bp

app = Flask(__name__)
app.config['DATABASE'] = os.environ.get('DATABASE_PATH', 'warehouse.db')
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'change-me-in-production')
app.secret_key = app.config['SECRET_KEY']
init_db(app.config['DATABASE'])

for bp in [dashboard_bp, inventory_bp, orders_bp, picking_bp, packing_bp, dispatch_bp, issues_bp, operations_bp]:
    app.register_blueprint(bp)

@app.context_processor
def inject_badge_counts():
    from models import get_db
    try:
        db = get_db()
        orders_count = db.execute("SELECT COUNT(*) FROM orders WHERE status NOT IN ('Dispatched')").fetchone()[0]
        low_stock_count = db.execute("SELECT COUNT(*) FROM products p JOIN inventory i ON p.id=i.product_id WHERE i.quantity-i.reserved-i.damaged <= p.reorder_level").fetchone()[0]
        picking_count = db.execute("SELECT COUNT(*) FROM picking_tasks WHERE status != 'Completed'").fetchone()[0]
        exceptions_count = db.execute("SELECT COUNT(*) FROM issues WHERE status = 'Open'").fetchone()[0]
        db.close()
    except Exception:
        orders_count, low_stock_count, picking_count, exceptions_count = 0, 0, 0, 0
    return {
        'orders_badge': orders_count,
        'inventory_badge': low_stock_count,
        'picking_badge': picking_count,
        'exceptions_badge': exceptions_count
    }

@app.route('/')
def index():
    return redirect(url_for('dashboard.index'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=False)
