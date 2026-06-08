from db.database import fetch_all, fetch_one, execute, set_db_mode, get_db_mode
import sqlite3

def get_all_customers(search=''):
    """Fetch all active customers, optionally filtering by name or city."""
    orig = get_db_mode()
    if orig in ['invoice', 'inventory']: set_db_mode('credit')
    try:
        query = "SELECT * FROM customers WHERE is_active = 1"
        params = ()
        if search:
            query += " AND (name LIKE ? OR city LIKE ?)"
            term = f"%{search}%"
            params = (term, term)
        query += " ORDER BY name COLLATE NOCASE ASC"
        return fetch_all(query, params)
    finally:
        set_db_mode(orig)

def delete_customer(customer_id):
    """
    Delete a customer and all their data.
    Only allowed if the current balance is 0.00.
    The deleted ID becomes available for reuse.
    """
    balance = get_customer_balance(customer_id)
    if abs(balance) > 0.01:  # Allow for small floating point noise, but basically 0
        raise ValueError("Before deleting this customer you need to clear the Balance")

    # If balance is 0, we perform a hard delete to free up the ID.
    # We must delete dependent records first due to FOREIGN KEY constraints.
    execute("DELETE FROM transactions WHERE customer_id = ?", (customer_id,))
    execute("DELETE FROM daily_balances WHERE customer_id = ?", (customer_id,))
    execute("DELETE FROM customers WHERE id = ?", (customer_id,))
    
    # Reset the auto-increment sequence to the current max ID
    # so the deleted ID can be reused by auto-assignment
    from db.database import fetch_one as db_fetch_one
    max_row = db_fetch_one("SELECT MAX(id) as max_id FROM customers")
    max_id = max_row['max_id'] if max_row and max_row['max_id'] else 0
    execute("UPDATE sqlite_sequence SET seq = ? WHERE name = 'customers'", (max_id,))

def get_customer_balance(customer_id):
    """
    Calculate current balance. 
    Balance: +credit (they bought on credit), -received (they paid us).
    """
    orig = get_db_mode()
    if orig in ['invoice', 'inventory']: set_db_mode('credit')
    try:
        query = """
            SELECT 
                c.opening_balance,
                IFNULL(SUM(CASE WHEN t.type = 'credit' THEN t.amount ELSE 0 END), 0) as total_credit,
                IFNULL(SUM(CASE WHEN t.type = 'received' THEN t.amount ELSE 0 END), 0) as total_received
            FROM customers c
            LEFT JOIN transactions t ON c.id = t.customer_id
            WHERE c.id = ?
        """
        row = fetch_one(query, (customer_id,))
        if row:
            return row['opening_balance'] + row['total_credit'] - row['total_received']
        return 0.0
    finally:
        set_db_mode(orig)

def add_customer(name, city, phone, balance, customer_id=None):
    if not name or not city:
        raise ValueError("Name and City are required.")
    
    try:
        if customer_id:
            query = """
                INSERT INTO customers (id, name, city, phone, opening_balance)
                VALUES (?, ?, ?, ?, ?)
            """
            execute(query, (customer_id, name, city, phone, balance))
            return customer_id
        else:
            query = """
                INSERT INTO customers (name, city, phone, opening_balance)
                VALUES (?, ?, ?, ?)
            """
            return execute(query, (name, city, phone, balance))
    except sqlite3.IntegrityError:
        raise ValueError(f"Customer ID {customer_id} already exists!")

def update_customer(customer_id, name, city, phone, balance):
    if not name or not city:
        raise ValueError("Name and City are required.")
    
    query = """
        UPDATE customers 
        SET name = ?, city = ?, phone = ?, opening_balance = ?
        WHERE id = ?
    """
    execute(query, (name, city, phone, balance, customer_id))

def get_customer_by_id(customer_id):
    orig = get_db_mode()
    if orig in ['invoice', 'inventory']: set_db_mode('credit')
    try:
        query = "SELECT * FROM customers WHERE id = ?"
        return fetch_one(query, (customer_id,))
    finally:
        set_db_mode(orig)

def get_customer_by_name(name):
    """Fetch a customer by their exact name (case-insensitive)."""
    orig = get_db_mode()
    if orig in ['invoice', 'inventory']: set_db_mode('credit')
    try:
        query = "SELECT * FROM customers WHERE name = ? COLLATE NOCASE AND is_active = 1"
        return fetch_one(query, (name,))
    finally:
        set_db_mode(orig)

def get_customer_names_for_autocomplete():
    """Return a list of active customer Name and ID."""
    orig = get_db_mode()
    if orig in ['invoice', 'inventory']: set_db_mode('credit')
    try:
        rows = fetch_all("SELECT id, name FROM customers WHERE is_active = 1 ORDER BY name ASC")
        return [f"{r['name']} - {r['id']}" for r in rows]
    finally:
        set_db_mode(orig)
