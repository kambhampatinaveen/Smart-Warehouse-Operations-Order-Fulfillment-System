import os
import sqlite3
from pathlib import Path

# Render's filesystem is writable but ephemeral. Keep the default behavior
# unchanged for local development while allowing a persistent disk/path to be
# supplied later through DATABASE_PATH.
DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / 'warehouse.db'
DB_PATH = Path(os.environ.get('DATABASE_PATH', str(DEFAULT_DB_PATH))).expanduser()
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn

def init_db(_ignored=None):
    conn = get_db()
    
    # 1. Create all tables if they do not exist
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT, sku TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
        category TEXT, location TEXT, reorder_level INTEGER DEFAULT 10, reorder_qty INTEGER DEFAULT 50,
        price REAL DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        daily_demand REAL DEFAULT 2.0, lead_time_days INTEGER DEFAULT 7
    );
    CREATE TABLE IF NOT EXISTS inventory (
        id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER UNIQUE NOT NULL,
        quantity INTEGER DEFAULT 0, reserved INTEGER DEFAULT 0, damaged INTEGER DEFAULT 0,
        FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT, customer TEXT NOT NULL, priority TEXT DEFAULT 'Normal',
        priority_score INTEGER DEFAULT 0, status TEXT DEFAULT 'Created', address TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        requested_priority TEXT DEFAULT 'Normal', calculated_priority TEXT DEFAULT 'Normal',
        customer_tier TEXT DEFAULT 'Standard', deadline TEXT, sla_hours REAL DEFAULT 24.0,
        waiting_time_score INTEGER DEFAULT 0, stock_risk_score INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL, product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL, allocated INTEGER DEFAULT 0, picked INTEGER DEFAULT 0, packed INTEGER DEFAULT 0,
        FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE, FOREIGN KEY(product_id) REFERENCES products(id)
    );
    CREATE TABLE IF NOT EXISTS picking_tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL, status TEXT DEFAULT 'Pending',
        worker TEXT, started_at TEXT, completed_at TEXT, worker_id INTEGER,
        FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE,
        FOREIGN KEY(worker_id) REFERENCES workers(id)
    );
    CREATE TABLE IF NOT EXISTS packing_tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL, status TEXT DEFAULT 'Pending',
        checked INTEGER DEFAULT 0, packer_id INTEGER,
        FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE,
        FOREIGN KEY(packer_id) REFERENCES workers(id)
    );
    CREATE TABLE IF NOT EXISTS issues (
        id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER, product_id INTEGER, issue_type TEXT,
        quantity INTEGER DEFAULT 1, description TEXT, status TEXT DEFAULT 'Open', resolution TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY(order_id) REFERENCES orders(id), FOREIGN KEY(product_id) REFERENCES products(id)
    );
    CREATE TABLE IF NOT EXISTS dispatches (
        id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER UNIQUE NOT NULL, carrier TEXT, tracking TEXT,
        status TEXT DEFAULT 'Ready', dispatched_at TEXT, FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS warehouse_locations (
        id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE NOT NULL, zone TEXT NOT NULL,
        aisle INTEGER NOT NULL, rack INTEGER NOT NULL, x INTEGER NOT NULL, y INTEGER NOT NULL,
        capacity INTEGER DEFAULT 100, status TEXT DEFAULT 'Available'
    );
    CREATE TABLE IF NOT EXISTS workers (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, role TEXT NOT NULL,
        status TEXT DEFAULT 'Available', active_tasks INTEGER DEFAULT 0, zone TEXT
    );
    CREATE TABLE IF NOT EXISTS quality_checks (
        id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER UNIQUE NOT NULL,
        status TEXT NOT NULL, checked_by TEXT, checked_at TEXT DEFAULT CURRENT_TIMESTAMP, notes TEXT,
        FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS purchase_recommendations (
        id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER UNIQUE NOT NULL,
        available INTEGER, daily_demand REAL, lead_time_days INTEGER,
        expected_demand REAL, safety_stock REAL, recommended_purchase INTEGER,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS activity_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
        action TEXT NOT NULL, entity TEXT, entity_id INTEGER, details TEXT, actor TEXT
    );
    CREATE TABLE IF NOT EXISTS decision_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, decision_type TEXT NOT NULL,
        entity_type TEXT, entity_id INTEGER, reason TEXT, recommendation TEXT,
        action_taken TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT, message TEXT NOT NULL,
        severity TEXT DEFAULT 'Info', read_status INTEGER DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    ''')

    # 2. Run schema migrations safely if tables already existed
    cursor = conn.execute("PRAGMA table_info(orders)")
    order_columns = [row['name'] for row in cursor.fetchall()]
    if 'requested_priority' not in order_columns:
        conn.execute("ALTER TABLE orders ADD COLUMN requested_priority TEXT DEFAULT 'Normal'")
    if 'calculated_priority' not in order_columns:
        conn.execute("ALTER TABLE orders ADD COLUMN calculated_priority TEXT DEFAULT 'Normal'")
    if 'customer_tier' not in order_columns:
        conn.execute("ALTER TABLE orders ADD COLUMN customer_tier TEXT DEFAULT 'Standard'")
    if 'deadline' not in order_columns:
        conn.execute("ALTER TABLE orders ADD COLUMN deadline TEXT")
    if 'sla_hours' not in order_columns:
        conn.execute("ALTER TABLE orders ADD COLUMN sla_hours REAL DEFAULT 24.0")
    if 'waiting_time_score' not in order_columns:
        conn.execute("ALTER TABLE orders ADD COLUMN waiting_time_score INTEGER DEFAULT 0")
    if 'stock_risk_score' not in order_columns:
        conn.execute("ALTER TABLE orders ADD COLUMN stock_risk_score INTEGER DEFAULT 0")

    cursor = conn.execute("PRAGMA table_info(products)")
    product_columns = [row['name'] for row in cursor.fetchall()]
    if 'daily_demand' not in product_columns:
        conn.execute("ALTER TABLE products ADD COLUMN daily_demand REAL DEFAULT 2.0")
    if 'lead_time_days' not in product_columns:
        conn.execute("ALTER TABLE products ADD COLUMN lead_time_days INTEGER DEFAULT 7")

    cursor = conn.execute("PRAGMA table_info(picking_tasks)")
    pick_columns = [row['name'] for row in cursor.fetchall()]
    if 'worker_id' not in pick_columns:
        conn.execute("ALTER TABLE picking_tasks ADD COLUMN worker_id INTEGER")

    cursor = conn.execute("PRAGMA table_info(packing_tasks)")
    pack_columns = [row['name'] for row in cursor.fetchall()]
    if 'packer_id' not in pack_columns:
        conn.execute("ALTER TABLE packing_tasks ADD COLUMN packer_id INTEGER")

    # Set values for legacy entries
    conn.execute("UPDATE orders SET requested_priority = priority WHERE requested_priority IS NULL")
    conn.execute("UPDATE orders SET calculated_priority = priority WHERE calculated_priority IS NULL")
    conn.commit()

    # 3. Seed initial products if none exist
    if conn.execute('SELECT COUNT(*) FROM products').fetchone()[0] == 0:
        products = [
            ('SKU-1001','Wireless Mouse','Electronics','A-01',20,60,799, 2.5, 5),
            ('SKU-1002','Mechanical Keyboard','Electronics','A-02',15,40,2499, 1.8, 6),
            ('SKU-1003','USB-C Cable','Accessories','B-01',30,100,499, 4.0, 3),
            ('SKU-1004','Laptop Stand','Accessories','B-02',10,30,1299, 0.8, 10),
            ('SKU-1005','Webcam','Electronics','A-03',12,30,1999, 1.5, 7),
            ('SKU-1006','Headphones','Electronics','A-04',18,50,1799, 2.0, 5),
            ('SKU-1007','Power Bank','Electronics','A-05',15,40,1499, 1.2, 8),
            ('SKU-1008','Notebook','Stationery','C-01',25,100,199, 3.0, 4)
        ]
        for p in products:
            cur = conn.execute('INSERT INTO products(sku,name,category,location,reorder_level,reorder_qty,price,daily_demand,lead_time_days) VALUES(?,?,?,?,?,?,?,?,?)', p)
            qty = {'SKU-1001':32,'SKU-1002':8,'SKU-1003':120,'SKU-1004':5,'SKU-1005':0,'SKU-1006':42,'SKU-1007':20,'SKU-1008':60}[p[0]]
            conn.execute('INSERT INTO inventory(product_id,quantity) VALUES(?,?)',(cur.lastrowid,qty))
        
        # sample orders with deadlines
        import datetime
        now = datetime.datetime.now()
        samples = [
            ('ABC Retail','Urgent','Created','Premium', (now + datetime.timedelta(minutes=45)).isoformat()),
            ('Campus Store','High','Allocated','Standard', (now + datetime.timedelta(hours=1.5)).isoformat()),
            ('Tech Hub','Normal','Picking','Standard', (now + datetime.timedelta(hours=3)).isoformat()),
            ('Home Office','Low','Packed','Standard', (now + datetime.timedelta(hours=8)).isoformat())
        ]
        for customer, priority, status, tier, dl in samples:
            score={'Urgent':100,'High':75,'Normal':50,'Low':25}[priority]
            cur=conn.execute('INSERT INTO orders(customer,priority,priority_score,status,address,requested_priority,calculated_priority,customer_tier,deadline) VALUES(?,?,?,?,?,?,?,?,?)',
                             (customer,priority,score,status,'Vijayawada, AP',priority,priority,tier,dl))
            product_id=((cur.lastrowid-1)%8)+1
            qty={1:10,2:6,3:15,4:3}[cur.lastrowid]
            conn.execute('INSERT INTO order_items(order_id,product_id,quantity,allocated) VALUES(?,?,?,?)',(cur.lastrowid,product_id,qty,0))
    
    # 4. Seed workers if none exist
    if conn.execute('SELECT COUNT(*) FROM workers').fetchone()[0] == 0:
        workers = [
            ('Ravi', 'Picker', 'Available', 0, 'Zone A'),
            ('Arun', 'Picker', 'Available', 0, 'Zone B'),
            ('Kumar', 'Picker', 'Busy', 1, 'Zone A'),
            ('Priya', 'Packer', 'Available', 0, 'Zone C')
        ]
        for w in workers:
            conn.execute('INSERT INTO workers(name, role, status, active_tasks, zone) VALUES(?,?,?,?,?)', w)

    # 5. Seed warehouse locations if none exist
    if conn.execute('SELECT COUNT(*) FROM warehouse_locations').fetchone()[0] == 0:
        locations = [
            ('A-01', 'Zone A', 1, 1, 100, 100, 100, 'Available'),
            ('A-02', 'Zone A', 1, 2, 100, 200, 100, 'Available'),
            ('A-03', 'Zone A', 1, 3, 100, 300, 100, 'Available'),
            ('A-04', 'Zone A', 1, 4, 100, 400, 100, 'Available'),
            ('A-05', 'Zone A', 1, 5, 100, 500, 100, 'Available'),
            ('B-01', 'Zone B', 2, 1, 300, 100, 100, 'Available'),
            ('B-02', 'Zone B', 2, 2, 300, 200, 100, 'Available'),
            ('B-03', 'Zone B', 2, 3, 300, 300, 100, 'Available'),
            ('B-04', 'Zone B', 2, 4, 300, 400, 100, 'Available'),
            ('B-05', 'Zone B', 2, 5, 300, 500, 100, 'Available'),
            ('C-01', 'Zone C', 3, 1, 500, 100, 100, 'Available'),
            ('C-02', 'Zone C', 3, 2, 500, 200, 100, 'Available'),
            ('C-03', 'Zone C', 3, 3, 500, 300, 100, 'Available'),
            ('C-04', 'Zone C', 3, 4, 500, 400, 100, 'Available'),
            ('C-05', 'Zone C', 3, 5, 500, 500, 100, 'Available'),
        ]
        for loc in locations:
            conn.execute('INSERT INTO warehouse_locations(code, zone, aisle, rack, x, y, capacity, status) VALUES(?,?,?,?,?,?,?,?)', loc)

    conn.commit()
    conn.close()
