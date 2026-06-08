# migrate_db.py
import sqlite3
import os

db_path = r'c:\Users\user\OneDrive\Desktop\CD Book\db\khata_invoice.db'

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        # Add vendor_id
        try:
            cursor.execute("ALTER TABLE stock_purchases ADD COLUMN vendor_id TEXT DEFAULT '0'")
            print("Added vendor_id successfully.")
        except sqlite3.OperationalError as e:
            print(f"vendor_id skip: {e}")

        # Add vendor_name
        try:
            cursor.execute("ALTER TABLE stock_purchases ADD COLUMN vendor_name TEXT DEFAULT 'Local Stock'")
            print("Added vendor_name successfully.")
        except sqlite3.OperationalError as e:
            print(f"vendor_name skip: {e}")

        conn.commit()
    finally:
        conn.close()
else:
    print("Database not found. initialize_database will handle it.")
