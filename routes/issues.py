from flask import Blueprint,render_template,request,redirect,url_for
from models import get_db
issues_bp=Blueprint('issues',__name__,url_prefix='/issues')
@issues_bp.route('/')
def index():
 db=get_db(); issues=db.execute('''SELECT i.*,o.customer,p.name product FROM issues i LEFT JOIN orders o ON o.id=i.order_id LEFT JOIN products p ON p.id=i.product_id ORDER BY i.id DESC''').fetchall(); orders=db.execute('SELECT id,customer FROM orders').fetchall(); products=db.execute('SELECT id,name FROM products').fetchall(); db.close(); return render_template('issues/list.html',issues=issues,orders=orders,products=products)
@issues_bp.route('/add',methods=['POST'])
def add():
 db=get_db(); db.execute('INSERT INTO issues(order_id,product_id,issue_type,quantity,description) VALUES(?,?,?,?,?)',(request.form.get('order_id') or None,request.form.get('product_id') or None,request.form['issue_type'],int(request.form['quantity']),request.form['description'])); db.commit(); db.close(); return redirect(url_for('issues.index'))
@issues_bp.route('/<int:issue_id>/resolve',methods=['POST'])
def resolve(issue_id):
 db=get_db(); db.execute('UPDATE issues SET status="Resolved",resolution=? WHERE id=?',(request.form['resolution'],issue_id)); db.commit(); db.close(); return redirect(url_for('issues.index'))
