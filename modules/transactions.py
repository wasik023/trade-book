# modules/transactions.py
from db.database import fetch_all, fetch_one, execute, get_db_mode, set_db_mode
from datetime import date


def add_transaction(customer_id, tx_type, amount, comment='', tx_date=None):
    """
    Post a new transaction.
    tx_type must be 'credit', 'debit', or 'received'.
    tx_date defaults to today if not provided.
    """
    if tx_date is None:
        tx_date = date.today().strftime('%Y-%m-%d')

    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")

    if tx_type not in ('credit', 'debit', 'received'):
        raise ValueError("Invalid transaction type.")

    tx_id = execute(
        """INSERT INTO transactions (customer_id, date, type, amount, comment)
           VALUES (?, ?, ?, ?, ?)""",
        (customer_id, tx_date, tx_type, float(amount), comment.strip())
    )

    # Rebuild daily balance cache for this customer
    _rebuild_daily_balance(customer_id)

    return tx_id


def get_transactions_for_customer(customer_id, from_date=None, to_date=None):
    """
    Return all transactions for a customer, optionally filtered by date range.
    Used in the statement view.
    """
    if from_date and to_date:
        return fetch_all(
            """SELECT id, date, type, amount, comment, created_at
               FROM transactions
               WHERE customer_id = ?
                 AND date BETWEEN ? AND ?
               ORDER BY date ASC, id ASC""",
            (customer_id, from_date, to_date)
        )
    return fetch_all(
        """SELECT id, date, type, amount, comment, created_at
           FROM transactions
           WHERE customer_id = ?
           ORDER BY date ASC, id ASC""",
        (customer_id,)
    )


def get_ledger_for_customer(customer_id, from_date, to_date):
    orig = get_db_mode()
    if orig in ['invoice', 'inventory']: set_db_mode('credit')
    try:
        from modules.customers import get_customer_by_id
        customer = get_customer_by_id(customer_id)
        if not customer:
            return [], 0.0

        # 1. Opening balance (at entry time)
        base_opening = float(customer['opening_balance'])

        # 2. Sum of all transactions BEFORE from_date
        prior = fetch_one(
            """SELECT 
                   COALESCE(SUM(CASE WHEN type='credit' THEN amount ELSE 0 END), 0) as total_credit,
                   COALESCE(SUM(CASE WHEN type IN ('received', 'debit') THEN amount ELSE 0 END), 0) as total_out
               FROM transactions 
               WHERE customer_id = ? AND date < ?""",
            (customer_id, from_date)
        )
        
        opening_balance = base_opening + float(prior['total_credit']) - float(prior['total_out'])

        # 3. Get transactions in range
        txs = fetch_all(
            """SELECT id, date, type, amount, comment
               FROM transactions
               WHERE customer_id = ? AND date BETWEEN ? AND ?
               ORDER BY date ASC, id ASC""",
            (customer_id, from_date, to_date)
        )

        # 4. Build ledger with running balance
        ledger = []
        running = opening_balance
        for t in txs:
            # Convert sqlite3.Row to dict to allow adding new keys
            row_dict = dict(t)
            
            if row_dict['type'] == 'credit':
                running += row_dict['amount']
            else:
                running -= row_dict['amount']
            
            row_dict['running_balance'] = round(running, 2)
            ledger.append(row_dict)

        return ledger, round(opening_balance, 2)
    finally:
        set_db_mode(orig)


def get_transactions_for_date(tx_date):
    """
    Return all transactions on a specific date with customer info joined.
    Used in the Credit Book view to show the day's activity.
    """
    return fetch_all(
        """SELECT t.id, t.type, t.amount, t.comment,
                  c.id AS customer_id, c.name, c.city, c.phone
           FROM transactions t
           JOIN customers c ON c.id = t.customer_id
           WHERE t.date = ?
             AND c.is_active = 1
           ORDER BY c.name ASC""",
        (tx_date,)
    )


def get_transaction_by_id(tx_id):
    """
    Fetch a single transaction with customer info.
    """
    return fetch_one(
        """SELECT t.*, c.name as customer_name
           FROM transactions t
           JOIN customers c ON c.id = t.customer_id
           WHERE t.id = ?""",
        (tx_id,)
    )


def update_transaction(tx_id, amount, comment, tx_date):
    """
    Update an existing transaction and rebuild the daily balance.
    """
    # Get customer_id before updating so we can rebuild their balance
    tx = fetch_one("SELECT customer_id FROM transactions WHERE id = ?", (tx_id,))
    if not tx:
        raise ValueError("Transaction not found.")

    execute(
        """UPDATE transactions 
           SET amount = ?, comment = ?, date = ?
           WHERE id = ?""",
        (float(amount), comment.strip(), tx_date, tx_id)
    )

    # Rebuild daily balance cache for this customer
    _rebuild_daily_balance(tx['customer_id'])


def delete_transaction(tx_id):
    """
    Delete a transaction and rebuild the daily balance for that customer.
    """
    # Get customer_id before deleting so we can rebuild their balance
    tx = fetch_one("SELECT customer_id FROM transactions WHERE id = ?", (tx_id,))
    if not tx:
        raise ValueError("Transaction not found.")

    execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
    _rebuild_daily_balance(tx['customer_id'])


def _rebuild_daily_balance(customer_id):
    """
    Recalculate and store the running daily balance for a customer.
    Called internally after every insert or delete.
    """
    from modules.customers import get_customer_by_id

    customer = get_customer_by_id(customer_id)
    if not customer:
        return

    # Get all transactions ordered by date
    transactions = fetch_all(
        """SELECT date, type, amount
           FROM transactions
           WHERE customer_id = ?
           ORDER BY date ASC, id ASC""",
        (customer_id,)
    )

    # Delete old cached balances for this customer
    execute(
        "DELETE FROM daily_balances WHERE customer_id = ?",
        (customer_id,)
    )

    if not transactions:
        return

    running = float(customer['opening_balance'])
    last_date = None
    daily_rows = []

    for tx in transactions:
        if tx['type'] == 'credit':
            running += tx['amount']
        elif tx['type'] in ('received', 'debit'):
            running -= tx['amount']

        last_date = tx['date']

    # Store one final balance per day (end-of-day balance)
    # For simplicity we track the last transaction date
    daily_rows.append((customer_id, last_date, round(running, 2)))

    from db.database import execute_many
    execute_many(
        "INSERT OR REPLACE INTO daily_balances (customer_id, date, balance) VALUES (?, ?, ?)",
        daily_rows
    )