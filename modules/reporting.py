from db.database import fetch_one, set_db_mode, get_db_mode, execute, fetch_all as db_fetch_all
import json


def get_khata_summary(mode='credit'):
    """Fetch total customers/vendors and net outstanding for credit or debit book."""
    orig = get_db_mode()
    set_db_mode(mode)
    try:
        query = """
            SELECT 
                COUNT(id) as total_count,
                SUM(current_balance) as total_outstanding
            FROM (
                SELECT 
                    c.id,
                    (c.opening_balance + 
                     IFNULL(SUM(CASE WHEN t.type = 'credit' THEN t.amount ELSE 0 END), 0) - 
                     IFNULL(SUM(CASE WHEN t.type IN ('received', 'debit') THEN t.amount ELSE 0 END), 0)
                    ) as current_balance
                FROM customers c
                LEFT JOIN transactions t ON c.id = t.customer_id
                WHERE c.is_active = 1
                GROUP BY c.id
            )
        """
        res = fetch_one(query)
        return {
            'count': res['total_count'] or 0,
            'amount': round(res['total_outstanding'] or 0.0, 2)
        }
    finally:
        set_db_mode(orig)

def get_khata_details(mode='credit'):
    """Fetch individual customer/vendor balances for detailing."""
    orig = get_db_mode()
    set_db_mode(mode)
    try:
        query = """
            SELECT 
                c.id,
                c.name,
                c.phone,
                (c.opening_balance + 
                 IFNULL(SUM(CASE WHEN t.type = 'credit' THEN t.amount ELSE 0 END), 0) - 
                 IFNULL(SUM(CASE WHEN t.type IN ('received', 'debit') THEN t.amount ELSE 0 END), 0)
                ) as current_balance
            FROM customers c
            LEFT JOIN transactions t ON c.id = t.customer_id
            WHERE c.is_active = 1
            GROUP BY c.id
            HAVING current_balance != 0
            ORDER BY c.name ASC
        """
        rows = db_fetch_all(query)
        return [dict(r) for r in rows]
    finally:
        set_db_mode(orig)

def get_current_outstanding_stats():
    credit = get_khata_summary('credit')
    debit = get_khata_summary('debit')
    return {'receivables': credit['amount'], 'payables': debit['amount']}

def save_monthly_report_input(month_str, cash, investment, stock=0, receivables=None, payables=None, r_json=None, p_json=None):
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        if receivables is not None and payables is not None:
            execute("""
                INSERT INTO profit_reports (month_year, cash_in_hand, investment, stock_value, receivables, payables, receivables_json, payables_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(month_year) DO UPDATE SET
                    cash_in_hand = excluded.cash_in_hand,
                    investment = excluded.investment,
                    stock_value = excluded.stock_value,
                    receivables = excluded.receivables,
                    payables = excluded.payables,
                    receivables_json = excluded.receivables_json,
                    payables_json = excluded.payables_json
            """, (month_str, cash, investment, stock, receivables, payables, r_json, p_json))
        else:
            execute("""
                INSERT INTO profit_reports (month_year, cash_in_hand, investment, stock_value)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(month_year) DO UPDATE SET
                    cash_in_hand = excluded.cash_in_hand,
                    investment = excluded.investment,
                    stock_value = excluded.stock_value
            """, (month_str, cash, investment, stock))
    finally:
        set_db_mode(orig)

def get_saved_monthly_report(month_str):
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        res = fetch_one("SELECT * FROM profit_reports WHERE month_year=?", (month_str,))
        if res: 
            res_dict = dict(res)
            return {
                'cash': res_dict['cash_in_hand'], 
                'investment': res_dict['investment'],
                'stock': res_dict.get('stock_value', 0.0),
                'receivables': res_dict['receivables'],
                'payables': res_dict['payables'],
                'receivables_json': res_dict.get('receivables_json'),
                'payables_json': res_dict.get('payables_json'),
                'exists': True
            }
        return {'cash': 0.0, 'investment': 0.0, 'stock': 0.0, 'receivables': 0.0, 'payables': 0.0, 'receivables_json': None, 'payables_json': None, 'exists': False}
    finally:
        set_db_mode(orig)

def get_monthly_reports_history():
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        rows = db_fetch_all("SELECT * FROM profit_reports ORDER BY month_year DESC")
        return [dict(r) for r in rows]
    finally:
        set_db_mode(orig)

def get_cash_close_data(date_str):
    """Fetch stored manual and synchronized entries for a day."""
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        entries = db_fetch_all("SELECT id, description, amount, side, is_sync FROM cash_close_manual WHERE date=?", (date_str,))
        
        left = []
        right = []
        cash_in_hand_list = []
        right_cash = 0.0
        
        for r in entries:
            item = {'id': r['id'], 'desc': r['description'], 'amount': r['amount'], 'is_auto': bool(r['is_sync'])}
            if r['side'] == 'left': 
                left.append(item)
            elif r['side'] == 'right': 
                right.append(item)
            elif r['side'] == 'right_cash':
                right_cash = r['amount']
            elif r['side'] == 'cash_in_hand':
                cash_in_hand_list.append(item)
                
        return {'left': left, 'right': right, 'right_cash': right_cash, 'cash_in_hand_list': cash_in_hand_list}
    finally:
        set_db_mode(orig)

def sync_cash_close_data(date_str):
    """Refetch fresh data from books and populate the editable cash close table.

    LEFT side (Outflows):
      - Debit book  → New Purchase Bills and Payments made to vendors
      - Credit book → New Sales Bills issued that day (if final balance > 0)
    """
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        # 1. Clear existing synced entries for this date
        execute("DELETE FROM cash_close_manual WHERE date=? AND is_sync=1", (date_str,))

        # ── 2. Credit Book: Today's Bills (if final balance > 0) ───
        set_db_mode('credit')
        # Fetch today's bills
        c_txs = db_fetch_all(
            "SELECT customer_id, SUM(amount) as total_bill FROM transactions WHERE date=? AND type='credit' GROUP BY customer_id",
            (date_str,)
        )
        
        for tx in c_txs:
            cid, today_bill = tx['customer_id'], tx['total_bill']
            
            # Calculate final balance as of end of today (Opening + All txs up to today)
            cust = fetch_one("SELECT opening_balance, name FROM customers WHERE id=?", (cid,))
            if not cust: continue
            
            history = fetch_one("""
                SELECT 
                    SUM(CASE WHEN date <= ? AND type='credit' THEN amount ELSE 0 END) as total_credit,
                    SUM(CASE WHEN date <= ? AND type IN ('received', 'debit') THEN amount ELSE 0 END) as total_out
                FROM transactions WHERE customer_id=?
            """, (date_str, date_str, cid))
            
            final_bal = float(cust['opening_balance'] or 0) + float(history['total_credit'] or 0) - float(history['total_out'] or 0)
            
            if final_bal > 0:
                add_cash_close_entry(date_str, 'left', f"{cust['name']} (New Bill)", today_bill, is_sync=1)

        # ── 3. Debit Book: Purchase Bills and Payments ───
        set_db_mode('debit')
        # 3.1. Purchase Bills (type='credit')
        p_txs = db_fetch_all(
            "SELECT customer_id as vendor_id, SUM(amount) as total_bill FROM transactions WHERE date=? AND type='credit' GROUP BY customer_id",
            (date_str,)
        )
        # 3.2. Payments (type IN ('received', 'debit'))
        v_txs = db_fetch_all(
            "SELECT customer_id AS vendor_id, SUM(amount) as total_paid FROM transactions WHERE date=? AND type IN ('received', 'debit') GROUP BY customer_id",
            (date_str,)
        )
        
        # Get all involved vendor IDs
        all_vids = list(set([t['vendor_id'] for t in p_txs] + [t['vendor_id'] for t in v_txs]))
        vendors = {}
        if all_vids:
            placeholders = ','.join('?' * len(all_vids))
            rows = db_fetch_all(f"SELECT id, name FROM customers WHERE id IN ({placeholders})", all_vids)
            vendors = {r['id']: r['name'] for r in rows}

        set_db_mode('credit') # Switch back to credit DB to save results
        
        for tx in p_txs:
            name = vendors.get(tx['vendor_id'], f"Vendor #{tx['vendor_id']}")
            add_cash_close_entry(date_str, 'left', f"{name} (Purchase Bill)", tx['total_bill'], is_sync=1)
            
        for tx in v_txs:
            name = vendors.get(tx['vendor_id'], f"Vendor #{tx['vendor_id']}")
            add_cash_close_entry(date_str, 'left', f"{name} (Amount Paid)", tx['total_paid'], is_sync=1)

    finally:
        set_db_mode(orig)

def add_cash_close_entry(date_str, side, description, amount, is_sync=0):
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        execute("INSERT INTO cash_close_manual (date, side, description, amount, is_sync) VALUES (?, ?, ?, ?, ?)", (date_str, side, description, amount, is_sync))
    finally:
        set_db_mode(orig)

def delete_cash_close_entry(entry_id):
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        execute("DELETE FROM cash_close_manual WHERE id = ?", (entry_id,))
    finally:
        set_db_mode(orig)

def update_cash_close_entry(entry_id, amount):
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        execute("UPDATE cash_close_manual SET amount = ? WHERE id = ?", (amount, entry_id))
    finally:
        set_db_mode(orig)

def update_cash_close_desc(entry_id, desc):
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        execute("UPDATE cash_close_manual SET description = ? WHERE id = ?", (desc, entry_id))
    finally:
        set_db_mode(orig)

def save_daily_cash_summary(date_str, sale, t_left, t_right, r_cash, cih, diff, cd=0, cc=0, co=0, comment=""):
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        execute("""
            INSERT INTO daily_cash_summaries (date, daily_sale, total_left, total_right, right_cash, cash_in_hand, cash_drawer, cash_change, cash_other, closing_diff, comment)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                daily_sale = excluded.daily_sale,
                total_left = excluded.total_left,
                total_right = excluded.total_right,
                right_cash = excluded.right_cash,
                cash_in_hand = excluded.cash_in_hand,
                cash_drawer = excluded.cash_drawer,
                cash_change = excluded.cash_change,
                cash_other = excluded.cash_other,
                closing_diff = excluded.closing_diff,
                comment = excluded.comment
        """, (date_str, sale, t_left, t_right, r_cash, cih, cd, cc, co, diff, comment))
    finally:
        set_db_mode(orig)

def get_daily_cash_summary(date_str):
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        res = fetch_one("SELECT * FROM daily_cash_summaries WHERE date=?", (date_str,))
        return dict(res) if res else None
    finally:
        set_db_mode(orig)

def get_daily_cash_history():
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        rows = db_fetch_all("SELECT * FROM daily_cash_summaries ORDER BY date ASC")
        return [dict(r) for r in rows]
    finally:
        set_db_mode(orig)

def save_cash_close_right_cash(date_str, amount):
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        res = fetch_one("SELECT id FROM cash_close_manual WHERE date=? AND side='right_cash'", (date_str,))
        if res: execute("UPDATE cash_close_manual SET amount=? WHERE id=?", (amount, res['id']))
        else: execute("INSERT INTO cash_close_manual (date, side, description, amount, is_sync) VALUES (?, 'right_cash', 'Physical Cash', ?, 0)", (date_str, amount))
    finally:
        set_db_mode(orig)

def get_global_financial_summary():
    credit = get_khata_summary('credit')
    debit = get_khata_summary('debit')
    return {'credit': credit, 'debit': debit, 'net': round(credit['amount'] - debit['amount'], 2)}

def get_monthly_summary_stats(month_str):
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        c_res = fetch_one("SELECT SUM(amount) as s FROM transactions WHERE date LIKE ? AND type='credit'", (f"{month_str}%",))
        set_db_mode('debit')
        d_res = fetch_one("SELECT SUM(amount) as s FROM transactions WHERE date LIKE ? AND type='credit'", (f"{month_str}%",))
        return {'credits': round(float(c_res['s'] or 0.0), 2), 'debits': round(float(d_res['s'] or 0.0), 2)}
    finally:
        set_db_mode(orig)

def get_daily_summary_stats(date_str):
    return get_monthly_summary_stats(date_str[:7])

def save_daily_profit(date_str, cash, investment, stock, receivables, payables, r_json, p_json):
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        total_profit = cash + stock + receivables - payables - investment
        execute("""
            INSERT INTO daily_profits (date_str, cash_in_hand, investment, stock_value, receivables, payables, receivables_json, payables_json, total_profit)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date_str) DO UPDATE SET
                cash_in_hand = excluded.cash_in_hand,
                investment = excluded.investment,
                stock_value = excluded.stock_value,
                receivables = excluded.receivables,
                payables = excluded.payables,
                receivables_json = excluded.receivables_json,
                payables_json = excluded.payables_json,
                total_profit = excluded.total_profit
        """, (date_str, cash, investment, stock, receivables, payables, r_json, p_json, total_profit))
    finally:
        set_db_mode(orig)

def get_saved_daily_profit(date_str):
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        res = fetch_one("SELECT * FROM daily_profits WHERE date_str=?", (date_str,))
        if res:
            d = dict(res)
            d['exists'] = True
            return d
        return {'cash_in_hand': 0.0, 'investment': 0.0, 'stock_value': 0.0, 'receivables': 0.0, 'payables': 0.0, 'total_profit': 0.0, 'receivables_json': None, 'payables_json': None, 'exists': False}
    finally:
        set_db_mode(orig)

def get_last_daily_profit_before(date_str):
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        month_prefix = date_str[:7]
        res = fetch_one("SELECT * FROM daily_profits WHERE date_str < ? AND date_str LIKE ? ORDER BY date_str DESC LIMIT 1", (date_str, f"{month_prefix}%"))
        if res:
            d = dict(res)
            d['exists'] = True
            return d
        return {'total_profit': 0.0, 'exists': False}
    finally:
        set_db_mode(orig)

def get_daily_profits_history():
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        rows = db_fetch_all("SELECT date_str, total_profit FROM daily_profits ORDER BY date_str DESC")
        return [dict(r) for r in rows]
    finally:
        set_db_mode(orig)

def delete_daily_profit(date_str):
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        from db.database import execute
        execute("DELETE FROM daily_profits WHERE date_str=?", (date_str,))
    finally:
        set_db_mode(orig)

