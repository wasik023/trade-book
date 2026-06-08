# TradeBook — Premium POS & Bookkeeping Solution

TradeBook (also referred to as Khata Book) is a comprehensive, Python-based desktop application designed for small to medium-sized businesses. It combines credit ledger bookkeeping, vendor payables, real-time carton-level warehouse tracking, invoice billing, expense management, and detailed profit/loss analytics into a single, cohesive desktop interface.

---

## 🛠️ Technology Stack & Architecture

- **Programming Language**: Python 3.x
- **GUI Framework**: Tkinter & TTK (Themed Tkinter) using a customized dark-theme canvas structure.
- **Database Engine**: SQLite3 with **Write-Ahead Logging (WAL)** enabled to ensure high-speed transactional performance and prevent database locks.
- **Reporting Engine**: `FPDF2` for generating clean, shop-branded PDF receipts, invoices, statements, and financial summaries.
- **Data Security**: Offline-first storage with automatic multi-drive mirroring and disaster recovery.

---

## 🗃️ Folder Structure & Key Files

- [main.py](file:///c:/Users/user/OneDrive/Desktop/CD%20Book/main.py): The main entry point. Orchestrates the recovery checks, database setups, license validation, and launches the Tkinter main event loop.
- [config.py](file:///c:/Users/user/OneDrive/Desktop/CD%20Book/config.py): Contains global visual constants (hex color tokens, custom font tuples) and window layouts.
- [key_generator.py](file:///c:/Users/user/OneDrive/Desktop/CD%20Book/key_generator.py): A utility to generate product activation keys using a client's Machine ID.
- [db/](file:///c:/Users/user/OneDrive/Desktop/CD%20Book/db): Contains databases (`.db`), schemas (`.sql`), and [db/database.py](file:///c:/Users/user/OneDrive/Desktop/CD%20Book/db/database.py) which handles DB connections and switching modes.
- [ui/](file:///c:/Users/user/OneDrive/Desktop/CD%20Book/ui): Contains frontend windows and frames (Dashboard, Main ledger screens, Godown manager, Invoice checkout, Reporting panels, settings).
- [modules/](file:///c:/Users/user/OneDrive/Desktop/CD%20Book/modules): Pure python logic files containing database retrieval, calculations, and data processing.
- [utils/](file:///c:/Users/user/OneDrive/Desktop/CD%20Book/utils): Recovery services, PDF generators, date parsing helpers, and number-to-words conversion tools.

---

## 🔑 Licensing & Product Activation

The application contains built-in license verification to protect developer licensing:
1. **Machine ID Retrieval**: The program retrieves a unique Hardware ID (Motherboard UUID via Windows command `wmic csproduct get uuid`, with MAC address `uuid.getnode()` fallback) in [utils/license_util.py](file:///c:/Users/user/OneDrive/Desktop/CD%20Book/utils/license_util.py).
2. **Key Generation**: A secret salt (`KHATA_BOOK_V1_2024`) is appended to the Hardware ID and hashed using SHA-256 to form a formatted 16-character license key (e.g., `A1B2-C3D4-E5F6-G7H8`).
3. **Activation**: The user runs [key_generator.py](file:///c:/Users/user/OneDrive/Desktop/CD%20Book/key_generator.py), inputs the target Machine ID, generates the valid activation key, and pastes it into the startup [ActivationWindow](file:///c:/Users/user/OneDrive/Desktop/CD%20Book/ui/activation_window.py#L8) to save it permanently in the SQLite settings.

---

## 💾 Multi-Database Architecture

TradeBook operates on **four distinct SQLite databases** separated by concerns. Database connections are dynamically switched at runtime in [db/database.py](file:///c:/Users/user/OneDrive/Desktop/CD%20Book/db/database.py) using the `set_db_mode(mode)` state manager:

| Database Mode | Database File | Description |
| :--- | :--- | :--- |
| `'credit'` | `khata_credit.db` | Customer directory, receivables ledger, and daily/monthly profit reports. |
| `'debit'` | `khata_debit.db` | Vendor directory and payables ledger. |
| `'inventory'` | `khata_inventory.db` | Godown items catalog, carton counts, and movement transactions. |
| `'invoice'` | `khata_invoice.db` | Products catalog, sales invoices, stock inventory (shop-level), and expense logs. |

---

## 🚀 Core Features: How They Work Under the Hood

### 1. 👥 Credit & Debit Books (Ledger)
- **Role**: Tracks outstanding customer balances (Credit Book) and vendor balances (Debit Book).
- **Opening Balance Calculation**: When viewing a selected date, the system dynamically calculates the opening balance using:
  $$\text{Opening Balance} = \text{Initial Opening Balance} + \sum(\text{Credits Before Date}) - \sum(\text{Outflows/Payments Before Date})$$
- **Filtering & Sorting**: In [modules/credit_book.py](file:///c:/Users/user/OneDrive/Desktop/CD%20Book/modules/credit_book.py), rows are sorted such that customers with positive opening balances come first, followed by active new bill transactions, keeping standard alphabetical ordering within groups.
- **Reporting**: Generates professional PDF ledger statements and invoices for any chosen date range.

### 2. 📦 Godown Manager (Warehouse Stock)
- **Role**: Tracks bulk inventory in **Cartons & Packs** using a custom packing ratio (Packs per Carton).
- **Keyboard-First Workflow**: Designed for fast operation using keyboard shortcuts:
  - `Ctrl + 1` to `Ctrl + 5`: Switch between Stock Report, Manage Catalog, Stock Entry (IN), Stock Removal (OUT), and Movement Log.
  - `Ctrl + 6`: Close and return to the main dashboard.
- **Fuzzy Autocomplete**: Uses a custom [AutocompleteEntry](file:///c:/Users/user/OneDrive/Desktop/CD%20Book/ui/autocomplete_entry.py) text widget that suggests matching products instantly on keypress.
- **Low Stock Alerts**: Any item with stock level below **5 cartons** is automatically flagged and highlighted in red on the dashboard.
- **Stock Log**: Full logging of stock movements (IN/OUT transactions) mapped by date.

### 3. 🧾 Invoicing & Point of Sale (POS)
- **Role**: Handles shop-level sales checkout, product catalog billing, and cost pricing.
- **Weighted Average Cost (WAC) Algorithm**: During purchase order imports or stock manual entry, the system automatically recalculates the product's cost price to ensure correct profit margins using the formula:
  $$\text{WAC} = \frac{(\text{Current Qty} \times \text{Current Cost}) + (\text{New Qty} \times \text{New Cost})}{\text{Current Qty} + \text{New Qty}}$$
- **Stock Synchronization**: Creating an invoice automatically deducts items from `invoice_stock`. Editing an existing invoice automatically restores the previous quantities to stock before applying the edited differences.
- **Expense Ledger**: Log business expenses (e.g., rent, utility bills, salary). Expenses are subtracted from the gross sales profit to evaluate net profits.

### 4. 📊 Profit Reporting & Cash Closing
- **Role**: Advanced audit panel to compute actual margins and perform daily checkout counts. Access is protected by a PIN code (default: `1234`).
- **Daily Cash Closing**:
  - **Left Side (Outflows)**: Automatically pulls debit purchases, paid amounts, and new credit sales bills that resulted in positive outstanding client balances.
  - **Right Side (Inflow)**: Statically tracks incoming drawer cash and physical cash counts.
  - Allows manual additions/removals of custom items (e.g. daily refreshment expenses).
- **Monthly Net Profit Calculator**: Evaluates actual business profit margins using a balance sheet style formula:
  $$\text{Net Profit} = \text{Cash in Hand} + \text{Stock Valuation} + \text{Receivables (Credit)} - \text{Payables (Debit)} - \text{Total Investments}$$

### 5. 🔄 Disaster Recovery & Mirroring
- **Role**: Automates offline data security without needing cloud databases.
- **Multi-Drive Mirroring**: On closing the application, [utils/recovery.py](file:///c:/Users/user/OneDrive/Desktop/CD%20Book/utils/recovery.py) copies all `.db`, `.db-wal`, and `.db-shm` database files to a hidden folder (`.TradeBook_Recovery`) on all secondary partitions (e.g. `D:\`, `E:\`, `F:\`).
- **Auto-Discovery Recovery**: During a startup check, if the system discovers that files are missing on `C:\` (common during operating system reinstallations or drive failures), the system auto-scans other drives. If a valid recovery directory is found, it prompts the user with the backup date and restores all data in a single click.

---

## 💻 Development & Contributions

### Prerequisites
Make sure Python 3.x is installed on your Windows machine. Install dependencies:
```powershell
pip install fpdf2
```

### Running the App
Run the entry-point script to open the application:
```powershell
python main.py
```
To run the developer key generator:
```powershell
python key_generator.py
```