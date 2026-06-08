
import sys
import os
sys.path.append(os.getcwd())

from modules.invoice_core import get_all_products, add_product, delete_product
from db.database import initialize_database, set_db_mode, execute

def test_reactivation():
    initialize_database()
    set_db_mode('invoice')
    
    # 1. Add a temporary product
    name = "Reactivation Test Product"
    code = "RX-001"
    print(f"Adding product '{name}'...")
    try:
        pid = add_product(name, 100, code=code)
        print(f"Added with ID: {pid}")
    except ValueError as e:
        print(f"Already exists: {e}")
        # Find ID
        from db.database import fetch_one
        row = fetch_one("SELECT id FROM invoice_products WHERE name=?", (name,))
        pid = row['id']

    # 2. Delete it
    print(f"Deleting product {pid}...")
    delete_product(pid)
    
    # Verify it is inactive
    from db.database import fetch_one
    row = fetch_one("SELECT is_active FROM invoice_products WHERE id=?", (pid,))
    print(f"Inactive check: is_active = {row['is_active']}")

    # 3. Add it again with same name but different price
    print(f"Re-adding product '{name}' with different price...")
    new_pid = add_product(name, 150, code="RX-002")
    
    print(f"New ID returned: {new_pid} (Should match {pid})")
    
    # Verify it is active again
    row = fetch_one("SELECT is_active, default_price, code FROM invoice_products WHERE id=?", (new_pid,))
    print(f"Active check: is_active = {row['is_active']}")
    print(f"Price check: {row['default_price']} (Should be 150)")
    print(f"Code check: {row['code']} (Should be RX-002)")
    
    if new_pid == pid and row['is_active'] == 1:
        print("SUCCESS: Reactivation logic working!")
    else:
        print("FAILURE: Reactivation logic failed.")

if __name__ == '__main__':
    test_reactivation()
