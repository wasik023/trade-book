-- db/inventory_schema.sql

CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    packs_per_carton INTEGER NOT NULL DEFAULT 1,
    category TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS stock (
    item_id INTEGER PRIMARY KEY,
    cartons REAL DEFAULT 0,
    packs REAL DEFAULT 0,
    FOREIGN KEY (item_id) REFERENCES items (id)
);

CREATE TABLE IF NOT EXISTS stock_transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL,
    type TEXT NOT NULL, -- 'PURCHASE', 'SALE', 'TRANSFER', 'ADJUSTMENT'
    cartons REAL DEFAULT 0,
    packs REAL DEFAULT 0,
    invoice_id TEXT,
    comment TEXT,
    date DATE DEFAULT CURRENT_DATE,
    FOREIGN KEY (item_id) REFERENCES items (id)
);
