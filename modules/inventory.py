from db.database import execute, fetch_all, fetch_one, set_db_mode, get_db_mode

def add_item(name, packs_per_carton, category=None):
    orig = get_db_mode()
    set_db_mode('inventory')
    try:
        query = "INSERT INTO items (name, packs_per_carton, category) VALUES (?, ?, ?)"
        item_id = execute(query, (name, packs_per_carton, category))
        
        # Initialize zero stock
        execute("INSERT INTO stock (item_id, cartons, packs) VALUES (?, 0, 0)", (item_id,))
        return item_id
    finally:
        set_db_mode(orig)

def get_all_items():
    orig = get_db_mode()
    set_db_mode('inventory')
    try:
        return fetch_all("SELECT * FROM items ORDER BY name")
    finally:
        set_db_mode(orig)

def get_item_by_id(item_id):
    orig = get_db_mode()
    set_db_mode('inventory')
    try:
        return fetch_one("SELECT * FROM items WHERE id = ?", (item_id,))
    finally:
        set_db_mode(orig)

def update_item(item_id, name, packs_per_carton):
    orig = get_db_mode()
    set_db_mode('inventory')
    try:
        query = "UPDATE items SET name = ?, packs_per_carton = ? WHERE id = ?"
        execute(query, (name, packs_per_carton, item_id))
    finally:
        set_db_mode(orig)

def delete_item(item_id):
    orig = get_db_mode()
    set_db_mode('inventory')
    try:
        # Check if stock exists
        stock = fetch_one("SELECT * FROM stock WHERE item_id = ?", (item_id,))
        if stock and (stock['cartons'] > 0 or stock['packs'] > 0):
            raise Exception("Cannot delete item with existing stock. Please zero out stock first.")
        
        execute("DELETE FROM stock WHERE item_id = ?", (item_id,))
        execute("DELETE FROM stock_transactions WHERE item_id = ?", (item_id,))
        execute("DELETE FROM items WHERE id = ?", (item_id,))
    finally:
        set_db_mode(orig)
