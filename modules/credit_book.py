# modules/credit_book.py
from db.database import fetch_all, fetch_one, get_db_mode, set_db_mode
from datetime import date


def get_credit_book_rows(selected_date=None):
    """
    Build the Credit Book table for a given date.
    """
    if selected_date is None:
        selected_date = date.today().strftime('%Y-%m-%d')

    orig = get_db_mode()
    # If in a mode that lacks khata tables, default to credit
    if orig in ['invoice', 'inventory']: set_db_mode('credit')
    try:
        # Step 1: Get all active customers
        customers = fetch_all(
            """SELECT id, name, city, phone, opening_balance
               FROM customers
               WHERE is_active = 1
               ORDER BY name ASC"""
        )

        rows = []

        for c in customers:
            customer_id = c['id']

            # Step 2: Balance BEFORE selected_date
            before = fetch_one(
                """SELECT
                       COALESCE(SUM(CASE WHEN type = 'credit' THEN amount ELSE 0 END), 0) AS total_credit,
                       COALESCE(SUM(CASE WHEN type IN ('received','debit') THEN amount ELSE 0 END), 0) AS total_out
                   FROM transactions
                   WHERE customer_id = ? AND date < ?""",
                (customer_id, selected_date)
            )

            opening = (float(c['opening_balance'])
                       + float(before['total_credit'])
                       - float(before['total_out']))

            # Step 3: Activity ON selected_date
            on_date = fetch_one(
                """SELECT
                       COALESCE(SUM(CASE WHEN type = 'credit' THEN amount ELSE 0 END), 0) AS new_bill,
                       COALESCE(SUM(CASE WHEN type = 'received' THEN amount ELSE 0 END), 0) AS received,
                       COALESCE(SUM(CASE WHEN type = 'debit' THEN amount ELSE 0 END), 0) AS debit_adj
                   FROM transactions
                   WHERE customer_id = ? AND date = ?""",
                (customer_id, selected_date)
            )

            new_bill  = float(on_date['new_bill'])
            received  = float(on_date['received'])
            debit_adj = float(on_date['debit_adj'])

            total       = opening + new_bill
            new_balance = total - received - debit_adj

            # Step 4: Only include if balance is non-zero OR had activity today
            had_activity = (new_bill > 0 or received > 0 or debit_adj > 0)
            if abs(new_balance) < 0.001 and not had_activity and abs(opening) < 0.001:
                continue

            rows.append({
                'customer_id': customer_id,
                'name':        c['name'],
                'city':        c['city'],
                'phone':       c['phone'] or '',
                'opening':     round(opening, 2),
                'new_bill':    round(new_bill, 2),
                'total':       round(total, 2),
                'received':    round(received, 2),
                'new_balance': round(new_balance, 2),
            })
    finally:
        set_db_mode(orig)
    
    # Sort the rows: Existing Balance first, then New Bills
    def sort_key(r):
        if r['opening'] > 0: return (0, r['name'].lower())
        if r['new_bill'] > 0: return (1, r['name'].lower())
        return (2, r['name'].lower())

    rows.sort(key=sort_key)
    return rows


def get_history_rows(selected_date, tx_type=None):
    """
    Get all transactions for a specific date with customer names and their 
    end-of-day remaining balances.
    tx_type can be 'credit' (New Bill) or 'received' (Receive).
    """
    if selected_date is None:
        selected_date = date.today().strftime('%Y-%m-%d')

    # 1. Get all transactions for the date
    query = """
        SELECT t.id, t.customer_id, t.type, t.amount, t.comment, c.name
        FROM transactions t
        JOIN customers c ON c.id = t.customer_id
        WHERE t.date = ?
    """
    params = [selected_date]
    if tx_type:
        query += " AND t.type = ?"
        params.append(tx_type)
    
    query += " ORDER BY t.id ASC"
    txs = fetch_all(query, params)

    if not txs:
        return []

    orig = get_db_mode()
    if orig in ['invoice', 'inventory']: set_db_mode('credit')
    try:
        involved_customer_ids = list(set(tx['customer_id'] for tx in txs))
        balances = {}
        
        for cid in involved_customer_ids:
            before = fetch_one(
                """SELECT
                       COALESCE(SUM(CASE WHEN type = 'credit' THEN amount ELSE 0 END), 0) AS total_credit,
                       COALESCE(SUM(CASE WHEN type IN ('received','debit') THEN amount ELSE 0 END), 0) AS total_out
                   FROM transactions
                   WHERE customer_id = ? AND date < ?""",
                (cid, selected_date)
            )
            c_base = fetch_one("SELECT opening_balance FROM customers WHERE id = ?", (cid,))
            
            opening = (float(c_base['opening_balance'])
                       + float(before['total_credit'])
                       - float(before['total_out']))
            
            today = fetch_one(
                """SELECT
                       COALESCE(SUM(CASE WHEN type = 'credit' THEN amount ELSE 0 END), 0) AS new_bill,
                       COALESCE(SUM(CASE WHEN type IN ('received', 'debit') THEN amount ELSE 0 END), 0) AS total_paid
                   FROM transactions
                   WHERE customer_id = ? AND date = ?""",
                (cid, selected_date)
            )
            
            new_bal = opening + float(today['new_bill']) - float(today['total_paid'])
            balances[cid] = round(new_bal, 2)
    finally:
        set_db_mode(orig)

    results = []
    for tx in txs:
        results.append({
            'id': tx['id'],
            'customer_id': tx['customer_id'],
            'date': selected_date,
            'name': tx['name'],
            'type': tx['type'],
            'amount': tx['amount'],
            'comment': tx['comment'] or '',
            'remaining_balance': balances[tx['customer_id']]
        })
    
    return results


def get_date_summary(selected_date=None):
    if selected_date is None:
        selected_date = date.today().strftime('%Y-%m-%d')

    orig = get_db_mode()
    if orig in ['invoice', 'inventory']: set_db_mode('credit')
    try:
        result = fetch_one(
        """SELECT
               COALESCE(SUM(CASE WHEN type = 'credit'   THEN amount ELSE 0 END), 0) AS total_billed,
               COALESCE(SUM(CASE WHEN type = 'received' THEN amount ELSE 0 END), 0) AS total_received
           FROM transactions
           WHERE date = ?""",
        (selected_date,)
    )
        return {
            'total_billed':   round(float(result['total_billed']), 2),
            'total_received': round(float(result['total_received']), 2),
        }
    finally:
        set_db_mode(orig)