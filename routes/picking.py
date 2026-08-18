from flask import Blueprint,render_template,redirect,url_for,request
from services.picking_service import queue,complete,create_task
picking_bp=Blueprint('picking',__name__,url_prefix='/picking')
@picking_bp.route('/')
def index(): return render_template('picking/queue.html',tasks=queue())
@picking_bp.route('/<int:task_id>/complete',methods=['POST'])
def done(task_id): complete(task_id); return redirect(url_for('picking.index'))

@picking_bp.route('/start', methods=['POST'])
def start():
    order_id = int(request.form['order_id'])
    create_task(order_id)
    return redirect(url_for('picking.index'))
