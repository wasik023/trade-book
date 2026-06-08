-- db/invoice_schema.sql

CREATE TABLE IF NOT EXISTS invoice_products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT,
    name TEXT UNIQUE NOT NULL,
    company TEXT,
    batch_no TEXT,
    cost_price REAL DEFAULT 0,
    default_price REAL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS invoice_stock (
    product_id INTEGER PRIMARY KEY,
    qty REAL DEFAULT 0,
    FOREIGN KEY (product_id) REFERENCES invoice_products (id)
);

CREATE TABLE IF NOT EXISTS invoice_stock_tx (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    type TEXT NOT NULL, -- 'IN', 'OUT'
    qty REAL DEFAULT 0,
    comment TEXT,
    date DATE DEFAULT CURRENT_DATE,
    FOREIGN KEY (product_id) REFERENCES invoice_products (id)
);

CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_no TEXT UNIQUE NOT NULL,
    customer_name TEXT NOT NULL,
    mobile TEXT,
    address TEXT,
    ntn TEXT,
    date TEXT NOT NULL DEFAULT (date('now', 'localtime')),
    subtotal REAL DEFAULT 0,
    discount REAL DEFAULT 0,
    net_total REAL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS invoice_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    qty REAL DEFAULT 0,
    rate REAL DEFAULT 0,
    cost_price REAL DEFAULT 0,
    discount REAL DEFAULT 0,
    total REAL DEFAULT 0,
    FOREIGN KEY (invoice_id) REFERENCES invoices (id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES invoice_products (id)
);
CREATE TABLE IF NOT EXISTS stock_purchases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_no TEXT UNIQUE NOT NULL,
    date TEXT NOT NULL DEFAULT (date('now', 'localtime')),
    vendor_id TEXT DEFAULT '0',
    vendor_name TEXT DEFAULT 'Local Stock',
    total_cost REAL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS stock_purchase_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    qty REAL DEFAULT 0,
    cost REAL DEFAULT 0,
    sale_price REAL DEFAULT 0,
    retail_price REAL DEFAULT 0,
    batch_no TEXT,
    FOREIGN KEY (purchase_id) REFERENCES stock_purchases (id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES invoice_products (id)
);
