import csv
import io
import os
import sqlite3
from datetime import datetime
from flask import Flask, Response, g, redirect, render_template, request, url_for

app = Flask(__name__)
app.secret_key = "vanguard-erp-secret-key-change-in-prod"
DB_PATH = os.path.join(os.path.dirname(__file__), "vanguard_erp.db")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def log_audit(user, module, action, details):
    db = get_db()
    db.execute(
        "INSERT INTO audit_logs (timestamp, user, module, action, details) VALUES (?, ?, ?, ?, ?)",
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), user, module, action, details),
    )
    db.commit()


def init_db(force_seed=False):
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    cur = db.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS customers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        company TEXT,
        email TEXT,
        phone TEXT,
        stage TEXT DEFAULT 'Customer',
        followup_date TEXT,
        notes TEXT,
        created_at TEXT
    );

    CREATE TABLE IF NOT EXISTS sales_docs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        doc_type TEXT NOT NULL,
        doc_number TEXT NOT NULL,
        customer_name TEXT NOT NULL,
        amount REAL NOT NULL,
        gst_rate REAL DEFAULT 18.0,
        status TEXT DEFAULT 'Paid',
        payment_status TEXT DEFAULT 'Paid',
        date TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS suppliers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        contact TEXT,
        email TEXT,
        gstin TEXT,
        balance REAL DEFAULT 0.0
    );

    CREATE TABLE IF NOT EXISTS purchase_docs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        doc_type TEXT NOT NULL,
        doc_number TEXT NOT NULL,
        supplier_name TEXT NOT NULL,
        amount REAL NOT NULL,
        payment_status TEXT DEFAULT 'Paid',
        date TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS warehouses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        location TEXT NOT NULL,
        manager TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sku TEXT NOT NULL,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        warehouse TEXT NOT NULL,
        price REAL NOT NULL,
        cost REAL NOT NULL,
        stock INTEGER NOT NULL,
        min_stock INTEGER DEFAULT 10
    );

    CREATE TABLE IF NOT EXISTS stock_movements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_name TEXT NOT NULL,
        movement_type TEXT NOT NULL,
        qty INTEGER NOT NULL,
        source_dest TEXT NOT NULL,
        date TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS ledger_entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        entry_type TEXT NOT NULL,
        account TEXT NOT NULL,
        category TEXT NOT NULL,
        amount REAL NOT NULL,
        gst_amount REAL DEFAULT 0.0,
        description TEXT,
        date TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS employees (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        emp_code TEXT NOT NULL,
        name TEXT NOT NULL,
        department TEXT NOT NULL,
        role TEXT NOT NULL,
        base_salary REAL NOT NULL,
        attendance_status TEXT DEFAULT 'Present',
        leave_status TEXT DEFAULT 'None',
        payroll_status TEXT DEFAULT 'Processed'
    );

    CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_name TEXT NOT NULL,
        task_title TEXT NOT NULL,
        assignee TEXT NOT NULL,
        team TEXT NOT NULL,
        deadline TEXT NOT NULL,
        progress INTEGER DEFAULT 0,
        status TEXT DEFAULT 'In Progress'
    );

    CREATE TABLE IF NOT EXISTS operations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        op_code TEXT NOT NULL,
        title TEXT NOT NULL,
        owner TEXT NOT NULL,
        stage TEXT NOT NULL,
        approval_status TEXT DEFAULT 'Pending',
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL,
        branch TEXT NOT NULL,
        permissions TEXT NOT NULL,
        status TEXT DEFAULT 'Active'
    );

    CREATE TABLE IF NOT EXISTS branches (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT NOT NULL,
        name TEXT NOT NULL,
        city TEXT NOT NULL,
        head TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        user TEXT NOT NULL,
        module TEXT NOT NULL,
        action TEXT NOT NULL,
        details TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS system_config (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );
    """)

    count = cur.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
    if count > 0 and not force_seed:
        db.commit()
        db.close()
        return

    if force_seed:
        for tbl in [
            "customers", "sales_docs", "suppliers", "purchase_docs", "warehouses",
            "products", "stock_movements", "ledger_entries", "employees", "projects",
            "operations", "users", "branches", "audit_logs", "system_config"
        ]:
            cur.execute(f"DELETE FROM {tbl}")

    today = datetime.now().strftime("%Y-%m-%d")

    cur.executemany(
        "INSERT INTO customers (name, company, email, phone, stage, followup_date, notes, created_at) VALUES (?,?,?,?,?,?,?,?)",
        [
            ("Rohan Deshmukh", "Atlas Manufacturing", "rohan@atlasmfg.in", "+91 98201 11223", "Customer", today, "Quarterly bulk order & SLA review", today),
            ("Neha Kapoor", "Zenith Retail Group", "neha@zenithretail.in", "+91 98112 44556", "Lead", today, "Interested in multi-branch POS & inventory sync", today),
            ("Arjun Mehta", "BlueSky Logistics", "arjun@blueskylog.in", "+91 97654 33221", "Follow-Up", "2026-12-12", "Sent revised commercial quotation", today),
            ("Kavita Iyer", "Crescent Healthcare", "kavita@crescentcare.org", "+91 99001 77889", "Customer", "2026-12-15", "Annual maintenance contract active", today),
        ],
    )

    cur.executemany(
        "INSERT INTO sales_docs (doc_type, doc_number, customer_name, amount, gst_rate, status, payment_status, date) VALUES (?,?,?,?,?,?,?,?)",
        [
            ("Invoice", "INV-2026-101", "Atlas Manufacturing", 145000.0, 18.0, "Completed", "Paid", today),
            ("Sales Order", "SO-2026-204", "Crescent Healthcare", 92000.0, 18.0, "Confirmed", "Partial", today),
            ("Quotation", "QT-2026-309", "Zenith Retail Group", 180000.0, 18.0, "Sent", "Pending", today),
            ("Invoice", "INV-2026-102", "BlueSky Logistics", 64000.0, 18.0, "Completed", "Paid", "2026-12-05"),
            ("Sales Return", "SR-2026-012", "Atlas Manufacturing", 12000.0, 18.0, "Refunded", "Adjusted", "2026-12-06"),
        ],
    )

    cur.executemany(
        "INSERT INTO suppliers (name, contact, email, gstin, balance) VALUES (?,?,?,?,?)",
        [
            ("Bharat Industrial Supply", "Suresh Patel", "orders@bharatsupply.in", "09AABCB1234F1Z5", 45000.0),
            ("Apex Tech Components", "Divya Menon", "sales@apextech.io", "27AAACA9876K1Z2", 28500.0),
            ("Prime Packaging & Warehousing", "Karan Gill", "billing@primepack.in", "07AAACP5544M1Z8", 0.0),
        ],
    )

    cur.executemany(
        "INSERT INTO purchase_docs (doc_type, doc_number, supplier_name, amount, payment_status, date) VALUES (?,?,?,?,?,?)",
        [
            ("Purchase Invoice", "PINV-881", "Bharat Industrial Supply", 85000.0, "Paid", today),
            ("Purchase Order", "PO-542", "Apex Tech Components", 54000.0, "Pending", today),
            ("Purchase Return", "PRET-09", "Prime Packaging & Warehousing", 6500.0, "Adjusted", "2026-12-04"),
        ],
    )

    cur.executemany(
        "INSERT INTO warehouses (name, location, manager) VALUES (?,?,?)",
        [
            ("Central Hub — Lucknow", "Gomti Nagar Industrial Area", "Rohan Verma"),
            ("West Distribution Center", "MIDC Andheri, Mumbai", "Priya Nair"),
            ("North Cold & Spare Depot", "Okhla Phase III, New Delhi", "Vikram Singh"),
        ],
    )

    cur.executemany(
        "INSERT INTO products (sku, name, category, warehouse, price, cost, stock, min_stock) VALUES (?,?,?,?,?,?,?,?)",
        [
            ("PRD-1001", "Industrial Servo Drive X2", "Automation", "Central Hub — Lucknow", 32500.0, 21000.0, 24, 8),
            ("PRD-1002", "Thermal Barcode Printer Pro", "Hardware", "West Distribution Center", 14800.0, 9200.0, 5, 10),
            ("PRD-1003", "Heavy-Duty Steel Pallet Rack", "Warehouse", "Central Hub — Lucknow", 18500.0, 11500.0, 3, 6),
            ("PRD-1004", "Smart Energy Meter 3-Phase", "Electronics", "North Cold & Spare Depot", 8900.0, 5400.0, 42, 12),
        ],
    )

    cur.executemany(
        "INSERT INTO stock_movements (product_name, movement_type, qty, source_dest, date) VALUES (?,?,?,?,?)",
        [
            ("Industrial Servo Drive X2", "Stock In", 15, "Bharat Industrial Supply -> Lucknow", today),
            ("Thermal Barcode Printer Pro", "Stock Out", 4, "Lucknow -> Atlas Manufacturing", today),
            ("Heavy-Duty Steel Pallet Rack", "Transfer", 6, "Lucknow -> West Distribution", today),
        ],
    )

    cur.executemany(
        "INSERT INTO ledger_entries (entry_type, account, category, amount, gst_amount, description, date) VALUES (?,?,?,?,?,?,?)",
        [
            ("Income", "Bank", "Sales Collection", 209000.0, 31881.0, "Customer invoice settlements", today),
            ("Expense", "Bank", "Vendor & Raw Material", 85000.0, 12966.0, "Bharat Industrial Supply invoice", today),
            ("Expense", "Cash", "Facility & Operations", 14500.0, 0.0, "Branch utility and logistics cash", today),
            ("Income", "Receivable", "Pending Invoices", 92000.0, 14034.0, "Crescent Healthcare order balance", today),
            ("Expense", "Payable", "Vendor Dues", 73500.0, 0.0, "Outstanding supplier payables", today),
        ],
    )

    cur.executemany(
        "INSERT INTO employees (emp_code, name, department, role, base_salary, attendance_status, leave_status, payroll_status) VALUES (?,?,?,?,?,?,?,?)",
        [
            ("EMP-01", "Aarav Sharma", "Operations", "VP Operations", 135000.0, "Present", "None", "Paid"),
            ("EMP-02", "Priya Nair", "Sales & CRM", "Enterprise Sales Head", 110000.0, "Present", "None", "Paid"),
            ("EMP-03", "Rohan Verma", "Supply Chain", "Warehouse Lead", 78000.0, "Late", "None", "Processed"),
            ("EMP-04", "Ananya Gupta", "Finance", "Senior Chartered Accountant", 105000.0, "On Leave", "Approved (2d)", "Processed"),
            ("EMP-05", "Vikram Singh", "Projects", "Delivery Manager", 98000.0, "Present", "None", "Paid"),
        ],
    )

    cur.executemany(
        "INSERT INTO projects (project_name, task_title, assignee, team, deadline, progress, status) VALUES (?,?,?,?,?,?,?)",
        [
            ("ERP Rollout — Atlas", "Configure multi-warehouse stock rules", "Rohan Verma", "Supply Chain", "2026-12-18", 80, "In Progress"),
            ("GST Compliance Q4", "Reconcile GSTR-1 & GSTR-3B ledgers", "Ananya Gupta", "Finance", "2026-12-20", 65, "In Progress"),
            ("POS Terminal Upgrade", "Deploy 30 retail billing nodes", "Vikram Singh", "Field Eng", "2026-12-10", 100, "Completed"),
        ],
    )

    cur.executemany(
        "INSERT INTO operations (op_code, title, owner, stage, approval_status, updated_at) VALUES (?,?,?,?,?,?)",
        [
            ("OP-701", "Morning Dispatch & Fleet Allocation", "Aarav Sharma", "Work Allocation", "Approved", today),
            ("OP-702", "High-Value Credit Limit Exception", "Ananya Gupta", "Approval Workflow", "Pending", today),
            ("OP-703", "Night Shift Quality & Safety Audit", "Rohan Verma", "Process Tracking", "Approved", today),
        ],
    )

    cur.executemany(
        "INSERT INTO users (username, full_name, role, branch, permissions, status) VALUES (?,?,?,?,?,?)",
        [
            ("admin", "Aarav Sharma", "Super Admin", "Lucknow HQ", "ALL_MODULES, APPROVE, EXPORT", "Active"),
            ("finance_lead", "Ananya Gupta", "Finance Controller", "Lucknow HQ", "ACCOUNTING, REPORTS, APPROVE", "Active"),
            ("sales_mgr", "Priya Nair", "Sales Manager", "Mumbai West", "CRM, SALES, BILLING, APPOINTMENTS", "Active"),
        ],
    )

    cur.executemany(
        "INSERT INTO branches (code, name, city, head) VALUES (?,?,?,?)",
        [
            ("BR-LKO", "Vanguard Lucknow HQ", "Lucknow, UP", "Aarav Sharma"),
            ("BR-MUM", "Vanguard Mumbai West", "Mumbai, MH", "Priya Nair"),
            ("BR-DEL", "Vanguard Delhi NCR Hub", "New Delhi, DL", "Vikram Singh"),
        ],
    )

    cur.executemany(
        "INSERT INTO audit_logs (timestamp, user, module, action, details) VALUES (?,?,?,?,?)",
        [
            (f"{today} 09:00:00", "admin", "System", "BOOT", "VanguardERP initialized with baseline enterprise records"),
            (f"{today} 10:15:00", "sales_mgr", "Sales", "INVOICE", "Generated INV-2026-101 for Atlas Manufacturing"),
            (f"{today} 11:30:00", "finance_lead", "Accounting", "LEDGER", "Recorded bank settlement of ₹209,000"),
        ],
    )

    cur.executemany(
        "INSERT INTO system_config (key, value) VALUES (?,?)",
        [
            ("company_name", "Vanguard Enterprises Pvt. Ltd."),
            ("currency", "₹ (INR)"),
            ("default_gst", "18%"),
            ("fiscal_year", "FY 2026-27"),
            ("approval_threshold", "₹50,000"),
        ],
    )

    db.commit()
    db.close()


@app.route("/")
def index():
    db = get_db()
    customers = db.execute("SELECT * FROM customers ORDER BY id DESC").fetchall()
    sales_docs = db.execute("SELECT * FROM sales_docs ORDER BY id DESC").fetchall()
    suppliers = db.execute("SELECT * FROM suppliers ORDER BY id DESC").fetchall()
    purchase_docs = db.execute("SELECT * FROM purchase_docs ORDER BY id DESC").fetchall()
    warehouses = db.execute("SELECT * FROM warehouses ORDER BY id ASC").fetchall()
    products = db.execute("SELECT * FROM products ORDER BY id ASC").fetchall()
    stock_movements = db.execute("SELECT * FROM stock_movements ORDER BY id DESC LIMIT 15").fetchall()
    ledger = db.execute("SELECT * FROM ledger_entries ORDER BY id DESC").fetchall()
    employees = db.execute("SELECT * FROM employees ORDER BY id ASC").fetchall()
    projects = db.execute("SELECT * FROM projects ORDER BY id DESC").fetchall()
    operations = db.execute("SELECT * FROM operations ORDER BY id DESC").fetchall()
    users = db.execute("SELECT * FROM users ORDER BY id ASC").fetchall()
    branches = db.execute("SELECT * FROM branches ORDER BY id ASC").fetchall()
    audit_logs = db.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 25").fetchall()
    config_rows = db.execute("SELECT key, value FROM system_config").fetchall()
    config = {r["key"]: r["value"] for r in config_rows}

    total_sales = sum(r["amount"] for r in sales_docs if r["doc_type"] in ("Invoice", "Sales Order"))
    total_purchases = sum(r["amount"] for r in purchase_docs if r["doc_type"] in ("Purchase Invoice", "Purchase Order"))
    income_sum = sum(r["amount"] for r in ledger if r["entry_type"] == "Income")
    expense_sum = sum(r["amount"] for r in ledger if r["entry_type"] == "Expense")
    net_profit = income_sum - expense_sum
    stock_value = sum(p["price"] * p["stock"] for p in products)
    low_stock_items = [p for p in products if p["stock"] <= p["min_stock"]]

    return render_template(
        "index.html",
        config=config,
        customers=customers,
        sales_docs=sales_docs,
        suppliers=suppliers,
        purchase_docs=purchase_docs,
        warehouses=warehouses,
        products=products,
        stock_movements=stock_movements,
        ledger=ledger,
        employees=employees,
        projects=projects,
        operations=operations,
        users=users,
        branches=branches,
        audit_logs=audit_logs,
        total_sales=total_sales,
        total_purchases=total_purchases,
        income_sum=income_sum,
        expense_sum=expense_sum,
        net_profit=net_profit,
        stock_value=stock_value,
        low_stock_count=len(low_stock_items),
        today=datetime.now().strftime("%Y-%m-%d"),
    )


@app.route("/crm/add", methods=["POST"])
def add_crm():
    db = get_db()
    name = request.form["name"].strip()
    company = request.form.get("company", "").strip()
    email = request.form.get("email", "").strip()
    phone = request.form.get("phone", "").strip()
    stage = request.form.get("stage", "Lead")
    followup_date = request.form.get("followup_date") or datetime.now().strftime("%Y-%m-%d")
    notes = request.form.get("notes", "").strip()
    now_str = datetime.now().strftime("%Y-%m-%d")
    db.execute(
        "INSERT INTO customers (name, company, email, phone, stage, followup_date, notes, created_at) VALUES (?,?,?,?,?,?,?,?)",
        (name, company, email, phone, stage, followup_date, notes, now_str),
    )
    db.commit()
    log_audit("admin", "CRM", "CREATE", f"Added {stage}: {name} ({company})")
    return redirect(url_for("index") + "#crm")


@app.route("/sales/add", methods=["POST"])
def add_sales():
    db = get_db()
    doc_type = request.form["doc_type"]
    customer_name = request.form["customer_name"].strip()
    amount = float(request.form["amount"])
    gst_rate = float(request.form.get("gst_rate", 18.0))
    payment_status = request.form.get("payment_status", "Paid")
    date = request.form.get("date") or datetime.now().strftime("%Y-%m-%d")
    prefix = {"Quotation": "QT", "Sales Order": "SO", "Invoice": "INV", "Sales Return": "SR"}.get(doc_type, "DOC")
    doc_number = f"{prefix}-{datetime.now().strftime('%H%M%S')}"
    db.execute(
        "INSERT INTO sales_docs (doc_type, doc_number, customer_name, amount, gst_rate, status, payment_status, date) VALUES (?,?,?,?,?,?,?,?)",
        (doc_type, doc_number, customer_name, amount, gst_rate, "Active", payment_status, date),
    )
    if doc_type == "Invoice":
        gst_amt = round(amount * (gst_rate / 100.0), 2)
        acc = "Bank" if payment_status == "Paid" else "Receivable"
        db.execute(
            "INSERT INTO ledger_entries (entry_type, account, category, amount, gst_amount, description, date) VALUES (?,?,?,?,?,?,?)",
            ("Income", acc, "Sales Invoice", amount, gst_amt, f"{doc_number} - {customer_name}", date),
        )
    db.commit()
    log_audit("admin", "Sales", doc_type.upper(), f"Created {doc_number} for {customer_name} (₹{amount:,.2f})")
    return redirect(url_for("index") + "#sales")


@app.route("/purchase/supplier/add", methods=["POST"])
def add_supplier():
    db = get_db()
    name = request.form["name"].strip()
    contact = request.form.get("contact", "").strip()
    email = request.form.get("email", "").strip()
    gstin = request.form.get("gstin", "").strip()
    balance = float(request.form.get("balance", 0.0))
    db.execute("INSERT INTO suppliers (name, contact, email, gstin, balance) VALUES (?,?,?,?,?)", (name, contact, email, gstin, balance))
    db.commit()
    log_audit("admin", "Purchase", "SUPPLIER", f"Added supplier {name}")
    return redirect(url_for("index") + "#purchase")


@app.route("/purchase/doc/add", methods=["POST"])
def add_purchase_doc():
    db = get_db()
    doc_type = request.form["doc_type"]
    supplier_name = request.form["supplier_name"].strip()
    amount = float(request.form["amount"])
    payment_status = request.form.get("payment_status", "Paid")
    date = request.form.get("date") or datetime.now().strftime("%Y-%m-%d")
    prefix = {"Purchase Order": "PO", "Purchase Invoice": "PINV", "Purchase Return": "PRET"}.get(doc_type, "PUR")
    doc_number = f"{prefix}-{datetime.now().strftime('%H%M%S')}"
    db.execute(
        "INSERT INTO purchase_docs (doc_type, doc_number, supplier_name, amount, payment_status, date) VALUES (?,?,?,?,?,?)",
        (doc_type, doc_number, supplier_name, amount, payment_status, date),
    )
    if doc_type == "Purchase Invoice":
        acc = "Bank" if payment_status == "Paid" else "Payable"
        db.execute(
            "INSERT INTO ledger_entries (entry_type, account, category, amount, gst_amount, description, date) VALUES (?,?,?,?,?,?,?)",
            ("Expense", acc, "Purchase Invoice", amount, round(amount * 0.18, 2), f"{doc_number} - {supplier_name}", date),
        )
    db.commit()
    log_audit("admin", "Purchase", doc_type.upper(), f"Created {doc_number} from {supplier_name} (₹{amount:,.2f})")
    return redirect(url_for("index") + "#purchase")


@app.route("/inventory/product/add", methods=["POST"])
def add_product():
    db = get_db()
    sku = request.form["sku"].strip()
    name = request.form["name"].strip()
    category = request.form.get("category", "General").strip()
    warehouse = request.form.get("warehouse", "Central Hub — Lucknow").strip()
    price = float(request.form["price"])
    cost = float(request.form["cost"])
    stock = int(request.form["stock"])
    min_stock = int(request.form.get("min_stock", 10))
    db.execute(
        "INSERT INTO products (sku, name, category, warehouse, price, cost, stock, min_stock) VALUES (?,?,?,?,?,?,?,?)",
        (sku, name, category, warehouse, price, cost, stock, min_stock),
    )
    db.commit()
    log_audit("admin", "Inventory", "NEW_ITEM", f"Added {sku} — {name} ({stock} units)")
    return redirect(url_for("index") + "#inventory")


@app.route("/inventory/move", methods=["POST"])
def move_stock():
    db = get_db()
    product_id = int(request.form["product_id"])
    movement_type = request.form["movement_type"]
    qty = int(request.form["qty"])
    source_dest = request.form.get("source_dest", "Warehouse Adjustment").strip()
    prod = db.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if prod:
        if movement_type == "Stock In":
            new_stock = prod["stock"] + qty
            db.execute("UPDATE products SET stock = ? WHERE id = ?", (new_stock, product_id))
        elif movement_type == "Stock Out":
            new_stock = max(0, prod["stock"] - qty)
            db.execute("UPDATE products SET stock = ? WHERE id = ?", (new_stock, product_id))
        elif movement_type == "Transfer":
            db.execute("UPDATE products SET warehouse = ? WHERE id = ?", (source_dest, product_id))
        db.execute(
            "INSERT INTO stock_movements (product_name, movement_type, qty, source_dest, date) VALUES (?,?,?,?,?)",
            (prod["name"], movement_type, qty, source_dest, datetime.now().strftime("%Y-%m-%d")),
        )
        db.commit()
        log_audit("admin", "Inventory", movement_type.upper(), f"{movement_type}: {qty}x {prod['name']} ({source_dest})")
    return redirect(url_for("index") + "#inventory")


@app.route("/accounting/add", methods=["POST"])
def add_ledger():
    db = get_db()
    entry_type = request.form["entry_type"]
    account = request.form["account"]
    category = request.form["category"].strip()
    amount = float(request.form["amount"])
    gst_amount = float(request.form.get("gst_amount", 0.0))
    description = request.form.get("description", "").strip()
    date = request.form.get("date") or datetime.now().strftime("%Y-%m-%d")
    db.execute(
        "INSERT INTO ledger_entries (entry_type, account, category, amount, gst_amount, description, date) VALUES (?,?,?,?,?,?,?)",
        (entry_type, account, category, amount, gst_amount, description, date),
    )
    db.commit()
    log_audit("admin", "Accounting", entry_type.upper(), f"{entry_type} in {account}: ₹{amount:,.2f} ({category})")
    return redirect(url_for("index") + "#accounting")


@app.route("/hr/employee/add", methods=["POST"])
def add_employee():
    db = get_db()
    emp_code = request.form["emp_code"].strip()
    name = request.form["name"].strip()
    department = request.form["department"].strip()
    role = request.form["role"].strip()
    base_salary = float(request.form["base_salary"])
    db.execute(
        "INSERT INTO employees (emp_code, name, department, role, base_salary, attendance_status, leave_status, payroll_status) VALUES (?,?,?,?,?,'Present','None','Processed')",
        (emp_code, name, department, role, base_salary),
    )
    db.commit()
    log_audit("admin", "HR", "HIRE", f"Onboarded {name} ({emp_code})")
    return redirect(url_for("index") + "#hr")


@app.route("/hr/update/<int:emp_id>", methods=["POST"])
def update_employee(emp_id):
    db = get_db()
    attendance_status = request.form.get("attendance_status", "Present")
    leave_status = request.form.get("leave_status", "None")
    payroll_status = request.form.get("payroll_status", "Paid")
    db.execute(
        "UPDATE employees SET attendance_status=?, leave_status=?, payroll_status=? WHERE id=?",
        (attendance_status, leave_status, payroll_status, emp_id),
    )
    db.commit()
    log_audit("admin", "HR", "UPDATE", f"Updated HR record #{emp_id} -> {attendance_status}, Payroll: {payroll_status}")
    return redirect(url_for("index") + "#hr")


@app.route("/projects/add", methods=["POST"])
def add_project():
    db = get_db()
    project_name = request.form["project_name"].strip()
    task_title = request.form["task_title"].strip()
    assignee = request.form["assignee"].strip()
    team = request.form["team"].strip()
    deadline = request.form["deadline"]
    progress = int(request.form.get("progress", 0))
    status = "Completed" if progress >= 100 else "In Progress"
    db.execute(
        "INSERT INTO projects (project_name, task_title, assignee, team, deadline, progress, status) VALUES (?,?,?,?,?,?,?)",
        (project_name, task_title, assignee, team, deadline, progress, status),
    )
    db.commit()
    log_audit("admin", "Projects", "TASK", f"{project_name}: {task_title} ({progress}%)")
    return redirect(url_for("index") + "#projects")


@app.route("/operations/add", methods=["POST"])
def add_operation():
    db = get_db()
    title = request.form["title"].strip()
    owner = request.form["owner"].strip()
    stage = request.form["stage"]
    approval_status = request.form.get("approval_status", "Pending")
    op_code = f"OP-{datetime.now().strftime('%H%M%S')}"
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    db.execute(
        "INSERT INTO operations (op_code, title, owner, stage, approval_status, updated_at) VALUES (?,?,?,?,?,?)",
        (op_code, title, owner, stage, approval_status, now_str),
    )
    db.commit()
    log_audit("admin", "Operations", "WORKFLOW", f"{op_code}: {title} [{approval_status}]")
    return redirect(url_for("index") + "#operations")


@app.route("/operations/approve/<int:op_id>", methods=["POST"])
def approve_operation(op_id):
    db = get_db()
    db.execute("UPDATE operations SET approval_status='Approved', updated_at=? WHERE id=?", (datetime.now().strftime("%Y-%m-%d %H:%M"), op_id))
    db.commit()
    log_audit("admin", "Operations", "APPROVE", f"Approved operation #{op_id}")
    return redirect(url_for("index") + "#operations")


@app.route("/system/user/add", methods=["POST"])
def add_user():
    db = get_db()
    username = request.form["username"].strip()
    full_name = request.form["full_name"].strip()
    role = request.form["role"].strip()
    branch = request.form["branch"].strip()
    permissions = request.form.get("permissions", "READ, WRITE").strip()
    db.execute(
        "INSERT INTO users (username, full_name, role, branch, permissions, status) VALUES (?,?,?,?,?,'Active')",
        (username, full_name, role, branch, permissions),
    )
    db.commit()
    log_audit("admin", "System", "USER_ADD", f"Created user {username} ({role} @ {branch})")
    return redirect(url_for("index") + "#system")


@app.route("/system/branch/add", methods=["POST"])
def add_branch():
    db = get_db()
    code = request.form["code"].strip()
    name = request.form["name"].strip()
    city = request.form["city"].strip()
    head = request.form["head"].strip()
    db.execute("INSERT INTO branches (code, name, city, head) VALUES (?,?,?,?)", (code, name, city, head))
    db.commit()
    log_audit("admin", "System", "BRANCH_ADD", f"Added branch {code} — {name}")
    return redirect(url_for("index") + "#system")


@app.route("/system/config/save", methods=["POST"])
def save_config():
    db = get_db()
    for k in ["company_name", "currency", "default_gst", "fiscal_year", "approval_threshold"]:
        if k in request.form:
            db.execute("INSERT OR REPLACE INTO system_config (key, value) VALUES (?,?)", (k, request.form[k].strip()))
    db.commit()
    log_audit("admin", "System", "CONFIG", "Updated system configuration")
    return redirect(url_for("index") + "#system")


@app.route("/reports/export/<report_type>")
def export_report(report_type):
    db = get_db()
    output = io.StringIO()
    writer = csv.writer(output)

    if report_type == "sales":
        writer.writerow(["Doc Type", "Doc Number", "Customer", "Amount", "GST %", "Payment Status", "Date"])
        for r in db.execute("SELECT * FROM sales_docs ORDER BY id DESC").fetchall():
            writer.writerow([r["doc_type"], r["doc_number"], r["customer_name"], r["amount"], r["gst_rate"], r["payment_status"], r["date"]])
    elif report_type == "purchase":
        writer.writerow(["Doc Type", "Doc Number", "Supplier", "Amount", "Payment Status", "Date"])
        for r in db.execute("SELECT * FROM purchase_docs ORDER BY id DESC").fetchall():
            writer.writerow([r["doc_type"], r["doc_number"], r["supplier_name"], r["amount"], r["payment_status"], r["date"]])
    elif report_type == "financial":
        writer.writerow(["Type", "Account", "Category", "Amount", "GST Amount", "Description", "Date"])
        for r in db.execute("SELECT * FROM ledger_entries ORDER BY id DESC").fetchall():
            writer.writerow([r["entry_type"], r["account"], r["category"], r["amount"], r["gst_amount"], r["description"], r["date"]])
    elif report_type == "performance":
        writer.writerow(["Project", "Task", "Assignee", "Team", "Deadline", "Progress %", "Status"])
        for r in db.execute("SELECT * FROM projects ORDER BY id DESC").fetchall():
            writer.writerow([r["project_name"], r["task_title"], r["assignee"], r["team"], r["deadline"], r["progress"], r["status"]])
    else:
        writer.writerow(["SKU", "Product", "Category", "Warehouse", "Stock", "Min Stock", "Unit Price"])
        for r in db.execute("SELECT * FROM products ORDER BY id ASC").fetchall():
            writer.writerow([r["sku"], r["name"], r["category"], r["warehouse"], r["stock"], r["min_stock"], r["price"]])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=VanguardERP_{report_type}_report.csv"},
    )


@app.route("/reset-demo", methods=["POST"])
def reset_demo():
    init_db(force_seed=True)
    return redirect(url_for("index"))


if __name__ == "__main__":
    init_db(force_seed=False)
    print("Starting VanguardERP on http://127.0.0.1:5000")
    app.run(debug=True, host="127.0.0.1", port=5000)
