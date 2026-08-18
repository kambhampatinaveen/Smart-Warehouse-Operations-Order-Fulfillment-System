from flask import Blueprint,render_template,request,redirect,url_for
from models import get_db
from services.inventory_service import inventory_rows,low_stock,update_stock
inventory_bp=Blueprint('inventory',__name__,url_prefix='/inventory')
@inventory_bp.route('/')
def index(): return render_template('inventory/list.html',items=inventory_rows())
@inventory_bp.route('/low-stock')
def low(): return render_template('inventory/low_stock.html',items=low_stock())
@inventory_bp.route('/adjust/<int:product_id>',methods=['POST'])
def adjust(product_id):
    update_stock(product_id,int(request.form['delta'])); return redirect(url_for('inventory.index'))
@inventory_bp.route('/add',methods=['GET','POST'])
def add():
    if request.method=='POST':
        db=get_db(); p=(request.form['sku'],request.form['name'],request.form['category'],request.form['location'],int(request.form['reorder_level']),int(request.form['reorder_qty']),float(request.form['price']))
        cur=db.execute('INSERT INTO products(sku,name,category,location,reorder_level,reorder_qty,price) VALUES(?,?,?,?,?,?,?)',p); db.execute('INSERT INTO inventory(product_id,quantity) VALUES(?,?)',(cur.lastrowid,int(request.form['quantity']))); db.commit(); db.close(); return redirect(url_for('inventory.index'))
    return render_template('inventory/add.html')

