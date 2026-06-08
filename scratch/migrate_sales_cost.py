# scratch/migrate_sales_cost.py
import sqlite3
import os

db_path = r'c:\Users\user\OneDrive\Desktop\CD Book\db\khata_invoice.db'

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        # 1. Add cost_price column to invoice_items
        try:
            cursor.execute("ALTER TABLE invoice_items ADD COLUMN cost_price REAL DEFAULT 0")
            print("Added cost_price column to invoice_items.")
        except sqlite3.OperationalError as e:
            print(f"Skipping alter table: {e}")

        # 2. Migration: Backfill cost_price from product table
        print("Backfilling historical cost prices...")
        cursor.execute("""
            UPDATE invoice_items 
            SET cost_price = (
                SELECT cost_price 
                FROM invoice_products 
                WHERE invoice_products.id = invoice_items.product_id
            )
            WHERE cost_price = 0
        """)
        
        conn.commit()
        print("Migration complete.")
    finally:
        conn.close()
else:
    print("Database not found.")
