
import sys
import os
sys.path.append(os.getcwd())

from modules.invoice_core import get_all_products, delete_product
from db.database import initialize_database, set_db_mode

def test_delete():
    initialize_database()
    set_db_mode('invoice')
    
    prods = get_all_products()
    print(f"Products before: {len(prods)}")
    for p in prods:
        p_dict = dict(p)
        print(f"ID: {p_dict['id']}, Name: {p_dict['name']}, Active: {p_dict.get('is_active')}")
    
    if prods:
        pid = prods[0]['id']
        name = prods[0]['name']
        print(f"Deleting product {pid} ({name})...")
        success = delete_product(str(pid)) # Passing as string to test robustness
        print(f"Delete returned: {success}")
        
        prods_after = get_all_products()
        print(f"Products after: {len(prods_after)}")
        
        found = any(p['id'] == pid for p in prods_after)
        if not found:
            print("SUCCESS: Product removed from active list.")
        else:
            print("FAILURE: Product still in active list.")

if __name__ == '__main__':
    test_delete()
