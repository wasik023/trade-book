-- ============================================================
--  Khata App — SQLite Database Schema
--  Created: Day 1
--  All timestamps stored as TEXT in ISO 8601 format
--  Run this once on first launch via database.py
-- ============================================================
PRAGMA journal_mode = WAL;
-- Better concurrency & crash safety
PRAGMA foreign_keys = ON;
-- Enforce referential integrity
-- ------------------------------------------------------------
-- 1. CUSTOMERS
--    Core table. Every credit/debit entry links to a customer.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    phone TEXT DEFAULT '',
    opening_balance REAL NOT NULL DEFAULT 0.0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    is_active INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_customers_name ON customers(name);
CREATE INDEX IF NOT EXISTS idx_customers_city ON customers(city);
-- ------------------------------------------------------------
-- 2. TRANSACTIONS
--    Every financial event: bill issued, payment received, etc.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL,
    date TEXT NOT NULL DEFAULT (date('now', 'localtime')),
    type TEXT NOT NULL CHECK(type IN ('credit', 'debit', 'received')),
    amount REAL NOT NULL CHECK(amount > 0),
    comment TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_tx_customer_date ON transactions(customer_id, date);
CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(date);
-- ------------------------------------------------------------
-- 3. DAILY BALANCES (pre-computed cache)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS daily_balances (
    customer_id INTEGER NOT NULL,
    date TEXT NOT NULL,
    balance REAL NOT NULL,
    PRIMARY KEY (customer_id, date),
    FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_daily_balance_date ON daily_balances(date);
-- ------------------------------------------------------------
-- 4. SETTINGS
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);
INSERT
    OR IGNORE INTO settings (key, value)
VALUES ('shop_name', 'TradeBook'),
    ('shop_address', ''),
    ('shop_phone', ''),
    ('license_key', ''),
    ('hardware_id', ''),
    ('app_version', '1.0.0'),
    ('currency_symbol', 'Rs.'),
    ('report_password', '1234');
-- ------------------------------------------------------------
-- 5. AUDIT LOG
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    table_name TEXT NOT NULL,
    record_id INTEGER NOT NULL,
    action TEXT NOT NULL CHECK(action IN ('INSERT', 'UPDATE', 'DELETE')),
    old_data TEXT DEFAULT '',
    new_data TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);