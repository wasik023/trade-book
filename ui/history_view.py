# ui/history_view.py
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date, timedelta
from config import COLORS, FONTS
from modules.credit_book import get_history_rows

class HistoryView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLORS["bg_primary"])
        self.selected_date = date.today().strftime('%Y-%m-%d')
        self.filter_type = tk.StringVar(value="All")
        
        self.all_rows = []
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *args: self._refresh_view(reset_page=True))
        
        self.current_page = 1
        self.page_size = 50
        self.sort_col = "id" # Txn ID
        self.sort_desc = False

        self._build_ui()
        self.load_data()

    def _build_ui(self):
        # ── Top Bar ───────────────────────────────────────────
        topbar = tk.Frame(self, bg=COLORS["bg_primary"], padx=20)
        topbar.pack(fill="x", pady=(16, 8))

        self.win = self.winfo_toplevel()
        is_debit = hasattr(self.win, 'mode') and self.win.mode == 'debit'
        title = "Debit History" if is_debit else "Credit History"
        
        tk.Label(
            topbar, text=title, font=FONTS["title"],
            bg=COLORS["bg_primary"], fg=COLORS["text_primary"]
        ).pack(side="left")

        # Filter Dropdown
        filter_frame = tk.Frame(topbar, bg=COLORS["bg_primary"])
        filter_frame.pack(side="left", padx=30)
        
        tk.Label(filter_frame, text="Filter:", font=FONTS["small"], bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]).pack(side="left", padx=5)
        
        filter_options = ["All", "New Bill", "Receive"]
        if is_debit:
            filter_options = ["All", "Purchase", "Payment"]
            
        self.filter_dropdown = ttk.Combobox(
            filter_frame, textvariable=self.filter_type, 
            values=filter_options, state="readonly", width=12, font=FONTS["small"]
        )
        self.filter_dropdown.pack(side="left")
        self.filter_dropdown.bind("<<ComboboxSelected>>", lambda e: self.load_data())

        # Date Controls (Right)
        date_controls = tk.Frame(topbar, bg=COLORS["bg_primary"])
        date_controls.pack(side="right")

        tk.Button(
            date_controls, text="◀", font=FONTS["body"], bg=COLORS["bg_card"], fg=COLORS["text_primary"],
            relief="flat", padx=10, pady=4, cursor="hand2", command=self._prev_day
        ).pack(side="left", padx=5)

        self.date_label = tk.Label(
            date_controls, text=self._format_date(self.selected_date),
            font=FONTS["heading"], bg=COLORS["bg_primary"], fg=COLORS["text_primary"],
            padx=15
        )
        self.date_label.pack(side="left")

        tk.Button(
            date_controls, text="▶", font=FONTS["body"], bg=COLORS["bg_card"], fg=COLORS["text_primary"],
            relief="flat", padx=10, pady=4, cursor="hand2", command=self._next_day
        ).pack(side="left", padx=5)

        tk.Button(
            date_controls, text="Today", font=FONTS["small"], bg=COLORS["accent"], fg=COLORS["text_primary"],
            relief="flat", padx=12, pady=4, cursor="hand2", command=self._go_today
        ).pack(side="left", padx=(10, 0))

        # Edit Button
        tk.Button(
            topbar, text="Edit Selection", font=FONTS["body"], bg=COLORS["accent"], fg=COLORS["text_primary"],
            relief="flat", padx=15, pady=6, cursor="hand2", command=self._edit_selection
        ).pack(side="right", padx=20)

        # ── Search Bar ─────────────────────────────────────────
        search_bar = tk.Frame(self, bg=COLORS["bg_primary"], padx=20)
        search_bar.pack(fill="x", pady=(0, 12))

        search_entry = tk.Entry(
            search_bar,
            textvariable=self.search_var,
            font=FONTS["body"],
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            insertbackground=COLORS["text_primary"],
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent"],
            width=40
        )
        search_entry.pack(side="left", ipady=6, padx=(0, 8))

        tk.Label(
            search_bar,
            text="Search by Name or Cust ID",
            font=FONTS["small"],
            bg=COLORS["bg_primary"],
            fg=COLORS["text_secondary"]
        ).pack(side="left")

        # ── Table Section ───────────────────────────────────
        table_frame = tk.Frame(self, bg=COLORS["bg_primary"], padx=20)
        table_frame.pack(fill="both", expand=True)

        self._style_table()
        
        columns = ("id", "date", "customer_id", "name", "amount", "type", "description", "balance")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", style="History.Treeview")
        
        headings = {
            "id":          ("Txn ID",         60, "c"),
            "date":        ("Date",           100, "c"),
            "customer_id": ("Cust ID",        60, "c"),
            "name":        ("Customer Name",  200, "w"),
            "amount":      ("Amount",         120, "e"),
            "type":        ("Type",           100, "c"),
            "description": ("Description",    250, "w"),
            "balance":     ("Rem. Balance",   140, "e"),
        }
        
        if is_debit:
            headings["name"] = ("Vendor Name", 200, "w")
            headings["balance"] = ("Outstanding", 140, "e")

        for col, (text, width, anchor) in headings.items():
            self.tree.heading(col, text=text, command=lambda c=col: self._sort_by(c))
            self.tree.column(col, width=width, anchor=anchor)

        sb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        # ── Pagination Bar ──────────────────────────────────
        pagination_bar = tk.Frame(self, bg=COLORS["bg_primary"], padx=20, pady=12)
        pagination_bar.pack(fill="x", side="bottom")

        self.btn_prev = tk.Button(
            pagination_bar, text="◀ Prev", font=FONTS["small"], bg=COLORS["bg_card"], fg=COLORS["text_primary"],
            relief="flat", padx=10, cursor="hand2", command=lambda: self._change_page(-1)
        )
        self.btn_prev.pack(side="left")

        self.lbl_page = tk.Label(
            pagination_bar, text="Page 1 of 1", font=FONTS["small"], bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]
        )
        self.lbl_page.pack(side="left", padx=15)

        self.btn_next = tk.Button(
            pagination_bar, text="Next ▶", font=FONTS["small"], bg=COLORS["bg_card"], fg=COLORS["text_primary"],
            relief="flat", padx=10, cursor="hand2", command=lambda: self._change_page(1)
        )
        self.btn_next.pack(side="left")

    def _style_table(self):
        style = ttk.Style()
        style.configure("History.Treeview", background=COLORS["bg_card"], foreground=COLORS["text_primary"], 
                        rowheight=35, font=FONTS["body"], fieldbackground=COLORS["bg_card"], borderwidth=0)
        style.configure("History.Treeview.Heading", background=COLORS["bg_secondary"], foreground=COLORS["text_secondary"], 
                        font=FONTS["small"], relief="flat")
        style.map("History.Treeview", background=[('selected', COLORS["accent"])])

    def load_data(self):
        f_type = self.filter_type.get()
        db_type = None
        
        is_debit = hasattr(self.win, 'mode') and self.win.mode == 'debit'
        
        if f_type != "All":
            if is_debit:
                db_type = 'credit' if f_type == "Purchase" else 'received'
            else:
                db_type = 'credit' if f_type == "New Bill" else 'received'
                
        self.all_rows = get_history_rows(self.selected_date, db_type)
        self._refresh_view(reset_page=True)

    def _sort_by(self, col):
        if self.sort_col == col:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_col = col
            self.sort_desc = False
        self._refresh_view(reset_page=True)

    def _refresh_view(self, reset_page=False):
        if reset_page:
            self.current_page = 1

        # 1. Filter
        query = self.search_var.get().strip().lower()
        filtered = self.all_rows
        if query:
            filtered = [r for r in self.all_rows if query in str(r.get('customer_id', '')).lower() or query in r['name'].lower()]

        # 2. Sort
        col_map = {
            "id": "id",
            "date": "date",
            "customer_id": "customer_id",
            "name": "name",
            "amount": "amount",
            "type": "type",
            "description": "comment",
            "balance": "remaining_balance"
        }
        
        sort_key = col_map.get(self.sort_col, "id")
        
        if sort_key in ("name", "type", "date", "comment"):
            filtered.sort(key=lambda x: str(x.get(sort_key, '')).lower(), reverse=self.sort_desc)
        else:
            filtered.sort(key=lambda x: x.get(sort_key, 0) or 0, reverse=self.sort_desc)

        # 3. Paginate
        total_items = len(filtered)
        total_pages = max(1, (total_items + self.page_size - 1) // self.page_size)
        
        if self.current_page > total_pages:
            self.current_page = total_pages
            
        start_idx = (self.current_page - 1) * self.page_size
        end_idx = start_idx + self.page_size
        page_rows = filtered[start_idx:end_idx]

        # Update Pagination UI
        self.lbl_page.config(text=f"Page {self.current_page} of {total_pages}")
        self.btn_prev.config(state="normal" if self.current_page > 1 else "disabled")
        self.btn_next.config(state="normal" if self.current_page < total_pages else "disabled")

        # 4. Render
        for row in self.tree.get_children(): 
            self.tree.delete(row)

        is_debit = hasattr(self.win, 'mode') and self.win.mode == 'debit'

        for i, r in enumerate(page_rows):
            tag = "even" if i % 2 == 0 else "odd"
            
            # Map DB type to display type
            display_type = r['type'].capitalize()
            if not is_debit:
                if r['type'] == 'credit': display_type = "New Bill"
                elif r['type'] == 'received': display_type = "Receive"
            else:
                if r['type'] == 'credit': display_type = "Purchase"
                elif r['type'] == 'received': display_type = "Payment"
                
            self.tree.insert("", "end", iid=str(r['id']), values=(
                r['id'], r['date'], r.get('customer_id', '-'), r['name'], f"Rs. {r['amount']:,.2f}",
                display_type, r['comment'], f"Rs. {r['remaining_balance']:,.2f}"
            ), tags=(tag, r['type']))

        self.tree.tag_configure("odd", background=COLORS["bg_secondary"])
        self.tree.tag_configure("even", background=COLORS["bg_card"])
        self.tree.tag_configure("credit", foreground=COLORS["danger"])
        self.tree.tag_configure("received", foreground=COLORS["success"])

        # Update headings to indicate sort
        for col in self.tree["columns"]:
            text = self.tree.heading(col)["text"].replace(" ▲", "").replace(" ▼", "")
            if col == self.sort_col:
                text += " ▼" if self.sort_desc else " ▲"
            self.tree.heading(col, text=text)

    def _change_page(self, delta):
        self.current_page += delta
        self._refresh_view()

    def _edit_selection(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Select", "Please select a transaction to edit.")
            return
        
        tx_id = int(selected[0])
        tags = self.tree.item(selected[0], 'tags')
        is_credit = "credit" in tags
        
        if is_credit:
            self.win._show_add_bill(edit_tx_id=tx_id)
        else:
            self.win._show_receive(edit_tx_id=tx_id)

    def _prev_day(self):
        d = date.fromisoformat(self.selected_date) - timedelta(days=1)
        self.selected_date = d.strftime('%Y-%m-%d')
        self.date_label.config(text=self._format_date(self.selected_date))
        self.load_data()

    def _next_day(self):
        d = date.fromisoformat(self.selected_date) + timedelta(days=1)
        self.selected_date = d.strftime('%Y-%m-%d')
        self.date_label.config(text=self._format_date(self.selected_date))
        self.load_data()

    def _go_today(self):
        self.selected_date = date.today().strftime('%Y-%m-%d')
        self.date_label.config(text=self._format_date(self.selected_date))
        self.load_data()

    def _format_date(self, d):
        return date.fromisoformat(d).strftime('%A, %d %b %Y')

    def focus_first_field(self):
        self.filter_dropdown.focus_set()
