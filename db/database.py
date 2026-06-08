# db/database.py

import sqlite3
import os
import sys

# ─── Base path fix for PyInstaller .exe ──────────────────────────────────────
def get_base_path():
    """Returns the correct base path whether running as .py or .exe"""
    if getattr(sys, 'frozen', False):
        # Running as compiled .exe — use folder where .exe is located
        return os.path.join(os.path.dirname(sys.executable), 'db')
    else:
        # Running as normal .py script
        return os.path.dirname(os.path.abspath(__file__))

BASE_DIR        = get_base_path()
SCHEMA_PATH     = os.path.join(BASE_DIR, 'schema.sql')
INV_SCHEMA_PATH = os.path.join(BASE_DIR, 'inventory_schema.sql')
INVOICE_SCHEMA_PATH = os.path.join(BASE_DIR, 'invoice_schema.sql')

# Auto-create the db folder if it doesn't exist
os.makedirs(BASE_DIR, exist_ok=True)

# ─── DB Mode ──────────────────────────────────────────────────────────────────

_current_mode = 'credit'

def set_db_mode(mode='credit'):
    """Set the system-wide database mode."""
    global _current_mode
    _current_mode = mode

def get_db_mode():
    """Get the current system-wide database mode."""
    return _current_mode

def get_db_path():
    if _current_mode == 'debit':
        db_name = 'khata_debit.db'
    elif _current_mode == 'inventory':
        db_name = 'khata_inventory.db'
    elif _current_mode == 'invoice':
        db_name = 'khata_invoice.db'
    else:
        db_name = 'khata_credit.db'
    return os.path.join(BASE_DIR, db_name)

# ─── Connection ───────────────────────────────────────────────────────────────

def get_connection():
    # Use 30s timeout to survive slow IO/Pentium 4 environments
    conn = sqlite3.connect(get_db_path(), timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        # WAL mode is superior for preventing "database is locked" errors
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
    except sqlite3.OperationalError:
        # If DB is busy, skip journal mode change — it's not worth crashing
        pass
    return conn

# ─── Schema loader (works for both .py and .exe) ─────────────────────────────

def read_schema(path):
    """Read a .sql file — works in both script and frozen exe mode."""
    if getattr(sys, 'frozen', False):
        # In .exe mode, .sql files are bundled in _MEIPASS temp folder
        base = sys._MEIPASS
        filename = os.path.basename(path)
        bundled_path = os.path.join(base, 'db', filename)
        if os.path.exists(bundled_path):
            with open(bundled_path, 'r') as f:
                return f.read()
    if os.path.exists(path):
        with open(path, 'r') as f:
            return f.read()
    return None

# ─── Initialize ───────────────────────────────────────────────────────────────

def initialize_database():
    """Initializes credit, debit, and inventory databases."""

    # 1. Credit & Debit Databases
    schema = read_schema(SCHEMA_PATH)
    if schema:
        for mode in ['credit', 'debit']:
            set_db_mode(mode)
            conn = get_connection()
            try:
                conn.executescript(schema)
                conn.commit()
            finally:
                conn.close()

    # 2. Inventory Database
    set_db_mode('inventory')
    inv_schema = read_schema(INV_SCHEMA_PATH)
    if inv_schema:
        conn = get_connection()
        try:
            conn.executescript(inv_schema)
            conn.commit()
        finally:
            conn.close()

    # 3. Invoice Database
    set_db_mode('invoice')
    invoice_schema = read_schema(INVOICE_SCHEMA_PATH)
    if invoice_schema:
        conn = get_connection()
        try:
            conn.executescript(invoice_schema)
            # Add expenses table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT DEFAULT (date('now', 'localtime')),
                    category TEXT,
                    description TEXT,
                    amount REAL DEFAULT 0,
                    created_at TEXT DEFAULT (datetime('now', 'localtime'))
                )
            """)
            conn.commit()
        finally:
            conn.close()

    invoice_migrations = [
        "ALTER TABLE invoice_products ADD COLUMN code TEXT",
        "ALTER TABLE invoice_products ADD COLUMN company TEXT",
        "ALTER TABLE invoice_products ADD COLUMN batch_no TEXT",
        "ALTER TABLE invoices ADD COLUMN mobile TEXT",
        "ALTER TABLE invoices ADD COLUMN address TEXT",
        "ALTER TABLE invoices ADD COLUMN ntn TEXT",
        "ALTER TABLE invoice_products ADD COLUMN cost_price REAL DEFAULT 0",
        "ALTER TABLE invoice_items ADD COLUMN discount REAL DEFAULT 0",
    ]
    for sql in invoice_migrations:
        try: execute(sql)
        except: pass

    # Ensure expenses table exists if not created in schema
    try:
        execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT DEFAULT (date('now', 'localtime')),
                category TEXT,
                description TEXT,
                amount REAL DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
        """)
    except: pass

    # 3. Credit-only tables
    set_db_mode('credit')

    # Profit Reports — full schema with ALL columns (fresh installs get everything)
    execute("""
        CREATE TABLE IF NOT EXISTS profit_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            month_year TEXT UNIQUE,
            cash_in_hand REAL DEFAULT 0,
            investment REAL DEFAULT 0,
            receivables REAL DEFAULT 0,
            payables REAL DEFAULT 0,
            receivables_json TEXT,
            payables_json TEXT,
            created_at TEXT DEFAULT (datetime('now', 'localtime'))
        )
    """)

    # Daily Profit snapshots
    execute("""
        CREATE TABLE IF NOT EXISTS daily_profits (
            date_str TEXT PRIMARY KEY,
            cash_in_hand REAL DEFAULT 0,
            investment REAL DEFAULT 0,
            receivables REAL DEFAULT 0,
            payables REAL DEFAULT 0,
            receivables_json TEXT,
            payables_json TEXT,
            total_profit REAL DEFAULT 0
        )
    """)

    # Daily Cash Summaries — full schema with all breakdown columns
    execute("""
        CREATE TABLE IF NOT EXISTS daily_cash_summaries (
            date TEXT PRIMARY KEY,
            daily_sale REAL DEFAULT 0,
            total_left REAL DEFAULT 0,
            total_right REAL DEFAULT 0,
            right_cash REAL DEFAULT 0,
            cash_in_hand REAL DEFAULT 0,
            cash_drawer REAL DEFAULT 0,
            cash_change REAL DEFAULT 0,
            cash_other REAL DEFAULT 0,
            closing_diff REAL DEFAULT 0,
            comment TEXT
        )
    """)

    # Cash Close Manual — was completely missing, causing crashes on fresh installs
    execute("""
        CREATE TABLE IF NOT EXISTS cash_close_manual (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            side TEXT NOT NULL,
            description TEXT DEFAULT '',
            amount REAL DEFAULT 0,
            is_sync INTEGER DEFAULT 0
        )
    """)

    # 4. Backward-compat migrations for existing / older client databases.
    #    Every statement is wrapped in try/except — fails silently if already applied.
    migrations = [
        # cash_close_manual — older DBs may have table without is_sync
        "ALTER TABLE cash_close_manual ADD COLUMN is_sync INTEGER DEFAULT 0",
        # daily_cash_summaries — older DBs may lack cash breakdown columns
        "ALTER TABLE daily_cash_summaries ADD COLUMN right_cash REAL DEFAULT 0",
        "ALTER TABLE daily_cash_summaries ADD COLUMN cash_drawer REAL DEFAULT 0",
        "ALTER TABLE daily_cash_summaries ADD COLUMN cash_change REAL DEFAULT 0",
        "ALTER TABLE daily_cash_summaries ADD COLUMN cash_other REAL DEFAULT 0",
        # profit_reports — older DBs only had cash_in_hand + investment columns
        "ALTER TABLE profit_reports ADD COLUMN receivables REAL DEFAULT 0",
        "ALTER TABLE profit_reports ADD COLUMN payables REAL DEFAULT 0",
        "ALTER TABLE profit_reports ADD COLUMN receivables_json TEXT",
        "ALTER TABLE profit_reports ADD COLUMN payables_json TEXT",
        "ALTER TABLE profit_reports ADD COLUMN created_at TEXT DEFAULT (datetime('now', 'localtime'))",
        # settings — ensure report_password key exists in credit DB
        "INSERT OR IGNORE INTO settings (key, value) VALUES ('report_password', '1234')",
        # Stock Value migration
        "ALTER TABLE profit_reports ADD COLUMN stock_value REAL DEFAULT 0",
        "ALTER TABLE daily_profits ADD COLUMN stock_value REAL DEFAULT 0",
    ]
    for mode in ['credit', 'debit']:
        set_db_mode(mode)
        for sql in migrations:
            try:
                execute(sql)
            except:
                pass

    # 5. Also ensure report_password exists in debit DB settings
    set_db_mode('debit')
    try:
        execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('report_password', '1234')")
    except:
        pass

    # Reset to credit by default
    set_db_mode('credit')


# ─── Helpers ──────────────────────────────────────────────────────────────────

def fetch_one(query, params=()):
    conn = get_connection()
    try:
        return conn.execute(query, params).fetchone()
    finally:
        conn.close()

def fetch_all(query, params=()):
    conn = get_connection()
    try:
        return conn.execute(query, params).fetchall()
    finally:
        conn.close()

def execute(query, params=()):
    conn = get_connection()
    try:
        cursor = conn.execute(query, params)
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()

def execute_many(query, params_list):
    conn = get_connection()
    try:
        conn.executemany(query, params_list)
        conn.commit()
    finally:
        conn.close()