# ui/customer_list.py
import tkinter as tk
from tkinter import ttk, messagebox
from config import COLORS, FONTS
from modules.customers import (
    get_all_customers, delete_customer, get_customer_balance
)
from ui.customer_form import CustomerForm

class CustomerList(tk.Frame):
    """
    The full customer management screen.
    Embedded inside the main window as a Frame (not a popup).
    """

    def __init__(self, parent):
        super().__init__(parent, bg=COLORS["bg_primary"])
        
        # State variables for pagination and sorting
        self.all_customers = []  # Contains tuples of (customer_dict, balance)
        self.current_page = 1
        self.page_size = 50
        self.sort_col = "id"
        self.sort_desc = False
        
        self._build_ui()
        self.load_customers_from_db()

    def _build_ui(self):
        is_debit = hasattr(self.winfo_toplevel(), 'mode') and self.winfo_toplevel().mode == 'debit'

        # ── Top bar: title + Add button ──────────────────────
        topbar = tk.Frame(self, bg=COLORS["bg_primary"], pady=16, padx=24)
        topbar.pack(fill="x")

        tk.Label(
            topbar,
            text="Customers",
            font=FONTS["title"],
            bg=COLORS["bg_primary"],
            fg=COLORS["text_primary"]
        ).pack(side="left")

        tk.Button(
            topbar,
            text="+ Add Customer (Ctrl+C)",
            font=FONTS["body"],
            bg=COLORS["accent"],
            fg=COLORS["text_primary"],
            relief="flat",
            padx=16, pady=6,
            cursor="hand2",
            command=self._open_add_form
        ).pack(side="right")

        tk.Button(
            topbar,
            text="+ New Bill (Ctrl+3)",
            font=FONTS["body"],
            bg=COLORS["success"],
            fg=COLORS["text_primary"],
            relief="flat",
            padx=16, pady=6,
            cursor="hand2",
            command=self._open_new_bill
        ).pack(side="right", padx=8)

        btn_receive_text = "Receive (Ctrl+4)" if not is_debit else "Payment (Ctrl+4)"
        tk.Button(
            topbar,
            text=btn_receive_text,
            font=FONTS["body"],
            bg=COLORS["accent"],
            fg=COLORS["text_primary"],
            relief="flat",
            padx=16, pady=6,
            cursor="hand2",
            command=self._open_receive
        ).pack(side="right", padx=8)

        # ── Search bar ───────────────────────────────────────
        search_bar = tk.Frame(self, bg=COLORS["bg_primary"], padx=24)
        search_bar.pack(fill="x", pady=(0, 12))

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *args: self._refresh_view(reset_page=True))

        self.search_entry = tk.Entry(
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
        self.search_entry.pack(side="left", ipady=6, padx=(0, 8))

        tk.Label(
            search_bar,
            text="Search by name, ID or city",
            font=FONTS["small"],
            bg=COLORS["bg_primary"],
            fg=COLORS["text_secondary"]
        ).pack(side="left")

        # ── Customer table ───────────────────────────────────
        table_frame = tk.Frame(self, bg=COLORS["bg_primary"], padx=24)
        table_frame.pack(fill="both", expand=True)

        # Style the Treeview
        style = ttk.Style()
        style.theme_use("default")
        style.configure(
            "Custom.Treeview",
            background=COLORS["bg_card"],
            foreground=COLORS["text_primary"],
            fieldbackground=COLORS["bg_card"],
            rowheight=36,
            font=FONTS["body"],
            borderwidth=0
        )
        style.configure(
            "Custom.Treeview.Heading",
            background=COLORS["bg_secondary"],
            foreground=COLORS["text_secondary"],
            font=FONTS["small"],
            relief="flat",
            borderwidth=0
        )
        style.map(
            "Custom.Treeview",
            background=[("selected", COLORS["accent"])],
            foreground=[("selected", COLORS["text_primary"])]
        )

        columns = ("id", "name", "city", "phone", "opening_bal", "current_bal")
        self.tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            style="Custom.Treeview",
            selectmode="browse"
        )

        name_header = "Vendor Name" if is_debit else "Customer Name"
        
        headings = {
            "id":          ("ID", 60, "c"),
            "name":        (name_header, 200, "w"),
            "city":        ("City", 130, "w"),
            "phone":       ("Phone", 130, "w"),
            "opening_bal": ("Opening Balance", 140, "e"),
            "current_bal": ("Current Balance", 140, "e")
        }
        
        for col, (text, width, anchor) in headings.items():
            self.tree.heading(col, text=text, command=lambda c=col: self._sort_by(c))
            self.tree.column(col, width=width, anchor=anchor)

        scrollbar = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # ── Pagination Bar ──────────────────────────────────
        pagination_bar = tk.Frame(self, bg=COLORS["bg_primary"], padx=24)
        pagination_bar.pack(fill="x", pady=(4, 0))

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

        # ── Bottom action bar ────────────────────────────────
        action_bar = tk.Frame(self, bg=COLORS["bg_secondary"], padx=24, pady=12)
        action_bar.pack(fill="x", side="bottom")

        self.status_label = tk.Label(
            action_bar,
            text="",
            font=FONTS["small"],
            bg=COLORS["bg_secondary"],
            fg=COLORS["text_secondary"]
        )
        self.status_label.pack(side="left")

        tk.Button(
            action_bar,
            text="Delete",
            font=FONTS["body"],
            bg=COLORS["bg_card"],
            fg=COLORS["danger"],
            relief="flat",
            padx=14, pady=6,
            cursor="hand2",
            command=self._delete_selected
        ).pack(side="right", padx=(8, 0))

        tk.Button(
            action_bar,
            text="Edit",
            font=FONTS["body"],
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            relief="flat",
            padx=14, pady=6,
            cursor="hand2",
            command=self._edit_selected
        ).pack(side="right")

    def load_customers_from_db(self):
        """Fetch ALL active customers from DB once."""
        customers = get_all_customers("") # no DB-level search, we filter in UI
        self.all_customers = []
        for c in customers:
            balance = get_customer_balance(c['id'])
            self.all_customers.append((c, balance))
        
        self._refresh_view(reset_page=True)

    def load_customers(self, search=''):
        """Compat for other modules that call load_customers()."""
        # When called externally, usually means a customer changed -> reload DB
        self.load_customers_from_db()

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
        filtered = self.all_customers
        if query:
            filtered = []
            for c, bal in self.all_customers:
                if (query in str(c['id']).lower() or 
                    query in c['name'].lower() or 
                    (c['city'] and query in c['city'].lower())):
                    filtered.append((c, bal))

        # 2. Sort
        col_map = {
            "id": lambda item: item[0]['id'],
            "name": lambda item: item[0]['name'].lower(),
            "city": lambda item: (item[0]['city'] or '').lower(),
            "phone": lambda item: (item[0]['phone'] or '').lower(),
            "opening_bal": lambda item: item[0]['opening_balance'],
            "current_bal": lambda item: item[1]
        }
        
        sort_func = col_map.get(self.sort_col, col_map["id"])
        filtered.sort(key=sort_func, reverse=self.sort_desc)

        # 3. Paginate
        total_items = len(filtered)
        total_pages = max(1, (total_items + self.page_size - 1) // self.page_size)
        
        if self.current_page > total_pages:
            self.current_page = total_pages
            
        start_idx = (self.current_page - 1) * self.page_size
        end_idx = start_idx + self.page_size
        page_items = filtered[start_idx:end_idx]

        # Update Pagination UI
        self.lbl_page.config(text=f"Page {self.current_page} of {total_pages}")
        self.btn_prev.config(state="normal" if self.current_page > 1 else "disabled")
        self.btn_next.config(state="normal" if self.current_page < total_pages else "disabled")
        self.status_label.config(text=f"{total_items} customer{'s' if total_items != 1 else ''} found")

        # 4. Render
        for row in self.tree.get_children():
            self.tree.delete(row)

        for c, balance in page_items:
            tag = "owe" if balance > 0 else "clear"
            self.tree.insert(
                "", "end",
                iid=str(c['id']),
                values=(
                    c['id'],
                    c['name'],
                    c['city'],
                    c['phone'] or '—',
                    f"Rs. {c['opening_balance']:,.2f}",
                    f"Rs. {balance:,.2f}"
                ),
                tags=(tag,)
            )

        self.tree.tag_configure("owe",   foreground=COLORS["danger"])
        self.tree.tag_configure("clear", foreground=COLORS["success"])

        # Update headings to indicate sort
        for col in self.tree["columns"]:
            text = self.tree.heading(col)["text"].replace(" ▲", "").replace(" ▼", "")
            if col == self.sort_col:
                text += " ▼" if self.sort_desc else " ▲"
            self.tree.heading(col, text=text)

    def _change_page(self, delta):
        self.current_page += delta
        self._refresh_view()

    def _get_selected_id(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a customer first.")
            return None
        return int(selected[0])

    def _open_add_form(self):
        CustomerForm(self, on_save=self.load_customers)

    def _get_selected_id_silent(self):
        selected = self.tree.selection()
        if selected:
            return int(selected[0])
        return None

    def _open_new_bill(self):
        cid = self._get_selected_id_silent()
        main_win = self.winfo_toplevel()
        if hasattr(main_win, '_show_add_bill'):
            main_win._show_add_bill(customer_id=cid)

    def _open_receive(self):
        cid = self._get_selected_id_silent()
        main_win = self.winfo_toplevel()
        if hasattr(main_win, '_show_receive'):
            main_win._show_receive(customer_id=cid)

    def _edit_selected(self):
        customer_id = self._get_selected_id()
        if customer_id:
            CustomerForm(self, on_save=self.load_customers, customer_id=customer_id)

    def _delete_selected(self):
        customer_id = self._get_selected_id()
        if not customer_id:
            return

        selected = self.tree.item(str(customer_id))
        name = selected['values'][1] # 0 is ID, 1 is Name

        confirmed = messagebox.askyesno(
            "Confirm Delete",
            f"Delete customer '{name}'?\n\nThis cannot be undone."
        )
        if confirmed:
            try:
                delete_customer(customer_id)
                self.load_customers()
                messagebox.showinfo("Deleted", f"'{name}' has been removed.")
            except ValueError as e:
                messagebox.showerror("Cannot Delete", str(e))
                
    def focus_first_field(self):
        self.search_entry.focus_set()