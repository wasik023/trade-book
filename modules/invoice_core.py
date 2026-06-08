# modules/invoice_core.py
from db.database import fetch_all, fetch_one, execute, set_db_mode, get_db_mode
import datetime

def _ensure_stock_record(product_id):
    row = fetch_one("SELECT qty FROM invoice_stock WHERE product_id=?", (product_id,))
    if not row:
        execute("INSERT INTO invoice_stock (product_id, qty) VALUES (?, 0)", (product_id,))

def get_all_products():
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        # Ensure is_active column exists
        try: execute("ALTER TABLE invoice_products ADD COLUMN is_active INTEGER DEFAULT 1")
        except: pass
        try: execute("ALTER TABLE invoice_products ADD COLUMN retail_price REAL DEFAULT 0")
        except: pass
        
        return fetch_all("SELECT p.*, COALESCE(s.qty, 0) as stock FROM invoice_products p LEFT JOIN invoice_stock s ON p.id = s.product_id WHERE p.is_active = 1 ORDER BY p.name ASC")
    finally:
        set_db_mode(orig)

def add_product(name, default_price, cost_price=0, code="", company="", batch_no="", retail_price=0):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        # Check for existing name (to handle soft-deleted products)
        existing_name = fetch_one("SELECT id, is_active FROM invoice_products WHERE name=?", (name,))
        if existing_name:
            if existing_name['is_active'] == 0:
                # Reactivate soft-deleted product
                pid = existing_name['id']
                # Still check if the NEW code is not taken by another ACTIVE product
                if code:
                    other = fetch_one("SELECT id FROM invoice_products WHERE code=? AND id != ? AND is_active=1", (code, pid))
                    if other:
                        raise ValueError(f"Product Code '{code}' is already assigned to another active product.")
                
                execute(
                    "UPDATE invoice_products SET is_active=1, default_price=?, cost_price=?, code=?, company=?, batch_no=?, retail_price=? WHERE id=?",
                    (default_price, cost_price, code, company, batch_no, retail_price, pid)
                )
                return pid
            else:
                raise ValueError(f"A product named '{name}' already exists in the catalog.")

        # Check for unique code among active products
        if code:
            existing_code = fetch_one("SELECT id FROM invoice_products WHERE code=? AND is_active=1", (code,))
            if existing_code:
                raise ValueError(f"Product Code '{code}' already exists.")

        pid = execute(
            "INSERT INTO invoice_products (name, default_price, cost_price, code, company, batch_no, retail_price, is_active) VALUES (?, ?, ?, ?, ?, ?, ?, 1)", 
            (name, default_price, cost_price, code, company, batch_no, retail_price)
        )
        execute(
            "INSERT OR IGNORE INTO invoice_stock (product_id, qty) VALUES (?, 0)", 
            (pid,)
        )
        return pid
    finally:
        set_db_mode(orig)

def update_product(product_id, name, default_price, cost_price=0, code="", company="", batch_no="", retail_price=0):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        # Check if code is being changed to something already taken by another product
        if code:
            existing = fetch_one("SELECT id FROM invoice_products WHERE code=? AND id != ?", (code, product_id))
            if existing:
                raise ValueError(f"Another product already uses Code '{code}'.")

        execute(
            """UPDATE invoice_products 
               SET name=?, default_price=?, cost_price=?, code=?, company=?, batch_no=?, retail_price=? 
               WHERE id=?""",
            (name, default_price, cost_price, code, company, batch_no, retail_price, int(product_id))
        )
        return True
    finally:
        set_db_mode(orig)

def add_stock(product_id, qty_to_add, comment="Manual In", new_cost=None, new_price=None, new_retail=None, new_batch=None):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        _ensure_stock_record(product_id)
        
        # Weighted Average Cost Calculation
        if new_cost is not None:
            # Get current stock and current cost
            prod = fetch_one("SELECT p.cost_price, s.qty FROM invoice_products p JOIN invoice_stock s ON p.id = s.product_id WHERE p.id=?", (product_id,))
            if prod:
                curr_qty = max(0, float(prod['qty']))
                curr_cost = float(prod['cost_price'] or 0)
                
                # Formula: ((Old Qty * Old Cost) + (New Qty * New Cost)) / (Old Qty + New Qty)
                total_qty = curr_qty + qty_to_add
                if total_qty > 0:
                    avg_cost = ((curr_qty * curr_cost) + (qty_to_add * new_cost)) / total_qty
                else:
                    avg_cost = new_cost
                
                execute("UPDATE invoice_products SET cost_price = ? WHERE id = ?", (avg_cost, product_id))

        execute("UPDATE invoice_stock SET qty = qty + ? WHERE product_id=?", (qty_to_add, product_id))
        execute("INSERT INTO invoice_stock_tx (product_id, type, qty, comment) VALUES (?, 'IN', ?, ?)", (product_id, qty_to_add, comment))
        
        # Update Retail/Sale prices if provided
        if new_price is not None:
            execute("UPDATE invoice_products SET default_price = ? WHERE id = ?", (new_price, product_id))
        if new_retail is not None:
            execute("UPDATE invoice_products SET retail_price = ? WHERE id = ?", (new_retail, product_id))
        if new_batch is not None:
            execute("UPDATE invoice_products SET batch_no = ? WHERE id = ?", (new_batch, product_id))
    finally:
        set_db_mode(orig)

def delete_product(product_id):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        # Soft delete: mark as inactive and clear the code so it can be reused
        execute("UPDATE invoice_products SET is_active = 0, code = NULL WHERE id = ?", (int(product_id),))
        return True
    finally:
        set_db_mode(orig)

def generate_purchase_number():
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        row = fetch_one("SELECT COUNT(id) as c FROM stock_purchases")
        count = row['c'] + 1 if row else 1
        year = datetime.datetime.now().year
        # PCH = Purchase
        return f"PCH-{str(year)[2:]}-{count:04d}"
    finally:
        set_db_mode(orig)

def save_stock_purchase(items_list, vendor_id="0", vendor_name="Local Stock"):
    """
    items_list: list of dicts from UI stock_items_list
    """
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        p_no = generate_purchase_number()
        total_cost = sum(item['total'] for item in items_list)
        
        # 1. Create Header
        p_id = execute("INSERT INTO stock_purchases (purchase_no, vendor_id, vendor_name, total_cost) VALUES (?, ?, ?, ?)", 
                      (p_no, vendor_id, vendor_name, total_cost))
        
        # 2. Add Items and Update Stock/Prices
        for item in items_list:
            # Save detail
            execute("""
                INSERT INTO stock_purchase_items 
                (purchase_id, product_id, qty, cost, sale_price, retail_price, batch_no) 
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (p_id, item['product_id'], item['qty'], item['cost'], item['sale'], item['retail'], item['batch_no']))
            
            # Apply stock update and WAC (Reuse existing add_stock logic)
            add_stock(item['product_id'], item['qty'], 
                      comment=f"Purchase: {p_no}", 
                      new_cost=item['cost'], 
                      new_price=item['sale'],
                      new_retail=item['retail'],
                      new_batch=item['batch_no'])
        
        return p_no
    finally:
        set_db_mode(orig)

def update_stock_purchase(purchase_id, items_list, vendor_id="0", vendor_name="Local Stock"):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        p_row = fetch_one("SELECT purchase_no FROM stock_purchases WHERE id=?", (purchase_id,))
        if not p_row: return None
        p_no = p_row['purchase_no']

        old_items = fetch_all("SELECT product_id, qty FROM stock_purchase_items WHERE purchase_id=?", (purchase_id,))
        for o in old_items:
            execute("UPDATE invoice_stock SET qty = qty - ? WHERE product_id=?", (o['qty'], o['product_id']))
            execute("INSERT INTO invoice_stock_tx (product_id, type, qty, comment) VALUES (?, 'OUT', ?, ?)", (o['product_id'], o['qty'], f"Reverted Stock Purchase Edit {p_no}"))
        
        execute("DELETE FROM stock_purchase_items WHERE purchase_id=?", (purchase_id,))

        total_cost = sum(item['total'] for item in items_list)
        execute("UPDATE stock_purchases SET vendor_id=?, vendor_name=?, total_cost=? WHERE id=?", 
                (vendor_id, vendor_name, total_cost, purchase_id))

        for item in items_list:
            execute("""
                INSERT INTO stock_purchase_items 
                (purchase_id, product_id, qty, cost, sale_price, retail_price, batch_no) 
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (purchase_id, item['product_id'], item['qty'], item['cost'], item['sale'], item['retail'], item['batch_no']))
            
            add_stock(item['product_id'], item['qty'], 
                      comment=f"Updated Purchase: {p_no}", 
                      new_cost=item['cost'], 
                      new_price=item['sale'],
                      new_retail=item['retail'],
                      new_batch=item['batch_no'])
        return p_no
    finally:
        set_db_mode(orig)

def get_stock_purchases(search_term=""):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        query = "SELECT * FROM stock_purchases WHERE 1=1"
        params = []
        if search_term:
            query += " AND (purchase_no LIKE ?)"
            params.append(f"%{search_term}%")
        query += " ORDER BY id DESC"
        return fetch_all(query, tuple(params))
    finally:
        set_db_mode(orig)

def get_stock_purchase_full(purchase_id):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        p = fetch_one("SELECT * FROM stock_purchases WHERE id=?", (purchase_id,))
        if not p: return None
        items = fetch_all("""
            SELECT spi.*, p.name 
            FROM stock_purchase_items spi
            JOIN invoice_products p ON spi.product_id = p.id 
            WHERE spi.purchase_id = ?
        """, (purchase_id,))
        return {'purchase': dict(p), 'items': [dict(i) for i in items]}
    finally:
        set_db_mode(orig)

def get_adjacent_stock_purchase(current_id, direction):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        if direction == 'next':
            row = fetch_one("SELECT id FROM stock_purchases WHERE id > ? ORDER BY id ASC LIMIT 1", (current_id,))
        else:
            row = fetch_one("SELECT id FROM stock_purchases WHERE id < ? ORDER BY id DESC LIMIT 1", (current_id,))
        
        if row:
            return get_stock_purchase_full(row['id'])
        return None
    finally:
        set_db_mode(orig)

def generate_invoice_number():
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        # Get count
        row = fetch_one("SELECT COUNT(id) as c FROM invoices")
        count = row['c'] + 1 if row else 1
        year = datetime.datetime.now().year
        return f"INV-{str(year)[2:]}-{count:04d}"
    finally:
        set_db_mode(orig)

def save_invoice(customer_name, date_str, items_list, discount, mobile="", address="", ntn=""):
    """
    items_list: list of dicts: {'product_id': int, 'qty': float, 'rate': float, 'discount': float}
    """
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        subtotal = sum(i['qty'] * i['rate'] for i in items_list)
        net_total = subtotal - discount
        invoice_no = generate_invoice_number()
        
        inv_id = execute(
            "INSERT INTO invoices (invoice_no, customer_name, mobile, address, ntn, date, subtotal, discount, net_total) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (invoice_no, customer_name, mobile, address, ntn, date_str, subtotal, discount, net_total)
        )
        for item in items_list:
            pid = item['product_id']
            qty = item['qty']
            rate = item['rate']
            disc = item.get('discount', 0)
            total = (qty * rate) - disc
            
            # Deduct stock
            _ensure_stock_record(pid)
            execute("UPDATE invoice_stock SET qty = qty - ? WHERE product_id=?", (qty, pid))
            execute("INSERT INTO invoice_stock_tx (product_id, type, qty, comment) VALUES (?, 'OUT', ?, ?)", (pid, qty, f"Invoice {invoice_no}"))
            
            # Add invoice item (Record cost_price for profit tracking)
            prod_info = fetch_one("SELECT cost_price FROM invoice_products WHERE id=?", (pid,))
            c_price = prod_info['cost_price'] if prod_info else 0

            execute(
                "INSERT INTO invoice_items (invoice_id, product_id, qty, rate, cost_price, discount, total) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (inv_id, pid, qty, rate, c_price, disc, total)
            )
            
        return invoice_no
    finally:
        set_db_mode(orig)

def update_invoice(invoice_id, customer_name, date_str, items_list, discount, mobile="", address="", ntn=""):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        inv_row = fetch_one("SELECT invoice_no FROM invoices WHERE id=?", (invoice_id,))
        if not inv_row: return None
        invoice_no = inv_row['invoice_no']

        old_items = fetch_all("SELECT product_id, qty FROM invoice_items WHERE invoice_id=?", (invoice_id,))
        for o in old_items:
            execute("UPDATE invoice_stock SET qty = qty + ? WHERE product_id=?", (o['qty'], o['product_id']))
            execute("INSERT INTO invoice_stock_tx (product_id, type, qty, comment) VALUES (?, 'IN', ?, ?)", (o['product_id'], o['qty'], f"Reverted Invoice Edit {invoice_no}"))
        
        execute("DELETE FROM invoice_items WHERE invoice_id=?", (invoice_id,))

        subtotal = sum(i['qty'] * i['rate'] for i in items_list)
        net_total = subtotal - discount
        
        execute(
            "UPDATE invoices SET customer_name=?, mobile=?, address=?, ntn=?, date=?, subtotal=?, discount=?, net_total=? WHERE id=?",
            (customer_name, mobile, address, ntn, date_str, subtotal, discount, net_total, invoice_id)
        )

        for item in items_list:
            pid = item['product_id']
            qty = item['qty']
            rate = item['rate']
            disc = item.get('discount', 0)
            total = (qty * rate) - disc
            
            _ensure_stock_record(pid)
            execute("UPDATE invoice_stock SET qty = qty - ? WHERE product_id=?", (qty, pid))
            execute("INSERT INTO invoice_stock_tx (product_id, type, qty, comment) VALUES (?, 'OUT', ?, ?)", (pid, qty, f"Updated Invoice {invoice_no}"))
            
            prod_info = fetch_one("SELECT cost_price FROM invoice_products WHERE id=?", (pid,))
            c_price = prod_info['cost_price'] if prod_info else 0

            execute(
                "INSERT INTO invoice_items (invoice_id, product_id, qty, rate, cost_price, discount, total) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (invoice_id, pid, qty, rate, c_price, disc, total)
            )
            
        return invoice_no
    finally:
        set_db_mode(orig)

def get_invoices(date_from=None, date_to=None, search_term=""):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        query = "SELECT * FROM invoices WHERE 1=1"
        params = []
        if date_from:
            query += " AND date >= ?"
            params.append(date_from)
        if date_to:
            query += " AND date <= ?"
            params.append(date_to)
            
        if search_term:
            # Search by Customer Name, Invoice No, OR Product Name inside the invoice
            query += """ AND (
                customer_name LIKE ? 
                OR invoice_no LIKE ? 
                OR id IN (
                    SELECT ii.invoice_id 
                    FROM invoice_items ii 
                    JOIN invoice_products ip ON ii.product_id = ip.id 
                    WHERE ip.name LIKE ?
                )
            )"""
            params.append(f"%{search_term}%")
            params.append(f"%{search_term}%")
            params.append(f"%{search_term}%")
            
        query += " ORDER BY id DESC"
        return fetch_all(query, tuple(params))
    finally:
        set_db_mode(orig)

def get_invoice_full(invoice_id):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        inv = fetch_one("SELECT * FROM invoices WHERE id=?", (invoice_id,))
        if not inv: return None
        items = fetch_all("""
            SELECT ii.*, p.name 
            FROM invoice_items ii 
            JOIN invoice_products p ON ii.product_id = p.id 
            WHERE ii.invoice_id = ?
        """, (invoice_id,))
        return {'invoice': dict(inv), 'items': [dict(i) for i in items]}
    finally:
        set_db_mode(orig)

def get_invoice_by_no(inv_no):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        inv = fetch_one("SELECT id FROM invoices WHERE invoice_no = ?", (inv_no,))
        if inv:
            return get_invoice_full(inv['id'])
        return None
    finally:
        set_db_mode(orig)

def get_adjacent_invoice(current_id, direction):
    """direction: 'next' or 'prev'"""
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        if direction == 'next':
            # Next is usually a higher ID if we go chronological, 
            # but user might mean 'next' as in 'newer' (higher id) or 'older' (lower id).
            # We'll use ID order for simplicity.
            row = fetch_one("SELECT id FROM invoices WHERE id > ? ORDER BY id ASC LIMIT 1", (current_id,))
        else:
            row = fetch_one("SELECT id FROM invoices WHERE id < ? ORDER BY id DESC LIMIT 1", (current_id,))
        
        if row:
            return get_invoice_full(row['id'])
        return None
    finally:
        set_db_mode(orig)

def get_analytics_summary(date_str=None):
    """Get Sale/Profit for a specific day or date range."""
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        if not date_str:
            date_str = datetime.datetime.now().strftime('%Y-%m-%d')
        
        def _get_day_totals(d_str):
            row = fetch_one("""
                SELECT 
                    COALESCE(SUM(ii.total), 0) as total_sale,
                    COALESCE(SUM((ii.rate - ii.cost_price) * ii.qty), 0) as gross_profit
                FROM invoice_items ii
                JOIN invoices i ON ii.invoice_id = i.id
                WHERE date(i.created_at, 'localtime') = ?
            """, (d_str,))
            disc = fetch_one("SELECT COALESCE(SUM(discount), 0) as d FROM invoices WHERE date(created_at, 'localtime')=?", (d_str,))
            
            # Fetch Expenses for the day
            exp_row = fetch_one("SELECT COALESCE(SUM(amount), 0) as e FROM expenses WHERE date = ?", (d_str,))
            
            return {
                'sale': row['total_sale'] - disc['d'],
                'gross_profit': row['gross_profit'] - disc['d'],
                'expenses': exp_row['e'],
                'net_profit': row['gross_profit'] - disc['d'] - exp_row['e'],
                'profit': row['gross_profit'] - disc['d'] - exp_row['e']
            }

        return _get_day_totals(date_str)
    finally:
        set_db_mode(orig)

def get_daily_sales_analytics(days=30):
    """Last 30 days breakdown."""
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        query = f"""
            SELECT 
                i.date, 
                SUM(ii.total) - SUM(i.discount * (ii.total / i.subtotal)) as sale,
                SUM((ii.rate - ii.cost_price) * ii.qty) - SUM(i.discount * (ii.total / i.subtotal)) as profit
            FROM invoice_items ii
            JOIN invoices i ON ii.invoice_id = i.id
            WHERE i.date >= date('now', '-{days} days')
            GROUP BY i.date
            ORDER BY i.date ASC
        """
        # Note: The discount distribution is a bit complex in SQL, 
        # simpler to just get totals and subtract total discount per day.
        query_simple = f"""
            SELECT 
                date(i.created_at, 'localtime') as day,
                SUM(ii.total) as raw_sale,
                SUM((ii.rate - ii.cost_price) * ii.qty) as raw_profit
            FROM invoice_items ii
            JOIN invoices i ON ii.invoice_id = i.id
            WHERE i.created_at >= datetime('now', 'localtime', '-{days} days')
            GROUP BY day
        """
        rows = fetch_all(query_simple)
        
        # Get discounts separately
        discs = fetch_all(f"SELECT date(created_at, 'localtime') as day, SUM(discount) as d FROM invoices WHERE created_at >= datetime('now', 'localtime', '-{days} days') GROUP BY day")
        disc_map = {d['day']: d['d'] for d in discs}
        
        # Get expenses separately
        exps = fetch_all(f"SELECT date, SUM(amount) as e FROM expenses WHERE date >= date('now', 'localtime', '-{days} days') GROUP BY date")
        exp_map = {e['date']: e['e'] for e in exps}
        
        final = []
        for r in rows:
            d = r['day']
            disc = disc_map.get(d, 0)
            exp = exp_map.get(d, 0)
            final.append({
                'date': d,
                'sale': r['raw_sale'] - disc,
                'gross_profit': r['raw_profit'] - disc,
                'expenses': exp,
                'profit': r['raw_profit'] - disc - exp # Net Profit
            })
        return final
    finally:
        set_db_mode(orig)

def get_monthly_sales_analytics(months=12):
    """Last 12 months breakdown."""
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        query = f"""
            SELECT 
                strftime('%Y-%m', i.created_at, 'localtime') as month,
                SUM(ii.total) as raw_sale,
                SUM((ii.rate - ii.cost_price) * ii.qty) as raw_profit
            FROM invoice_items ii
            JOIN invoices i ON ii.invoice_id = i.id
            WHERE i.created_at >= datetime('now', 'localtime', '-{months} months')
            GROUP BY month
            ORDER BY month ASC
        """
        rows = fetch_all(query)
        
        discs = fetch_all(f"SELECT strftime('%Y-%m', created_at, 'localtime') as month, SUM(discount) as d FROM invoices WHERE created_at >= datetime('now', 'localtime', '-{months} months') GROUP BY month")
        disc_map = {d['month']: d['d'] for d in discs}
        
        exps = fetch_all(f"SELECT strftime('%Y-%m', date) as month, SUM(amount) as e FROM expenses WHERE date >= date('now', 'localtime', '-{months} months') GROUP BY month")
        exp_map = {e['month']: e['e'] for e in exps}
        
        final = []
        for r in rows:
            m = r['month']
            disc = disc_map.get(m, 0)
            exp = exp_map.get(m, 0)
            final.append({
                'month': m,
                'sale': r['raw_sale'] - disc,
                'gross_profit': r['raw_profit'] - disc,
                'expenses': exp,
                'profit': r['raw_profit'] - disc - exp # Net Profit
            })
        return final
    finally:
        set_db_mode(orig)

def get_invoice_profit_analytics(limit=15, offset=0, start_date=None, end_date=None):
    """Detailed invoice-level profit log with pagination and date filtering."""
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        where_clause = ""
        params = []
        if start_date and end_date:
            where_clause = "WHERE date(i.created_at, 'localtime') BETWEEN ? AND ?"
            params.extend([start_date, end_date])
        else:
            where_clause = "WHERE i.created_at >= datetime('now', 'localtime', '-30 days')"
            
        sql = f"""
            SELECT 
                i.invoice_no,
                i.customer_name,
                i.date,
                date(i.created_at, 'localtime') as date_iso,
                i.net_total as sale,
                (SELECT SUM((ii.rate - ii.cost_price) * ii.qty) FROM invoice_items ii WHERE ii.invoice_id = i.id) - i.discount as profit
            FROM invoices i
            {where_clause}
            ORDER BY i.id DESC
            LIMIT ? OFFSET ?
        """
        params.extend([limit, offset])
        rows = fetch_all(sql, tuple(params))
        return [dict(r) for r in rows]
    finally:
        set_db_mode(orig)

def get_analytics_total_count(start_date=None, end_date=None):
    """Get total invoices for a period for pagination."""
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        if start_date and end_date:
            row = fetch_one("SELECT COUNT(*) as cnt FROM invoices WHERE date(created_at, 'localtime') BETWEEN ? AND ?", (start_date, end_date))
        else:
            row = fetch_one("SELECT COUNT(*) as cnt FROM invoices WHERE created_at >= datetime('now', 'localtime', '-30 days')")
        return row['cnt'] if row else 0
    finally:
        set_db_mode(orig)

# --- EXPENSE MANAGEMENT ---

def get_expenses(start_date=None, end_date=None, category=None):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        query = "SELECT * FROM expenses WHERE 1=1"
        params = []
        if start_date:
            query += " AND date >= ?"
            params.append(start_date)
        if end_date:
            query += " AND date <= ?"
            params.append(end_date)
        if category:
            query += " AND category = ?"
            params.append(category)
        query += " ORDER BY date DESC, id DESC"
        return [dict(r) for r in fetch_all(query, tuple(params))]
    finally:
        set_db_mode(orig)

def get_total_expenses(start_date=None, end_date=None):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        query = "SELECT COALESCE(SUM(amount), 0) as total FROM expenses WHERE 1=1"
        params = []
        if start_date:
            query += " AND date >= ?"
            params.append(start_date)
        if end_date:
            query += " AND date <= ?"
            params.append(end_date)
        res = fetch_one(query, tuple(params))
        return res['total'] if res else 0
    finally:
        set_db_mode(orig)

def add_expense(amount, category, description="", date_str=None):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        if not date_str:
            date_str = datetime.date.today().strftime("%Y-%m-%d")
        return execute(
            "INSERT INTO expenses (amount, category, description, date) VALUES (?, ?, ?, ?)",
            (amount, category, description, date_str)
        )
    finally:
        set_db_mode(orig)

def delete_expense(expense_id):
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        execute("DELETE FROM expenses WHERE id = ?", (int(expense_id),))
    finally:
        set_db_mode(orig)

def get_expense_categories():
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        rows = fetch_all("SELECT DISTINCT category FROM expenses WHERE category IS NOT NULL AND category != ''")
        cats = [r['category'] for r in rows]
        # Provide some defaults if the list is empty or short
        defaults = ["Salary", "Rent", "Bills", "Daily Refreshments", "Fuel/Transport", "Maintenance", "Misc"]
        for d in defaults:
            if d not in cats:
                cats.append(d)
        return sorted(cats)
    finally:
        set_db_mode(orig)

def get_expense_months():
    orig = get_db_mode()
    set_db_mode('invoice')
    try:
        # Get unique months from expenses table
        # Format: YYYY-MM
        rows = fetch_all("SELECT DISTINCT strftime('%Y-%m', date) as m FROM expenses WHERE date IS NOT NULL ORDER BY m DESC")
        months = [r['m'] for r in rows]
        
        # Ensure current month is always in the list
        curr = datetime.date.today().strftime("%Y-%m")
        if curr not in months:
            # Re-sort to keep descending order
            months.append(curr)
            months = sorted(list(set(months)), reverse=True)
            
        return months
    finally:
        set_db_mode(orig)
