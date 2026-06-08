# ui/invoice_window.py
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import datetime
import os
from config import COLORS, FONTS
from db.database import fetch_all, fetch_one, execute, set_db_mode, get_db_mode
from modules.invoice_core import (
    get_all_products, add_product, add_stock, save_invoice, get_invoices, 
    get_invoice_full, delete_product, update_product, get_invoice_by_no, 
    get_adjacent_invoice, save_stock_purchase, get_stock_purchases, 
    get_stock_purchase_full, get_adjacent_stock_purchase,
    get_analytics_summary, get_daily_sales_analytics, get_monthly_sales_analytics,
    get_invoice_profit_analytics, get_analytics_total_count,
    update_invoice, update_stock_purchase,
    get_expenses, add_expense, delete_expense, get_expense_categories,
    get_total_expenses, get_expense_months
)
from utils.pdf_export import export_invoice_pdf, export_expenses_pdf
from ui.autocomplete_entry import AutocompleteEntry
from modules.customers import get_customer_names_for_autocomplete

class ProductSearchDialog(tk.Toplevel):
    def __init__(self, parent, products, callback):
        super().__init__(parent)
        self.title("Select Product")
        self.geometry("600x450")
        self.products = products
        self.callback = callback
        self.result = None
        
        self.configure(bg="#131722")
        self.transient(parent)
        self.grab_set()

        # Search Bar
        tk.Label(self, text="TYPE TO SEARCH PRODUCT", font=("Segoe UI", 8, "bold"), bg="#131722", fg="#4A90E2").pack(pady=(15, 5), anchor="w", padx=20)
        self.search_var = tk.StringVar()
        self.search_ent = tk.Entry(self, textvariable=self.search_var, font=("Segoe UI", 12), bg="#1C212E", fg="white", insertbackground="white", relief="flat")
        self.search_ent.pack(fill="x", padx=20, pady=(0, 15), ipady=5)
        self.search_ent.focus_set()
        self.search_var.trace_add("write", lambda *args: self._filter())

        # Table
        t_frame = tk.Frame(self, bg="#131722")
        t_frame.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        
        style = ttk.Style()
        style.configure("Dialog.Treeview", rowheight=30, font=("Segoe UI", 10), background="#1C212E", foreground="white", fieldbackground="#1C212E")
        style.configure("Dialog.Treeview.Heading", font=("Segoe UI", 9, "bold"), background="#2A2F3D", foreground="#B0B3B8")
        
        self.tree = ttk.Treeview(t_frame, columns=("name", "rate", "stock"), show="headings", style="Dialog.Treeview")
        self.tree.heading("name", text="PRODUCT NAME")
        self.tree.heading("rate", text="PRICE (RS)")
        self.tree.heading("stock", text="STOCK")
        self.tree.column("name", width=300)
        self.tree.column("rate", width=100, anchor="e")
        self.tree.column("stock", width=100, anchor="c")
        self.tree.pack(side="left", fill="both", expand=True)
        
        sb = ttk.Scrollbar(t_frame, orient="vertical", command=self.tree.yview)
        sb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=sb.set)

        # Bindings
        self.search_ent.bind("<Down>", lambda e: self.tree.focus_set())
        self.tree.bind("<Return>", self._on_select)
        self.tree.bind("<Double-1>", self._on_select)
        self.bind("<Escape>", lambda e: self.destroy())

        self._filter()

    def _filter(self):
        query = self.search_var.get().lower()
        for i in self.tree.get_children(): self.tree.delete(i)
        for p in self.products:
            if query in p['name'].lower():
                self.tree.insert("", "end", values=(p['name'], f"{p['default_price']:.2f}", p['stock']))
        
        # Select first if any
        children = self.tree.get_children()
        if children:
            self.tree.selection_set(children[0])
            self.tree.focus(children[0])

    def _on_select(self, event=None):
        sel = self.tree.selection()
        if sel:
            name = self.tree.item(sel[0])['values'][0]
            self.callback(name)
            self.destroy()

class ProductEditDialog(tk.Toplevel):
    def __init__(self, parent, product, callback):
        super().__init__(parent)
        self.title(f"Edit Product: {product['name']}")
        self.geometry("450x550")
        self.product = product
        self.callback = callback
        
        self.configure(bg="#131722")
        self.transient(parent)
        self.grab_set()

        # Layout
        P_BG = "#131722"
        P_CARD = "#1C212E"
        P_INPUT_BG = "#232938"
        P_ACCENT = "#4A90E2"
        P_TEXT = "#FFFFFF"
        P_DIM = "#B0B3B8"

        tk.Label(self, text=f"EDIT PRODUCT ID: {product['id']}", font=("Segoe UI", 12, "bold"), bg=P_BG, fg=P_ACCENT).pack(pady=20)

        # Form
        f = tk.Frame(self, bg=P_CARD, padx=30, pady=20, highlightthickness=1, highlightbackground="#2A2F3D")
        f.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        def add_field(label, var_val, row):
            tk.Label(f, text=label, font=("Segoe UI", 8, "bold"), bg=P_CARD, fg=P_DIM).grid(row=row, column=0, sticky="w", pady=(5, 0))
            var = tk.StringVar(value=str(var_val))
            ent = tk.Entry(f, textvariable=var, font=("Segoe UI", 11), bg=P_INPUT_BG, fg=P_TEXT, insertbackground="white", relief="flat", width=30)
            ent.grid(row=row+1, column=0, sticky="w", pady=(2, 10), ipady=3)
            return var

        self.name_var = add_field("PRODUCT NAME", product['name'], 0)
        self.code_var = add_field("PRODUCT CODE", product.get('code', ''), 2)
        self.comp_var = add_field("COMPANY", product.get('company', ''), 4)
        self.price_var = add_field("SALE PRICE", product.get('default_price', 0), 6)
        self.retail_var = add_field("RETAIL PRICE", product.get('retail_price', 0), 8)

        # Buttons
        btn_frame = tk.Frame(self, bg=P_BG)
        btn_frame.pack(fill="x", side="bottom", pady=20)

        tk.Button(btn_frame, text="CANCEL", font=("Segoe UI", 9, "bold"), bg="#2A2F3D", fg=P_DIM, relief="flat", padx=20, pady=8, cursor="hand2", command=self.destroy).pack(side="left", padx=(40, 10))
        tk.Button(btn_frame, text="UPDATE PRODUCT", font=("Segoe UI", 9, "bold"), bg=P_ACCENT, fg="white", relief="flat", padx=30, pady=8, cursor="hand2", command=self._save).pack(side="left")

    def _save(self):
        try:
            n = self.name_var.get().strip()
            cd = self.code_var.get().strip()
            cmp = self.comp_var.get().strip()

            if not n or not cd:
                messagebox.showwarning("Incomplete", "Code and Name are required.")
                return

            # Keep existing prices/batch but update name, code, company
            update_product(self.product['id'], n, 
                           float(self.price_var.get() or 0), 
                           cost_price=self.product.get('cost_price', 0), 
                           code=cd, company=cmp, 
                           batch_no=self.product.get('batch_no', ''),
                           retail_price=float(self.retail_var.get() or 0))
            self.callback()
            self.destroy()
        except Exception as e:
            messagebox.showerror("Error", str(e))


class AutocompleteEntryInvoice(tk.Frame):
    def __init__(self, parent, width=30, on_select_callback=None, **kwargs):
        super().__init__(parent, bg="#131722", highlightthickness=1, highlightbackground="#2A2F3D")
        self.on_select_callback = on_select_callback
        self.var = tk.StringVar()
        self.entry = tk.Entry(self, textvariable=self.var, width=width, font=("Segoe UI", 11), bg="#232938", fg="white", relief="flat", insertbackground="white", **kwargs)
        self.entry.pack(fill="both", expand=True, padx=5, pady=2)
        self.products_data = []
        self.entry.bind("<Return>", self._open_search)
        
    def update_values_full(self, products):
        self.products_data = products
        
    def get(self): return self.var.get()
    def set(self, text): self.var.set(text)
    def clear(self): self.var.set("")
    
    def _open_search(self, event=None):
        # Only open if entry is empty or the user specifically wants to search
        ProductSearchDialog(self, self.products_data, self._on_selected)
        return "break"

    def _on_selected(self, name):
        self.var.set(name)
        if self.on_select_callback:
            self.on_select_callback()
        else:
            # Fallback legacy behavior for Make Invoice
            if hasattr(self.master, '_make_autofill_rate'):
                self.after(10, self.master._make_autofill_rate)
            self.after(50, lambda: self.entry.tk_focusNext().focus_set())



class InvoiceDetailDialog(tk.Toplevel):
    def __init__(self, parent, invoice_data):
        super().__init__(parent)
        self.invoice = invoice_data['invoice']
        self.items = invoice_data['items']
        
        self.title(f"Invoice Details - {self.invoice['invoice_no']}")
        self.geometry("800x600")
        self.configure(bg="#131722")
        self.transient(parent)
        self.grab_set()

        # Modern Colors
        P_BG = "#131722"
        P_CARD = "#1C212E"
        P_ACCENT = "#4A90E2"
        P_TEXT = "#FFFFFF"
        P_DIM = "#B0B3B8"

        # --- Header Section ---
        header = tk.Frame(self, bg=P_BG, padx=30, pady=20)
        header.pack(fill="x")

        tk.Label(header, text=f"INVOICE: {self.invoice['invoice_no']}", font=("Segoe UI", 16, "bold"), bg=P_BG, fg=P_ACCENT).pack(anchor="w")
        tk.Label(header, text=f"DATE: {self.invoice['date']}", font=("Segoe UI", 10), bg=P_BG, fg=P_DIM).pack(anchor="w")
        
        details = tk.Frame(header, bg=P_BG, pady=10)
        details.pack(fill="x")
        
        # Customer Info
        cust_frame = tk.Frame(details, bg=P_BG)
        cust_frame.pack(side="left")
        tk.Label(cust_frame, text="CUSTOMER DETAILS", font=("Segoe UI", 8, "bold"), bg=P_BG, fg=P_DIM).pack(anchor="w")
        tk.Label(cust_frame, text=self.invoice['customer_name'], font=("Segoe UI", 12, "bold"), bg=P_BG, fg=P_TEXT).pack(anchor="w")
        if self.invoice.get('mobile'):
            tk.Label(cust_frame, text=f"Mob: {self.invoice['mobile']}", font=("Segoe UI", 9), bg=P_BG, fg=P_DIM).pack(anchor="w")

        # --- Item Table ---
        t_frame = tk.Frame(self, bg=P_BG, padx=30)
        t_frame.pack(fill="both", expand=True)

        style = ttk.Style()
        style.configure("Detail.Treeview", rowheight=30, font=("Segoe UI", 10), background=P_CARD, foreground="white", fieldbackground=P_CARD)
        style.configure("Detail.Treeview.Heading", font=("Segoe UI", 9, "bold"), background="#2A2F3D", foreground=P_DIM)

        self.tree = ttk.Treeview(t_frame, columns=("name", "qty", "rate", "disc", "total"), show="headings", style="Detail.Treeview")
        self.tree.heading("name", text="PRODUCT NAME")
        self.tree.heading("qty", text="QTY")
        self.tree.heading("rate", text="RATE")
        self.tree.heading("disc", text="DISC")
        self.tree.heading("total", text="TOTAL")
        
        self.tree.column("name", width=300)
        self.tree.column("qty", width=70, anchor="center")
        self.tree.column("rate", width=100, anchor="e")
        self.tree.column("disc", width=80, anchor="e")
        self.tree.column("total", width=120, anchor="e")
        self.tree.pack(fill="both", expand=True)

        for itm_row in self.items:
            itm = dict(itm_row)
            line_gross = itm['qty'] * itm['rate']
            line_disc = itm.get('discount', 0)
            line_net = line_gross - line_disc
            self.tree.insert("", "end", values=(itm['name'], itm['qty'], f"{itm['rate']:,.2f}", f"{line_disc:,.2f}", f"{line_net:,.2f}"))

        # --- Footer ---
        footer = tk.Frame(self, bg=P_BG, padx=30, pady=25)
        footer.pack(fill="x")

        # Totals
        tot_frame = tk.Frame(footer, bg=P_BG)
        tot_frame.pack(side="right")
        
        if self.invoice.get('discount', 0) > 0:
            tk.Label(tot_frame, text=f"Discount: Rs {self.invoice['discount']:,.2f}", font=("Segoe UI", 10), bg=P_BG, fg="#FF5252").pack(anchor="e")
        
        tk.Label(tot_frame, text="NET PAYABLE", font=("Segoe UI", 9, "bold"), bg=P_BG, fg=P_DIM).pack(anchor="e")
        tk.Label(tot_frame, text=f"Rs {self.invoice['net_total']:,.2f}", font=("Segoe UI", 22, "bold"), bg=P_BG, fg="#00E676").pack(anchor="e")

        # Actions
        btn_frame = tk.Frame(footer, bg=P_BG)
        btn_frame.pack(side="left")
        
        tk.Button(btn_frame, text="💾 EXPORT PDF", bg=P_ACCENT, fg="white", font=("Segoe UI", 10, "bold"), padx=25, pady=10, relief="flat", cursor="hand2", command=self._export_pdf).pack(side="left")
        tk.Button(btn_frame, text="CLOSE", bg="#2A2F3D", fg=P_DIM, font=("Segoe UI", 10, "bold"), padx=20, pady=10, relief="flat", cursor="hand2", command=self.destroy).pack(side="left", padx=15)

    def _export_pdf(self):
        full_data = {'invoice': self.invoice, 'items': self.items}
        path = filedialog.asksaveasfilename(
            title="Save Invoice", defaultextension=".pdf",
            initialfile=f"{self.invoice['invoice_no']}.pdf"
        )
        if path:
            export_invoice_pdf(full_data, path)
            os.startfile(path)


class InvoiceWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Invoicing System")
        self.configure(bg=COLORS["bg_primary"])
        set_db_mode('invoice')
        try: self.state('zoomed')
        except: pass

        # Centralized Shortcut Mapping
        self.bind_all("<Control-s>", lambda e: self._dispatch_shortcut("save"))
        self.bind_all("<Control-S>", lambda e: self._dispatch_shortcut("save"))
        self.bind_all("<Control-a>", lambda e: self._dispatch_shortcut("action"))
        self.bind_all("<Control-A>", lambda e: self._dispatch_shortcut("action"))
        self.bind_all("<Control-r>", lambda e: self._dispatch_shortcut("refresh"))
        self.bind_all("<Control-R>", lambda e: self._dispatch_shortcut("refresh"))
        self.bind_all("<Control-d>", lambda e: self._dispatch_shortcut("delete"))
        self.bind_all("<Control-D>", lambda e: self._dispatch_shortcut("delete"))
        self.bind_all("<Control-p>", lambda e: self._dispatch_shortcut("profit"))
        self.bind_all("<Control-P>", lambda e: self._dispatch_shortcut("profit"))
        self.bind_all("<Control-c>", lambda e: self._dispatch_shortcut("cash"))
        self.bind_all("<Control-C>", lambda e: self._dispatch_shortcut("cash"))
        self.bind_all("<Control-g>", lambda e: self._open_godown_manager())
        self.bind_all("<Control-G>", lambda e: self._open_godown_manager())
        
        # Initialize Product Setup State (Prevents AttributeErrors)
        self.p_editing_id = None
        self.p_status_lbl = None
        self.p_btn_delete = None
        self.ptree = None
        self.make_recv_ent = None
        
        # Profit UI state
        self.profit_visible = False
        
        # New State for Editing Invoices and Stock Purchases
        self.editing_invoice_id = None
        self.editing_stock_purchase_id = None
        
        # Sidebar/Navigation State
        self.current_frame = "make"
        
        # Variables for Stock Entry Header
        self.vendor_id_var = tk.StringVar(value="0")
        self.vendor_name_var = tk.StringVar(value="Local Stock")
        
        # UI Variables
        self.p_code_var = tk.StringVar()
        self.p_name_var = tk.StringVar()
        self.p_comp_var = tk.StringVar()
        self.p_price_var = tk.StringVar(value="0")
        self.p_retail_var = tk.StringVar(value="0")
        
        self.stock_qty_var = tk.StringVar(value="")
        self.stock_cost_var = tk.StringVar(value="0")
        self.stock_price_var = tk.StringVar(value="0")
        self.stock_retail_var = tk.StringVar(value="0")
        self.stock_batch_var = tk.StringVar(value="")
        self.stock_items_list = [] # List of dicts for bulk entry

        self.p_filter_var = tk.StringVar(value="")
        self.p_page = 1
        self.p_page_size = 7
        self.p_sort_desc = True 
        
        self.search_mode = "customer" # "customer" or "product"
        self.search_term = tk.StringVar()
        
        # Trace for duplicate code check
        self.p_code_var.trace_add("write", lambda *a: self._check_code_duplicate_live())

        # Invoice Product Entry Variables
        self.make_rate_var = tk.StringVar()
        self.make_qty_var = tk.StringVar(value="")
        self.make_bon_var = tk.StringVar(value="0")
        self.make_item_disc_var = tk.StringVar(value="0")
        self.make_stax_var = tk.StringVar(value="0")
        self.make_inv_no_var = tk.StringVar() # Dynamic invoice number

        self.sidebar_visible = True
        self._refresh_product_list_cache()
        self._setup_interface()

    def _dispatch_shortcut(self, type):
        """Unified Shortcut Dispatcher handles context-aware commands."""
        # 1. Handle Sales Invoice Context
        if self.current_frame == "make":
            if type == "save": self._save_invoice_action(print_pdf=False)
            elif type == "action": self._save_invoice_action(print_pdf=True) # Ctrl+A is Print
            
        # 2. Handle Stock Purchase Context
        elif self.current_frame == "stock":
            if type == "save": self._finalize_stock_entry()
            elif type == "action": self._add_to_stock_list() # Ctrl+A is Add to List
            elif type == "refresh": self._clear_stock_form()
            elif type == "delete": self._remove_from_stock_list()
            
        # 3. Global Shortcuts (Any Context)
        if type == "profit": 
            self._toggle_profit_view()
        elif type == "cash":
            if self.current_frame == "make" and self.make_recv_ent:
                self.make_recv_ent.focus_set()

        return "break" # Prevents system default behavior (like Ctrl+S trying to save html in some py tools)
        
    def _setup_interface(self):
        self.sidebar_visible = True
        self.sidebar = tk.Frame(self, bg=COLORS["bg_secondary"], width=230)
        self.sidebar.pack(side="left", fill="y"); self.sidebar.pack_propagate(False)
        tk.Label(self.sidebar, text="INVOICING", font=("Segoe UI", 18, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent_light"], pady=25).pack()

        nav = [
            ("Make Invoice", self._show_make, "1"),
            ("Add New Product", self._show_products, "2"),
            ("Add Stock", self._show_stock, "3"),
            ("Search Invoices", self._show_search, "4"),
            ("Invoice View", self._show_history, "5"),
            ("Stock History", self._show_stock_history, "6"),
            ("Sales Analytics", self._show_analytics, "7"),
            ("Expense Sheet", self._show_expenses, "0"),
            ("Dashboard", self._return_to_dashboard, "8"),
            ("Stock Report", self._show_stock_report, "9"),
            ("Godown Manager", self._open_godown_manager, "G")
        ]
        for text, cmd, key in nav:
            lbl = f"{text}"
            if key: lbl += f" (Ctrl+{key})"
            tk.Button(self.sidebar, text=lbl, font=FONTS["body"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"], activebackground=COLORS["accent"], relief="flat", anchor="w", padx=25, pady=10, cursor="hand2", command=cmd).pack(fill="x")
            if key and len(key) == 1:
                self.bind(f"<Control-Key-{key}>", lambda e, c=cmd: c())
        
        # Dashboard Shortcut Ctrl+8
        self.bind("<Control-8>", lambda e: self._return_to_dashboard())
        self.bind("<Control-m>", lambda e: self._toggle_sidebar())

        # ── Branding Section ──
        brand_frame = tk.Frame(self.sidebar, bg=COLORS["bg_secondary"], pady=20)
        brand_frame.pack(side="bottom", fill="x")
        tk.Label(brand_frame, text="TradeBook", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack()
        tk.Label(brand_frame, text="Made by Wasik Rehman", font=("Segoe UI", 8), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack()
        tk.Label(brand_frame, text="+92 3325909293", font=("Segoe UI", 8), bg=COLORS["bg_secondary"], fg=COLORS["accent"]).pack()

        self.main_content = tk.Frame(self, bg=COLORS["bg_primary"])
        self.main_content.pack(side="left", fill="both", expand=True)
        self.frames = {}
        
        # --- GLOBAL STYLES FOR TABLES ---
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("Modern.Treeview", 
                        background="#1C212E", 
                        foreground="white", 
                        fieldbackground="#1C212E", 
                        rowheight=38, 
                        font=("Segoe UI", 10),
                        borderwidth=0)
        style.configure("Modern.Treeview.Heading", 
                        background="#2A2F3D", 
                        foreground="#B0B3B8", 
                        font=("Segoe UI", 9, "bold"),
                        borderwidth=0,
                        relief="flat")
        style.map("Modern.Treeview", background=[('selected', '#C5A059')], foreground=[('selected', 'white')]) 
        
        # Build sections
        for name in ["home", "make", "products", "stock", "search", "history", "stock_history", "analytics", "stock_report", "expenses"]:
            self.frames[name] = tk.Frame(self.main_content, bg=COLORS["bg_primary"])
            if name == "home": self._build_home_ui(self.frames[name])
            elif name == "make": self._build_make_ui(self.frames[name])
            elif name == "products": self._build_product_ui(self.frames[name])
            elif name == "stock": self._build_stock_ui(self.frames[name])
            elif name == "search": self._build_search_ui(self.frames[name])
            elif name == "history": self._build_history_ui(self.frames[name])
            elif name == "stock_history": self._build_stock_history_ui(self.frames[name])
            elif name == "analytics": self._build_analytics_ui(self.frames[name])
            elif name == "stock_report": self._build_stock_report_ui(self.frames[name])
            elif name == "expenses": self._build_expenses_ui(self.frames[name])

        self._show_home()

    def _toggle_sidebar(self, force=None):
        if force is not None:
            self.sidebar_visible = force
        else:
            self.sidebar_visible = not self.sidebar_visible
            
        if self.sidebar_visible:
            self.sidebar.pack(side="left", fill="y", before=self.main_content)
        else:
            self.sidebar.pack_forget()

    def _show_frame(self, name):
        for f in self.frames.values(): f.pack_forget()
        self.frames[name].pack(fill="both", expand=True)
        self.current_frame = name
        # Auto-hide sidebar for Make Invoice & Products Setup, show for others
        if name in ["make", "products"]:
            self._toggle_sidebar(force=False)
        else:
            self._toggle_sidebar(force=True)

    def _show_make(self):
        # Only clear state if we are navigating manually from sidebar
        # (Editing mode sets its own state before/after switching)
        if self.current_frame != "make" and not getattr(self, '_switching_to_edit', False):
            self.editing_invoice_id = None
            if hasattr(self, 'lbl_edit_warning'):
                self.lbl_edit_warning.config(text="")
        
        self._show_frame("make")
        self._refresh_product_list_cache()
        if hasattr(self, 'make_code_ent'):
            self.make_code_ent.focus_set()

    def _show_products(self):
        self._show_frame("products")
        self._refresh_products_table()

    def _show_stock(self):
        self._refresh_product_list_cache()
        if hasattr(self, 'stock_picker_tree'): self._refresh_stock_picker()
        self._show_frame("stock")
        if hasattr(self, 'v_id_ent'): self.v_id_ent.focus_set()

    def _show_search(self):
        self._show_frame("search")
        self._refresh_search_table()

    def _show_history(self):
        self._show_frame("history")
        self.frames['history'].focus_set() # Crucial for key bindings
        # If no invoice is currently loaded, fetch the latest one to show
        if not hasattr(self, 'current_view_invoice') or self.current_view_invoice is None:
            self._nav_invoice('next')

    def _show_stock_history(self):
        self._show_frame("stock_history")
        self.frames['stock_history'].focus_set()
        if not hasattr(self, 'current_view_stock_p') or self.current_view_stock_p is None:
            self._nav_stock_p('next')

    def _show_analytics(self):
        self._show_frame("analytics")
        self._refresh_analytics()

    def _return_to_dashboard(self):
        # Check if cart has items
        if hasattr(self, 'make_tree') and self.make_tree.get_children():
            if not messagebox.askyesno("Confirm Exit", "You have items in your cart. Going to Dashboard will clear this invoice.\n\nAre you sure you want to exit?"):
                return

        self.destroy()
        from ui.dashboard import DashboardWindow
        DashboardWindow().mainloop()

    def _open_godown_manager(self):
        from ui.godown_manager import GodownWindow
        # Open as sub-window (standalone=False) so it doesn't try to open a new dashboard on exit
        GodownWindow(standalone=False)

    def _show_home(self):
        self._show_frame("home")

    def _build_home_ui(self, parent):
        P_BG = "#131722"
        parent.config(bg=P_BG)
        
        container = tk.Frame(parent, bg=P_BG)
        container.place(relx=0.5, rely=0.4, anchor="center")
        
        tk.Label(container, text="WELCOME TO", font=("Segoe UI", 12, "bold"), bg=P_BG, fg="#4A90E2").pack()
        tk.Label(container, text="INVOICING SYSTEM", font=("Segoe UI", 32, "bold"), bg=P_BG, fg="white").pack(pady=10)
        tk.Label(container, text="Please select an option from the menu on the left to get started.", font=("Segoe UI", 10), bg=P_BG, fg="#B0B3B8").pack(pady=(20, 0))
        
        # Shortcut Hint
        tk.Label(parent, text="Shortcut Support: [Ctrl + M]: Toggle Sidebar | [Ctrl + 8]: Back to Dashboard", 
                 font=("Segoe UI", 8), bg=P_BG, fg="#3E4451").pack(side="bottom", pady=20)

    # --- SHARED CACHE ---
    def _refresh_product_list_cache(self):
        self.all_products_cache = get_all_products()
        if hasattr(self, 'make_ac'): self.make_ac.update_values_full(self.all_products_cache)
        if hasattr(self, 'stock_ac'):
            self.stock_ac.update_values_full(self.all_products_cache)
        
        # Update product setup AC
        if hasattr(self, 'p_search_ac'):
            # Combine names and codes for suggestions
            suggestions = []
            for p in self.all_products_cache:
                suggestions.append(p['name'])
                if p['code']: suggestions.append(p['code'])
            self.p_search_ac.update_values(sorted(list(set(suggestions))))

    # --- TAB 1: MAKE INVOICE ---
    def _build_make_ui(self, parent):
        # --- PROFESSIONAL THEME COLORS ---
        # Color palette for "Make Invoice"
        self.P_BG = "#131722"
        self.P_CARD = "#1C212E"
        self.P_INPUT_BG = "#232938"
        self.P_ACCENT = "#4A90E2"
        self.P_TEXT = "#FFFFFF"
        self.P_DIM = "#B0B3B8"
        
        P_BG, P_CARD, P_INPUT_BG, P_ACCENT, P_TEXT, P_DIM = \
            self.P_BG, self.P_CARD, self.P_INPUT_BG, self.P_ACCENT, self.P_TEXT, self.P_DIM

        parent.config(bg=P_BG)
        
        # --- TOP HEADER SECTION ---
        header = tk.Frame(parent, bg=P_BG, padx=25, pady=2)
        header.pack(fill="x")

        # Title & Edit Mode Indicator
        title_cont = tk.Frame(header, bg=P_BG)
        title_cont.pack(side="top", pady=(0, 5))
        tk.Label(title_cont, text="SALES INVOICE", font=("Segoe UI", 16, "bold"), bg=P_BG, fg="#2C3142").pack(side="left")
        self.lbl_edit_warning = tk.Label(title_cont, text="", font=("Segoe UI", 10, "bold"), bg=P_BG, fg="#FFAB00")
        self.lbl_edit_warning.pack(side="left", padx=15)

        # Left: Customer Details (Primary Workflow)
        l_header = tk.Frame(header, bg=P_BG)
        l_header.pack(side="left")
        
        # Row 0: Code, Name & Mobile
        tk.Label(l_header, text="CUST CODE", font=("Segoe UI", 8, "bold"), bg=P_BG, fg=P_DIM).grid(row=0, column=0, sticky="w")
        self.make_cust_code_var = tk.StringVar(value="0")
        self.make_cust_var = tk.StringVar(value="COUNTER SALE")
        self.make_qty_var = tk.StringVar(value="")
        self.make_rate_var = tk.StringVar(value="")
        self.make_item_disc_var = tk.StringVar(value="0") 
        self.make_disc_var = tk.StringVar(value="0")      
        
        # Variables for Credit Integration
        self.make_prev_bal_var = tk.DoubleVar(value=0.0)
        self.make_received_var = tk.StringVar(value="0")
 
        # Link Code to Customer Data & Balance
        def _on_code_change(*args):
            if getattr(self, '_block_cust_search', False): return
            
            raw_val = self.make_cust_code_var.get().strip()
            # Extract ID if in format "Name - ID"
            val = raw_val.split(" - ")[-1].strip()

            if not val or val == "0":
                self.make_cust_var.set("COUNTER SALE")
                self.make_mob_var.set("")
                self.make_addr_var.set("")
                self.make_prev_bal_var.set(0.0)
                if hasattr(self, 'lbl_bal_hint'): self.lbl_bal_hint.config(text="Balance: 0", fg=self.P_DIM)
                return

            try:
                # Switch to credit mode to fetch customer info
                orig = get_db_mode()
                set_db_mode('credit')
                
                # 1. Try ID lookup
                cust_row = fetch_one("SELECT * FROM customers WHERE id = ?", (val,))
                
                # 2. If not found by ID, try exact Name lookup (to support auto-complete resolution)
                if not cust_row:
                    cust_row = fetch_one("SELECT * FROM customers WHERE name = ? COLLATE NOCASE AND is_active = 1", (val,))

                if cust_row:
                    self._block_cust_search = True
                    self.make_cust_code_var.set(str(cust_row['id'])) # Ensure it's the ID
                    self.make_cust_var.set(cust_row['name'])
                    self.make_mob_var.set(cust_row['phone'])
                    self.make_addr_var.set(cust_row['city'])
                    self._block_cust_search = False
                    
                    # Fetch Transactions for Balance Calculation
                    # Balance = Opening + Credit (Bills) - Received (Payments)
                    txs = fetch_all("SELECT type, amount FROM transactions WHERE customer_id = ?", (val,))
                    bal = float(cust_row['opening_balance'] or 0)
                    for t in txs:
                        if t['type'] == 'credit': bal += t['amount']
                        elif t['type'] == 'received': bal -= t['amount']
                        # Handle any other types (debit is used in vendors side, but here we cover customers)
                    
                    self.make_prev_bal_var.set(bal)
                    if hasattr(self, "lbl_bal_hint"):
                        color = "#EF4444" if bal > 0 else "#00E676" # Red if they owe money (positive balance)
                        self.lbl_bal_hint.config(text=f"Balance: Rs {bal:,.2f}", fg=color)
                else:
                    self.make_cust_var.set("NOT FOUND")
                    self.make_prev_bal_var.set(0.0)
                
                set_db_mode(orig)
            except:
                pass
            
            # Ensure the billing summary (Grand Total, New Balance) updates instantly
            self._recalc_invoice_totals()
        
        self.make_cust_code_var.trace_add("write", _on_code_change)
        
        def _on_name_change(*args):
            if getattr(self, '_block_cust_search', False): return
            name = self.make_cust_var.get().strip()
            if not name or name.upper() == "COUNTER SALE": 
                self.make_prev_bal_var.set(0.0)
                if hasattr(self, 'lbl_bal_hint'): self.lbl_bal_hint.config(text="Balance: 0", fg=self.P_DIM)
                return
            
            # Try to resolve balance by name
            orig = get_db_mode()
            set_db_mode('credit')
            from modules.customers import get_customer_by_name, get_customer_balance
            c_row = get_customer_by_name(name)
            if c_row:
                bal = get_customer_balance(c_row['id'])
                self.make_prev_bal_var.set(bal)
                if hasattr(self, "lbl_bal_hint"):
                    color = "#EF4444" if bal > 0 else "#00E676"
                    self.lbl_bal_hint.config(text=f"Balance: Rs {bal:,.2f}", fg=color)
                # Also sync the code variable if it's currently 0 or different
                self._block_cust_search = True
                self.make_cust_code_var.set(str(c_row['id']))
                self._block_cust_search = False
            set_db_mode(orig)
            self._recalc_invoice_totals()

        self.make_cust_var.trace_add("write", _on_name_change)

        cust_list = get_customer_names_for_autocomplete()

        # REPLACE CUSTOMER CODE ENTRY WITH AUTOCOMPLETE
        self.code_ac = AutocompleteEntry(l_header, values=cust_list, width=10)
        self.make_cust_code_var = self.code_ac.var # Link variable
        self.make_cust_code_var.trace_add("write", _on_code_change) # Restore balance lookup trace
        self.code_ac.grid(row=1, column=0, sticky="w", pady=(2, 4), padx=(0, 15))
        self.make_code_ent = self.code_ac.entry
        code_ent = self.make_code_ent # Define local reference to fix NameError
        self.make_code_ent.focus_set()

        # --- Cust Code: Press Enter to open customer browser ---
        def _open_cust_browser(event=None):
            # Use content from whichever field triggered the event
            is_name_field = event and event.widget == c_ent
            if is_name_field:
                typed = self.make_cust_var.get().strip()
                if typed == "COUNTER SALE": typed = ""
            else:
                raw_typed = self.make_cust_code_var.get().strip()
                typed = raw_typed.split(" - ")[-1].strip()
            try:
                orig = get_db_mode()
                set_db_mode('credit')
                if typed and typed != "0":
                    rows = fetch_all(
                        "SELECT id, name, phone, city, opening_balance FROM customers WHERE (CAST(id AS TEXT) LIKE ? OR UPPER(name) LIKE UPPER(?)) AND is_active=1 ORDER BY name LIMIT 20",
                        (f"%{typed}%", f"%{typed}%")
                    )
                else:
                    rows = fetch_all(
                        "SELECT id, name, phone, city, opening_balance FROM customers WHERE is_active=1 ORDER BY name LIMIT 30"
                    )
                matching = []
                for r in rows:
                    cid = r['id']
                    txs = fetch_all("SELECT type, amount FROM transactions WHERE customer_id=?", (cid,))
                    bal = float(r['opening_balance'] or 0)
                    for t in txs:
                        if t['type'] == 'credit': bal += t['amount']
                        elif t['type'] == 'received': bal -= t['amount']
                    matching.append((cid, r['name'], r['phone'], r['city'], round(bal, 2)))
                set_db_mode(orig)
            except:
                return

            if not matching: 
                return "break"

            popup = tk.Toplevel(self)
            popup.overrideredirect(True)
            popup.configure(bg="#1C212E", highlightthickness=1, highlightbackground=P_ACCENT)
            x = code_ent.winfo_rootx()
            y = code_ent.winfo_rooty() + code_ent.winfo_height()
            popup.geometry(f"+{x}+{y}")
            popup.attributes("-topmost", True)
            popup.focus_set()

            # Search bar inside popup
            srch_var = tk.StringVar()
            srch_ent = tk.Entry(popup, textvariable=srch_var, font=("Segoe UI", 10), bg="#2A2F3D",
                                fg="white", insertbackground="white", relief="flat")
            srch_ent.pack(fill="x", padx=4, pady=(4, 2))
            srch_ent.insert(0, typed if typed != "0" else "")

            lb = tk.Listbox(popup, font=("Segoe UI", 10), bg="#1C212E", fg="white",
                            selectbackground="#C5A059", selectforeground="white",
                            relief="flat", borderwidth=0, activestyle="none",
                            height=min(len(matching), 10), width=50)
            lb.pack(fill="both", padx=1, pady=(0, 4))

            def _refresh_lb(rows_list):
                lb.delete(0, "end")
                for cid, name, mob, city, bal in rows_list:
                    bal_str = f"Rs {bal:,.0f}" if bal != 0 else "Clear"
                    lb.insert("end", f"  [{cid}]  {name}  |  {city or ''}  |  Bal: {bal_str}")
            _refresh_lb(matching)

            def _filter_cb(*args):
                q = srch_var.get().strip().upper()
                filtered = [m for m in matching if q in str(m[0]) or q in m[1].upper()]
                _refresh_lb(filtered)
            srch_var.trace_add("write", _filter_cb)

            def _select_customer(event=None):
                sel = lb.curselection()
                if not sel: return
                q = srch_var.get().strip().upper()
                filtered = [m for m in matching if q in str(m[0]) or q in m[1].upper()] if q else matching
                if sel[0] >= len(filtered): return
                cid, name, mob, city, bal = filtered[sel[0]]
                self._block_cust_search = True
                self.make_cust_code_var.set(str(cid))
                self.make_cust_var.set(name)
                self.make_mob_var.set(mob or "")
                self.make_addr_var.set(city or "")
                self.make_prev_bal_var.set(bal)
                self._block_cust_search = False
                if hasattr(self, "lbl_bal_hint"):
                    color = "#EF4444" if bal > 0 else "#00E676"
                    self.lbl_bal_hint.config(text=f"Balance: Rs {bal:,.2f}", fg=color)
                popup.destroy()
                self._recalc_invoice_totals()

            lb.bind("<Double-Button-1>", _select_customer)
            lb.bind("<Return>", _select_customer)
            lb.bind("<Escape>", lambda e: popup.destroy())
            srch_ent.bind("<Down>", lambda e: (lb.focus_set(), lb.selection_set(0), lb.activate(0)) if lb.winfo_exists() else None)
            srch_ent.bind("<Return>", lambda e: (lb.focus_set(), lb.selection_set(0), lb.activate(0)) if lb.winfo_exists() else None)
            srch_ent.bind("<Escape>", lambda e: popup.destroy())
            srch_ent.focus_set()

        code_ent.bind("<Return>", lambda e: _open_cust_browser(e))

        tk.Label(l_header, text="CUSTOMER NAME", font=("Segoe UI", 8, "bold"), bg=P_BG, fg=P_ACCENT).grid(row=0, column=1, sticky="w")
        
        # REPLACE CUSTOMER NAME ENTRY WITH AUTOCOMPLETE
        self.name_ac = AutocompleteEntry(l_header, values=cust_list, width=35)
        self.make_cust_var = self.name_ac.var # Link variable
        self.name_ac.grid(row=1, column=1, sticky="w", pady=(2, 4), padx=(0, 15))
        c_ent = self.name_ac.entry
        
        # Initial value for Counter Sale
        self.make_cust_var.set("COUNTER SALE")
        
        # The existing _on_code_change logic handles the data fetching when make_cust_code_var (linked to self.code_ac.var) changes.
        # We also want the Name AC to be able to open the browser on Enter
        c_ent.bind("<Return>", lambda e: _open_cust_browser(e))

        tk.Label(l_header, text="MOBILE NUMBER", font=("Segoe UI", 8, "bold"), bg=P_BG, fg=P_DIM).grid(row=0, column=2, sticky="w")
        self.make_mob_var = tk.StringVar()
        mob_ent = tk.Entry(l_header, textvariable=self.make_mob_var, font=("Segoe UI", 11), bg=P_INPUT_BG, fg=P_TEXT, insertbackground="white", relief="flat", width=20)
        mob_ent.grid(row=1, column=2, sticky="w", pady=(2, 4), ipady=2)

        # Row 2: NTN, Address & Real-time Balance Display
        tk.Label(l_header, text="NTN NUMBER", font=("Segoe UI", 8, "bold"), bg=P_BG, fg=P_DIM).grid(row=2, column=0, sticky="w")
        self.make_ntn_var = tk.StringVar()
        ntn_ent = tk.Entry(l_header, textvariable=self.make_ntn_var, font=("Segoe UI", 11), bg=P_INPUT_BG, fg=P_TEXT, insertbackground="white", relief="flat", width=10)
        ntn_ent.grid(row=3, column=0, sticky="w", padx=(0, 15), ipady=2)

        tk.Label(l_header, text="ADDRESS / BILLING INFO", font=("Segoe UI", 8, "bold"), bg=P_BG, fg=P_DIM).grid(row=2, column=1, sticky="w")
        self.make_addr_var = tk.StringVar()
        addr_ent = tk.Entry(l_header, textvariable=self.make_addr_var, font=("Segoe UI", 11), bg=P_INPUT_BG, fg=P_TEXT, insertbackground="white", relief="flat", width=35)
        addr_ent.grid(row=3, column=1, sticky="w", padx=(0, 15), ipady=2)

        # Prominent Balance Hint in Header
        self.lbl_bal_hint = tk.Label(l_header, text="Balance: 0", font=("Segoe UI", 10, "bold"), bg=P_BG, fg=P_DIM)
        self.lbl_bal_hint.grid(row=3, column=2, sticky="sw", pady=2)

        # Right: Meta Info (Invoice Identifiers)
        r_header = tk.Frame(header, bg=P_BG)
        r_header.pack(side="right", anchor="ne")
        
        # Profit Info Label (Hidden by default)
        self.lbl_profit_info = tk.Label(r_header, text="[Ctrl+P]: Profit", font=("Segoe UI", 9, "bold"), bg=P_BG, fg=P_DIM)
        self.lbl_profit_info.grid(row=0, column=0, sticky="e", padx=(0, 20), pady=(0, 10))
        
        # Action Buttons in Header
        tk.Button(r_header, text="💾 SAVE (Ctrl+S)", bg="#28A745", fg="white", font=("Segoe UI", 9, "bold"), padx=15, pady=4, relief="flat", command=lambda: self._save_invoice_action(print_pdf=False), cursor="hand2").grid(row=0, column=1, sticky="e", pady=(0, 10), padx=5)
        tk.Button(r_header, text="🖨 PRINT (Ctrl+A)", bg="#4A90E2", fg="white", font=("Segoe UI", 9, "bold"), padx=15, pady=4, relief="flat", command=lambda: self._save_invoice_action(print_pdf=True), cursor="hand2").grid(row=0, column=2, sticky="e", pady=(0, 10), padx=5)
        tk.Button(r_header, text="🏠 MENU", font=("Segoe UI", 8, "bold"), bg="#2A2F3D", fg=P_DIM, relief="flat", padx=15, pady=5, cursor="hand2", command=lambda: self._toggle_sidebar(force=True)).grid(row=0, column=3, sticky="e", pady=(0, 10), padx=5)
        tk.Button(r_header, text="➕ PROD", font=("Segoe UI", 8, "bold"), bg=P_ACCENT, fg="white", relief="flat", padx=15, pady=5, cursor="hand2", command=self._show_products).grid(row=0, column=4, sticky="e", pady=(0, 10), padx=(5, 0))

        tk.Label(r_header, text="DATE", font=("Segoe UI", 8, "bold"), bg=P_BG, fg=P_DIM).grid(row=1, column=0, sticky="e")
        self.make_date_var = tk.StringVar(value=datetime.date.today().strftime("%d %b, %Y"))
        tk.Label(r_header, textvariable=self.make_date_var, font=("Segoe UI", 10, "bold"), bg=P_BG, fg=P_TEXT).grid(row=2, column=0, sticky="e", pady=(2, 5))
        
        self._refresh_make_invoice_no()
        tk.Label(r_header, textvariable=self.make_inv_no_var, font=("Segoe UI", 12, "bold"), bg=P_CARD, fg=P_ACCENT, padx=15, pady=5).grid(row=3, column=0, sticky="e")



        # --- MIDDLE: Invoice Product Table ---
        t_frame = tk.Frame(parent, bg=P_BG, highlightthickness=1, highlightbackground="#2A2F3D")
        t_frame.pack(fill="both", expand=True, padx=25, pady=5)
        
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Modern.Treeview", rowheight=30, font=("Segoe UI", 11), background=P_CARD, foreground=P_TEXT, fieldbackground=P_CARD, borderwidth=0)
        style.configure("Modern.Treeview.Heading", font=("Segoe UI", 10, "bold"), background="#2A2F3D", foreground=P_DIM, borderwidth=0)
        style.map("Modern.Treeview", background=[("selected", P_ACCENT)])

        cols = ("code", "name", "stp", "qty", "disc", "net")
        self.make_tree = ttk.Treeview(t_frame, columns=cols, show="headings", style="Modern.Treeview")
        
        col_map = {
            "code": ("CODE", 80),
            "name": ("ITEM DESCRIPTION", 450),
            "stp": ("UNIT RATE", 100),
            "qty": ("QTY", 80),
            "disc": ("DISC", 100),
            "net": ("NET LINE TOTAL", 130)
        }
        
        for cid, (txt, w) in col_map.items():
            self.make_tree.heading(cid, text=txt)
            self.make_tree.column(cid, width=w, anchor="w" if cid=="name" else "center")

        self.make_tree.pack(fill="both", expand=True)
        self.make_tree.bind("<Double-1>", self._remove_from_invoice)
        self.make_tree.bind("<<TreeviewSelect>>", self._update_profit_display)

        # --- FOOTER SECTION (Modern Dashboard Style) ---
        footer = tk.Frame(parent, bg=P_BG, padx=25, pady=5)
        footer.pack(fill="x", side="bottom")

        # Bottom Row: Inputs + Summary
        bot_cont = tk.Frame(footer, bg=P_BG)
        bot_cont.pack(fill="x")
        
        # Left: Quick Add Bar
        add_bar = tk.Frame(bot_cont, bg=P_BG)
        add_bar.pack(side="left")
        
        # Row 0: Labels + Stock/Cost Hint
        tk.Label(add_bar, text="SELECT PRODUCT", font=("Segoe UI", 8, "bold"), bg=P_BG, fg=P_DIM).grid(row=0, column=0, sticky="w")
        
        # Highly visible hint (above the Add Button)
        self.lbl_cost_hint = tk.Label(add_bar, text="", font=("Segoe UI", 9, "bold"), bg=P_BG, fg=COLORS["accent_light"]) 
        self.lbl_cost_hint.grid(row=0, column=4, sticky="w", padx=2)
        
        self.make_ac = AutocompleteEntryInvoice(add_bar, width=28)
        self.make_ac.grid(row=1, column=0, sticky="ew", padx=(0, 15), pady=2)
        
        tk.Label(add_bar, text="RATE", font=("Segoe UI", 8, "bold"), bg=P_BG, fg=P_DIM).grid(row=0, column=1, sticky="w", padx=(0, 15)) # Placeholder overlap fix
        r_ent = tk.Entry(add_bar, textvariable=self.make_rate_var, font=("Segoe UI", 11, "bold"), bg=P_CARD, fg=P_TEXT, width=12, relief="flat")
        r_ent.grid(row=1, column=1, sticky="w", padx=(0, 15), ipady=4)
        
        tk.Label(add_bar, text="QTY", font=("Segoe UI", 8, "bold"), bg=P_BG, fg=P_DIM).grid(row=0, column=2, sticky="w")
        q_ent = tk.Entry(add_bar, textvariable=self.make_qty_var, font=("Segoe UI", 11, "bold"), bg=P_CARD, fg=P_TEXT, width=8, relief="flat")
        q_ent.grid(row=1, column=2, sticky="w", padx=(0, 15), ipady=4)
        
        tk.Label(add_bar, text="DISC %", font=("Segoe UI", 8, "bold"), bg=P_BG, fg="#EF4444").grid(row=0, column=3, sticky="w")
        d_ent = tk.Entry(add_bar, textvariable=self.make_item_disc_var, font=("Segoe UI", 11, "bold"), bg=P_CARD, fg="#EF4444", width=8, relief="flat")
        d_ent.grid(row=1, column=3, sticky="w", padx=(0, 15), ipady=4)
        
        tk.Button(add_bar, text="➕ ADD (Enter)", bg=P_ACCENT, fg="white", font=("Segoe UI", 9, "bold"), padx=25, command=self._add_to_invoice, relief="flat", cursor="hand2").grid(row=1, column=4, sticky="w", ipady=2)

        # Right: Totals & Save
        summ_bar = tk.Frame(bot_cont, bg=P_BG)
        summ_bar.pack(side="right")
        
        # Center: Spotlight for New Balance as requested
        mid_cont = tk.Frame(bot_cont, bg=P_BG)
        mid_cont.pack(side="left", expand=True, padx=20)
        
        tk.Label(mid_cont, text="NEW BALANCE", font=("Segoe UI", 8, "bold"), bg=P_BG, fg="#FFAB00").pack()
        self.lbl_new_bal = tk.Label(mid_cont, text="0.00", font=("Segoe UI", 18, "bold"), bg=P_BG, fg="#FFAB00")
        self.lbl_new_bal.pack()

        # Grid for Balance Summary (Vertical Stack for better visibility)
        # "Goldilocks" Layout: Compact but narrow enough for standard screens
        sum_grid = tk.Frame(summ_bar, bg=P_BG)
        sum_grid.pack(side="top", anchor="e")
        
        def add_sum_kv(label, row, col, color=P_TEXT, font_size=11, prefix=""):
            # Tiny label above the value
            tk.Label(sum_grid, text=label, font=("Segoe UI", 7, "bold"), bg=P_BG, fg=P_DIM).grid(row=row, column=col, sticky="e", padx=5)
            lbl = tk.Label(sum_grid, text=f"{prefix}0.00", font=("Segoe UI", font_size, "bold"), bg=P_BG, fg=color)
            lbl.grid(row=row+1, column=col, sticky="e", padx=5)
            return lbl

        # Column 1: Bill & Old Bal
        self.lbl_bill_total = add_sum_kv("GROSS TOTAL", 0, 0)
        self.lbl_old_bal = add_sum_kv("OLD BALANCE", 2, 0)
        
        # Column 2: Discount & Cash
        self.lbl_total_disc = add_sum_kv("TOTAL DISCOUNT", 0, 1, color="#EF4444")
        tk.Label(sum_grid, text="CASH RECEIVED [Ctrl+C]", font=("Segoe UI", 7, "bold"), bg=P_BG, fg="#00E676").grid(row=2, column=1, sticky="w", padx=5)
        self.make_recv_ent = tk.Entry(sum_grid, textvariable=self.make_received_var, font=("Segoe UI", 12, "bold"), bg=P_CARD, fg="#00E676", width=12, relief="flat", justify="right")
        self.make_recv_ent.grid(row=3, column=1, sticky="e", padx=5, ipady=3)
        
        # Column 3: Grand Total
        self.lbl_net = add_sum_kv("GRAND TOTAL", 0, 2, color=P_ACCENT, font_size=16)
        self.make_received_var.trace_add("write", self._on_received_change)
        self.make_recv_ent.bind("<KeyRelease>", lambda e: self.after(5, self._recalc_invoice_totals))

        # Action Buttons Removed from here (Moved to Header)
        # Empty space preserved for layout consistency or other footer info
        pass

        # Shared Logic Bindings
        code_ent.bind("<Return>", lambda e: c_ent.focus_set())
        c_ent.bind("<Return>", lambda e: mob_ent.focus_set())
        mob_ent.bind("<Return>", lambda e: addr_ent.focus_set())
        addr_ent.bind("<Return>", lambda e: ntn_ent.focus_set())
        ntn_ent.bind("<Return>", lambda e: self.make_ac.entry.focus_set())

        # Item Level Focus Chain
        self.make_ac.entry.bind("<Return>", lambda e: r_ent.focus_set(), add="+")
        r_ent.bind("<Return>", lambda e: q_ent.focus_set())
        q_ent.bind("<Return>", lambda e: d_ent.focus_set())
        d_ent.bind("<Return>", lambda e: self._add_to_invoice())
        self.make_ac.entry.bind("<FocusOut>", self._make_autofill_rate, add="+")

        # context-aware shortcuts are handled by _dispatch_shortcut
        self.cart_items = []
        
        # Shortcut Legend for Sales Invoice
        legend = tk.Frame(parent, bg=P_BG)
        legend.pack(fill="x", side="bottom", pady=5)
        tk.Label(legend, text="⚡ SHORTCUTS: [Ctrl+C] Jump to Cash | [Enter] Add Product | [Ctrl+S] Save | [Ctrl+A] Print Bill", 
                 font=("Segoe UI", 8), bg=P_BG, fg=P_DIM).pack()

    def _refresh_make_invoice_no(self):
        try:
            curr_mode = get_db_mode()
            set_db_mode('invoice')
            res = fetch_one("SELECT COUNT(*) as cnt FROM invoices")
            next_id = 900 + (res['cnt'] if res else 0) + 1
            set_db_mode(curr_mode)
        except: next_id = 954
        self.make_inv_no_var.set(f"INV-{next_id}")


    def _make_autofill_rate(self, event=None):
        name = self.make_ac.get().strip()
        for row in self.all_products_cache:
            p = dict(row)
            if p['name'] == name:
                r = p['default_price']
                c = p.get('cost_price', 0)
                self.make_rate_var.set(str(r))
                if hasattr(self, 'lbl_cost_hint'):
                    stock = p.get('stock', 0)
                    self.lbl_cost_hint.config(text=f"STOCK: {stock} | PURC: Rs. {c:,.2f}") # Enhanced hint
                break

    def _add_to_invoice(self):
        name = self.make_ac.get().strip()
        qty = self.make_qty_var.get().strip()
        rate = self.make_rate_var.get().strip()
        if not name or not qty or not rate: return
        
        p_obj = next((p for p in self.all_products_cache if p['name'] == name), None)
        if not p_obj: 
            messagebox.showerror("Error", "Product not found.")
            return
        
        # Convert to dictionary to support .get()
        p_obj = dict(p_obj)

        try:
            # Clean and parse numbers
            q_str = qty.replace(",", "").strip()
            r_str = rate.replace(",", "").strip()
            d_str = (self.make_item_disc_var.get() or "0").replace(",", "").strip()
            
            q = float(q_str)
            r = float(r_str)
            d = float(d_str)
            
            # check stock
            if p_obj['stock'] < q:
                if not messagebox.askyesno("Low Stock", f"Only {p_obj['stock']} in stock. Proceed anyway?"):
                    return

            # check cost
            cost = p_obj.get('cost_price', 0)
            if r < cost:
                if not messagebox.askyesno("Below Cost", f"Selling price (Rs. {r:,.2f}) is lower than cost (Rs. {cost:,.2f}). Proceed anyway?"):
                    return
            
            tot = (q * r)
            
            # Check for existing item to avoid duplicates
            existing_item = next((item for item in self.cart_items if item['product_id'] == p_obj['id']), None)
            
            # Extract cost_price dynamically handling dict or tuple
            c_price = p_obj.get('cost_price', 0) if isinstance(p_obj, dict) else 0

            # Percentage-based discount calculation
            line_total_disc = (q * r) * (d / 100.0)
            
            if existing_item:
                existing_item['qty'] += q
                # Recalculate discount based on total gross for the line
                existing_item['discount'] = (existing_item['qty'] * existing_item['rate']) * (d / 100.0)
                existing_item['total'] = (existing_item['qty'] * existing_item['rate']) - existing_item['discount']
            else:
                self.cart_items.append({
                    'product_id': p_obj['id'], 
                    'name': name, 
                    'qty': q, 
                    'rate': r, 
                    'cost': c_price,
                    'discount': line_total_disc, 
                    'total': tot - line_total_disc
                })
            self._redraw_invoice_cart()
            self._update_profit_display()
            self.make_ac.clear()
            self.make_qty_var.set("")
            self.make_rate_var.set("")
            self.make_item_disc_var.set("0")
            self.make_ac.entry.focus_set()
        except ValueError:
            messagebox.showerror("Error", "Please enter valid numbers for Rate and Qty.")
        except Exception as e:
            messagebox.showerror("Error", f"An unexpected error occurred: {str(e)}")

    def _remove_from_invoice(self, event):
        sel = self.make_tree.selection()
        if not sel: return
        idx = self.make_tree.index(sel[0])
        if idx < len(self.cart_items):
            self.cart_items.pop(idx)
            self._redraw_invoice_cart()
        else:
            print(f"Cart sync mismatch: idx {idx} vs len {len(self.cart_items)}")
        self._update_profit_display()

    def _on_received_change(self, *args):
        val = self.make_received_var.get()
        # Clean leading zeros for better responsiveness
        if len(val) > 1 and val.startswith("0") and val[1].isdigit():
            self.make_received_var.set(val[1:])
        self._recalc_invoice_totals()

    def _redraw_invoice_cart(self):
        for i in self.make_tree.get_children(): self.make_tree.delete(i)
        for idx, c in enumerate(self.cart_items, 1):
            # Mapping internal data to the 8 Xerox columns:
            # ("code", "name", "stp", "qty", "bon", "disc", "stax", "net")
            # Mapping internal data: ("code", "name", "stp", "qty", "disc", "net")
            self.make_tree.insert("", "end", values=(
                f"{3000+idx}", # Placeholder CODE
                c['name'], 
                f"{c['rate']:,.2f}", 
                int(c['qty']), 
                f"{c.get('discount', 0):,.2f}", 
                f"{(c['rate'] * c['qty']) - c.get('discount', 0):,.2f}"
            ))
        self._recalc_invoice_totals()

    def _recalc_invoice_totals(self, event=None):
        try:
            # 1. Bill Sum (Net of item discounts)
            gross_total = 0.0
            total_discount = 0.0
            for c in self.cart_items:
                try: 
                    gross_total += float(c['qty']) * float(c['rate'])
                    total_discount += float(c.get('discount', 0))
                except: pass
            bill_net = gross_total - total_discount
            
            # 2. Previous Balance
            try: old_bal = float(self.make_prev_bal_var.get())
            except: old_bal = 0.0
            
            # 3. Cash Received (Direct Fetch for zero-latency)
            try:
                # Try getting from variable first, then widget if needed
                raw = self.make_received_var.get().strip()
                received = float(raw) if raw else 0.0
            except:
                received = 0.0
                
            grand_total = bill_net + old_bal
            new_balance = grand_total - received
            
            # Update all summary labels
            if hasattr(self, 'lbl_bill_total'): self.lbl_bill_total.config(text=f"{gross_total:,.2f}")
            if hasattr(self, 'lbl_total_disc'): self.lbl_total_disc.config(text=f"{total_discount:,.2f}")
            if hasattr(self, 'lbl_old_bal'): self.lbl_old_bal.config(text=f"{old_bal:,.2f}")
            if hasattr(self, 'lbl_net'): self.lbl_net.config(text=f"Rs. {grand_total:,.2f}")
            
            if hasattr(self, 'lbl_new_bal'):
                lbl_color = "#FFAB00" if new_balance > 0.001 else "#00E676"
                self.lbl_new_bal.config(text=f"{new_balance:,.2f}", fg=lbl_color)

            self.update_idletasks()
        except: pass

    def _save_invoice_action(self, event=None, print_pdf=True):
        if not self.frames['make'].winfo_viewable(): return
        
        cust = self.make_cust_var.get().strip()
        mob = getattr(self, "make_mob_var", tk.StringVar()).get().strip()
        addr = getattr(self, "make_addr_var", tk.StringVar()).get().strip()
        ntn = getattr(self, "make_ntn_var", tk.StringVar()).get().strip()
        date_str = self.make_date_var.get().strip()
        
        # Convert display date to ISO format for Credit Book compatibility
        try:
            iso_date = datetime.datetime.strptime(date_str, "%d %b, %Y").strftime("%Y-%m-%d")
        except:
            iso_date = datetime.date.today().strftime("%Y-%m-%d")
        
        if not cust:
            messagebox.showerror("Error", "Customer name required.")
            return
        if not self.cart_items:
            messagebox.showerror("Error", "Invoice is empty.")
            return
            


        # Build items (Include item-level discount)
        clean_items = []
        for c in self.cart_items:
            clean_items.append({
                'product_id': c['product_id'],
                'qty': c['qty'],
                'rate': c['rate'],
                'discount': c.get('discount', 0)
            })

        try:
            # Calculate total invoice discount (sum of item-level discounts)
            # Since user doesn't want overall discount, we just sum item discounts
            disc_val = sum(c.get('discount', 0) for c in self.cart_items)
            
            subtotal = sum(c['qty'] * c['rate'] for c in self.cart_items)
            bill_net = subtotal - disc_val
            
            rec_val = 0.0
            try: rec_val = float(self.make_received_var.get() or 0)
            except: pass

            if self.editing_invoice_id:
                # --- UPDATE MODE ---
                inv_no = update_invoice(self.editing_invoice_id, cust, date_str, clean_items, disc_val, mobile=mob, address=addr, ntn=ntn)
                
                # Sync Ledger (Credit Book)
                raw_cust_code = self.make_cust_code_var.get().strip()
                cust_code = raw_cust_code.split(" - ")[-1].strip()
                # Fallback: Find by name if code is 0 but customer exists
                if (not cust_code or cust_code == "0") and cust.upper() != "COUNTER SALE":
                    set_db_mode('credit')
                    c_row = fetch_one("SELECT id FROM customers WHERE UPPER(TRIM(name)) = UPPER(TRIM(?))", (cust,))
                    if c_row: cust_code = str(c_row['id'])
                    set_db_mode('invoice')

                print(f"[LEDGER EDIT] cust_code={cust_code}, inv_no={inv_no}, bill_net={bill_net}, iso_date={iso_date}")
                if cust_code and cust_code != "0":
                    cust_id_int = int(cust_code)
                    set_db_mode('credit')
                    execute("DELETE FROM transactions WHERE comment LIKE ? AND customer_id = ?", (f"%{inv_no}%", cust_id_int))
                    execute("INSERT INTO transactions (customer_id, type, amount, date, comment) VALUES (?, ?, ?, ?, ?)",
                                 (cust_id_int, 'credit', bill_net, iso_date, f"Bill {inv_no} (Edited)"))
                    if rec_val > 0:
                        execute("INSERT INTO transactions (customer_id, type, amount, date, comment) VALUES (?, ?, ?, ?, ?)",
                                     (cust_id_int, 'received', rec_val, iso_date, f"Payment for {inv_no} (Edit)"))
                    set_db_mode('invoice')
                    print(f"[LEDGER EDIT] SUCCESS - Credit Book updated for customer_id={cust_id_int}")
                else:
                    print(f"[LEDGER EDIT] SKIPPED - no customer linked (Counter Sale or not found)")
                    
                msg = f"Invoice {inv_no} Updated & Ledger Synced!"
                self.editing_invoice_id = None
                if hasattr(self, 'lbl_edit_warning'): self.lbl_edit_warning.config(text="")
            else:
                # --- NEW INVOICE MODE ---
                inv_no = save_invoice(cust, date_str, clean_items, disc_val, mobile=mob, address=addr, ntn=ntn)
                
                raw_cust_code = self.make_cust_code_var.get().strip()
                cust_code = raw_cust_code.split(" - ")[-1].strip()
                # Fallback: Find by name if code is 0 but customer exists
                if (not cust_code or cust_code == "0") and cust.upper() != "COUNTER SALE":
                    set_db_mode('credit')
                    c_row = fetch_one("SELECT id FROM customers WHERE UPPER(TRIM(name)) = UPPER(TRIM(?))", (cust,))
                    if c_row: cust_code = str(c_row['id'])
                    set_db_mode('invoice')

                print(f"[LEDGER NEW] cust_code={cust_code}, inv_no={inv_no}, bill_net={bill_net}, iso_date={iso_date}")
                if cust_code and cust_code != "0":
                    cust_id_int = int(cust_code)
                    set_db_mode('credit')
                    execute("INSERT INTO transactions (customer_id, type, amount, date, comment) VALUES (?, ?, ?, ?, ?)",
                                 (cust_id_int, 'credit', bill_net, iso_date, f"Bill {inv_no}"))
                    if rec_val > 0:
                        execute("INSERT INTO transactions (customer_id, type, amount, date, comment) VALUES (?, ?, ?, ?, ?)",
                                     (cust_id_int, 'received', rec_val, iso_date, f"Payment for {inv_no}"))
                    set_db_mode('invoice')
                    print(f"[LEDGER NEW] SUCCESS - Credit Book updated for customer_id={cust_id_int}")
                else:
                    print(f"[LEDGER NEW] SKIPPED - Counter Sale or customer not found")
                msg = f"Invoice {inv_no} Saved and Stock Deducted!"
                
                # Export PDF conditionally
                if print_pdf:
                    orig = get_db_mode()
                    set_db_mode('invoice')
                    row = fetch_one("SELECT id FROM invoices WHERE invoice_no=?", (inv_no,))
                    full_data = get_invoice_full(row['id'])
                    set_db_mode(orig)
                    
                    path = filedialog.asksaveasfilename(
                        title="Save Invoice PDF",
                        defaultextension=".pdf",
                        initialfile=f"{inv_no}_{cust}.pdf"
                    )
                    if path:
                        # Fetch FRESH balance right before printing to ensure accuracy
                        # We use the code/ID if available
                        raw_c = self.make_cust_code_var.get().strip()
                        c_id = raw_c.split(" - ")[-1].strip()
                        
                        p_bal = 0.0
                        if c_id and c_id != "0":
                            from modules.customers import get_customer_balance
                            orig_m = get_db_mode()
                            set_db_mode('credit')
                            # The balance in DB now INCLUDES the bill we just saved (bill_net)
                            # So Previous Balance = Current Balance - bill_net
                            curr_bal = get_customer_balance(int(c_id))
                            p_bal = curr_bal - bill_net
                            set_db_mode(orig_m)
                        else:
                            # Fallback to the variable if it's a new or manual entry
                            try: p_bal = float(self.make_prev_bal_var.get())
                            except: p_bal = 0.0

                        try: r_val = float(self.make_received_var.get() or 0)
                        except: r_val = 0.0
                        
                        export_invoice_pdf(full_data, path, prev_bal=p_bal, received=r_val, current_bal=curr_bal if (c_id and c_id != "0") else None)
                        os.startfile(path)
                else:
                    messagebox.showinfo("Success", f"Invoice {inv_no} Saved and Stock Deducted!")
            
            # Reset all fields
            self.cart_items = []
            self.make_cust_code_var.set("0")
            self.make_cust_var.set("COUNTER SALE")
            self.make_mob_var.set("")
            self.make_addr_var.set("")
            self.make_ntn_var.set("")
            self.make_prev_bal_var.set(0.0)
            self.make_received_var.set("0")
            if hasattr(self, "lbl_bal_hint"): self.lbl_bal_hint.config(text="Balance: 0", fg=self.P_DIM)
            self.editing_invoice_id = None
            self._redraw_invoice_cart()
            self._refresh_make_invoice_no() # Refresh for next transaction
            if hasattr(self, 'make_code_ent'):
                self.make_code_ent.focus_set()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _toggle_profit_view(self, event=None):
        if not self.frames['make'].winfo_viewable() and not getattr(self, 'current_view_invoice', None):
            return
        self.profit_visible = not self.profit_visible
        self._update_profit_display()
        
    def _update_profit_display(self, event=None):
        if not getattr(self, 'profit_visible', False):
            self.lbl_profit_info.config(text="[Ctrl+P]: Profit", fg="#B0B3B8")
            return

        self.lbl_profit_info.config(fg="#00E676") # Active color

        # Calculate invoice cart profit
        inv_profit = 0
        for item in getattr(self, 'cart_items', []):
            qty = item.get('qty', 0)
            rate = item.get('rate', 0)
            cost = item.get('cost', 0)
            disc = item.get('discount', 0)
            inv_profit += (qty * (rate - cost)) - disc
            
        # Overall bill discount removed
        
        # Item-Specific Selection
        item_text = ""
        sel = self.make_tree.selection()
        if sel:
            try:
                idx = self.make_tree.index(sel[0])
                if 0 <= idx < len(self.cart_items):
                    item = self.cart_items[idx]
                    i_qty = item.get('qty', 0)
                    i_rate = item.get('rate', 0)
                    i_cost = item.get('cost', 0)
                    i_disc = item.get('discount', 0)
                    u_prof = i_rate - i_cost
                    t_prof = (i_qty * u_prof) - i_disc
                    item_text = f"  |  Item: Rs {t_prof:,.0f} (Rs {u_prof:,.0f}/u)"
            except: pass
        
        # Fetch Day Profit
        date_str = self.make_date_var.get()
        try:
            from datetime import datetime
            db_date = datetime.strptime(date_str, "%d %b, %Y").strftime("%Y-%m-%d")
        except:
            from datetime import datetime
            db_date = datetime.now().strftime("%Y-%m-%d")
            
        day_data = get_analytics_summary(db_date)
        day_profit = day_data.get('profit', 0) if day_data else 0
        
        self.lbl_profit_info.config(text=f"Day Profit: Rs {day_profit:,.0f}  |  Bill Profit: Rs {inv_profit:,.0f}{item_text}")

    # --- TAB 2: ADD NEW PRODUCT ---
    def _build_product_ui(self, parent):
        # reuse professional colors
        P_BG = "#131722"
        P_CARD = "#1C212E"
        P_INPUT_BG = "#232938"
        P_ACCENT = "#4A90E2"
        P_TEXT = "#FFFFFF"
        P_DIM = "#B0B3B8"
        
        parent.config(bg=P_BG)
        
        # --- TOP HEADER SECTION ---
        header = tk.Frame(parent, bg=P_BG, padx=25, pady=10)
        header.pack(fill="x")

        l_head = tk.Frame(header, bg=P_BG)
        l_head.pack(side="left")
        
        tk.Label(l_head, text="PRODUCT SETUP", font=("Segoe UI", 16, "bold"), bg=P_BG, fg=P_TEXT).pack(anchor="w")
        tk.Label(l_head, text="Configure your item catalog with a professional dashboard", font=("Segoe UI", 8), bg=P_BG, fg=P_DIM).pack(anchor="w")

        r_head = tk.Frame(header, bg=P_BG)
        r_head.pack(side="right")
        tk.Button(r_head, text="🏠 BACK TO MENU", font=("Segoe UI", 8, "bold"), bg="#2A2F3D", fg=P_DIM, relief="flat", padx=15, pady=5, cursor="hand2", command=lambda: self._toggle_sidebar(force=True)).pack()

        # --- ADD NEW FORM SECTION ---
        f_cont = tk.Frame(parent, bg=P_BG, padx=25, pady=10)
        f_cont.pack(fill="x")
        
        f = tk.Frame(f_cont, bg=P_CARD, padx=20, pady=20, highlightthickness=1, highlightbackground="#2A2F3D")
        f.pack(fill="x")
        
        # Helper to create inputs (Professional Style)
        def add_field(parent, label, var, row, col, width=20, state="normal"):
            tk.Label(parent, text=label, font=("Segoe UI", 8, "bold"), bg=P_CARD, fg=P_DIM).grid(row=row, column=col, sticky="w", padx=10, pady=(10, 0))
            ent = tk.Entry(parent, textvariable=var, font=("Segoe UI", 11), bg=P_INPUT_BG, fg=P_TEXT, insertbackground="white", relief="flat", width=width, state=state, disabledbackground="#1A1F2B")
            ent.grid(row=row+1, column=col, sticky="w", padx=10, pady=(2, 0), ipady=3)
            return ent

        # Row 0: Basic Info
        self.p_ent_code = tk.Entry(f, textvariable=self.p_code_var, font=("Segoe UI", 11, "bold"), bg=P_INPUT_BG, fg=P_ACCENT, insertbackground="white", relief="flat", width=20)
        tk.Label(f, text="PRODUCT CODE", font=("Segoe UI", 8, "bold"), bg=P_CARD, fg=P_DIM).grid(row=0, column=0, sticky="w", padx=10)
        self.p_ent_code.grid(row=1, column=0, sticky="w", padx=10, pady=(2, 0), ipady=3)
        
        self.p_code_hint_lbl = tk.Label(f, text="", font=("Segoe UI", 8), bg=P_CARD, fg="#00E676")
        self.p_code_hint_lbl.grid(row=2, column=0, sticky="w", padx=10)

        self.p_ent_name  = add_field(f, "PRODUCT NAME", self.p_name_var, 0, 1, width=35)
        self.p_ent_comp  = add_field(f, "COMPANY / BRAND", self.p_comp_var, 0, 2, width=25)
        
        # Status Label (Feedback)
        self.p_status_lbl = tk.Label(f, text="READY", font=("Segoe UI", 8, "bold"), bg=P_CARD, fg=P_DIM)
        self.p_status_lbl.grid(row=2, column=1, columnspan=2, sticky="w", padx=10, pady=(15, 0))
        
        # Action Buttons
        btn_row = tk.Frame(f, bg=P_CARD)
        btn_row.grid(row=3, column=0, columnspan=3, sticky="w", padx=10, pady=(10, 0))

        tk.Button(btn_row, text="➕ ADD TO CATALOG", bg="#28A745", fg="white", font=("Segoe UI", 10, "bold"), padx=30, pady=8, relief="flat", command=self._save_product, cursor="hand2").pack(side="left")
        tk.Button(btn_row, text="🔄 CLEAR", bg="#6C757D", fg="white", font=("Segoe UI", 10, "bold"), padx=30, pady=8, relief="flat", command=self._reset_product_setup_form, cursor="hand2").pack(side="left", padx=15)

        # Bindings for Enter Key Flow
        self.p_ent_code.bind("<Return>", self._check_code_uniqueness)
        self.p_ent_name.bind("<Return>", lambda e: self.p_ent_comp.focus_set())
        self.p_ent_comp.bind("<Return>", lambda e: self._save_product())


        # --- SEARCH & CATALOG SECTION ---
        t_cont = tk.Frame(parent, bg=P_BG, padx=25, pady=0)
        t_cont.pack(fill="both", expand=True)
        
        # New Universal Search Bar
        search_row = tk.Frame(t_cont, bg=P_BG)
        search_row.pack(fill="x", pady=(15, 5))
        
        tk.Label(search_row, text="🔍 SEARCH PRODUCT:", font=("Segoe UI", 9, "bold"), bg=P_BG, fg=P_ACCENT).pack(side="left", padx=(0, 10))
        
        def _on_search_change(*a):
            self.p_page = 1 # Reset to page 1 on search
            self._refresh_products_table()

        self.p_filter_var.trace_add("write", _on_search_change)
        filt_ent = tk.Entry(search_row, textvariable=self.p_filter_var, font=("Segoe UI", 11), bg=P_INPUT_BG, fg=P_TEXT, relief="flat", insertbackground="white", width=50)
        filt_ent.pack(side="left", ipady=4)
        tk.Label(search_row, text="(Search by Name or Code)", font=("Segoe UI", 8, "italic"), bg=P_BG, fg=P_DIM).pack(side="left", padx=10)

        # Catalog Label
        tk.Label(t_cont, text="ACTIVE PRODUCT CATALOG", font=("Segoe UI", 8, "bold"), bg=P_BG, fg=P_DIM).pack(anchor="w", pady=(5, 5))

        
        style = ttk.Style()
        style.configure("Products.Treeview", rowheight=30, background=P_CARD, foreground=P_TEXT, fieldbackground=P_CARD, borderwidth=0)
        style.configure("Products.Treeview.Heading", font=("Segoe UI", 10, "bold"), background="#2A2F3D", foreground=P_DIM, borderwidth=0)
        style.map("Products.Treeview", background=[("selected", P_ACCENT)])

        cols = ("code", "name", "company", "id")
        self.ptree = ttk.Treeview(t_cont, columns=cols, show="headings", style="Products.Treeview")
        
        col_map = {
            "code": ("CODE", 120),
            "name": ("PRODUCT NAME", 400),
            "company": ("COMPANY", 250)
        }
        for cid, (txt, w) in col_map.items():
            self.ptree.heading(cid, text=txt)
            self.ptree.column(cid, width=w, anchor="w" if cid=="name" else "center")
        
        # Hidden ID column
        self.ptree.column("id", width=0, stretch=False)
        
        # Right Click Context Menu
        self.p_menu = tk.Menu(self, tearoff=0, bg="#1C212E", fg="white", activebackground="#4A90E2")
        self.p_menu.add_command(label="✏️ Edit Product", command=self._edit_product_dialog_action)
        self.p_menu.add_command(label="🗑️ Delete Product", command=self._delete_product_action)
        
        self.ptree.bind("<Button-3>", self._show_ptree_menu)
        self.ptree.bind("<Double-1>", lambda e: self._edit_product_dialog_action())

        # --- PACKING ORDER (Ensure visibility) ---
        # 1. Pagination Controls First (Bottom-ish)
        pag_frame = tk.Frame(t_cont, bg=P_BG, pady=5)
        pag_frame.pack(side="bottom", fill="x")
        
        tk.Button(pag_frame, text="◀ PREV", font=("Segoe UI", 8, "bold"), bg="#1C212E", fg=P_DIM, relief="flat", padx=10, command=lambda: self._change_page(-1)).pack(side="left")
        self.p_page_lbl = tk.Label(pag_frame, text="Page 1 of 1", font=("Segoe UI", 9, "bold"), bg=P_BG, fg=P_TEXT, width=15)
        self.p_page_lbl.pack(side="left", padx=10)
        tk.Button(pag_frame, text="NEXT ▶", font=("Segoe UI", 8, "bold"), bg="#1C212E", fg=P_DIM, relief="flat", padx=10, command=lambda: self._change_page(1)).pack(side="left")

        # Sort Toggle
        self.p_sort_btn = tk.Button(pag_frame, text="⇅ NEWEST FIRST", font=("Segoe UI", 8, "bold"), bg="#1C212E", fg=P_ACCENT, relief="flat", padx=15, command=self._toggle_p_sort)
        self.p_sort_btn.pack(side="right", padx=10)

        # 3. Product Table (Middle - Fills remaining space)
        self.ptree.pack(side="top", fill="both", expand=True)

        self._refresh_products_table()

        self.p_ent_code.focus_set()

    def _reset_product_setup_form(self):
        """Safely clears the Add Product form."""
        self.p_name_var.set("")
        self.p_code_var.set(""); self.p_comp_var.set("")
        if hasattr(self, 'p_ent_code'): self.p_ent_code.focus_set()

    def _check_code_duplicate_live(self):
        """Real-time duplicate check for the Code field label."""
        cd = self.p_code_var.get().strip()
        if not cd:
            if hasattr(self, 'p_code_hint_lbl'): self.p_code_hint_lbl.config(text="")
            return

        # Use cache if available for better performance on every keystroke
        if hasattr(self, 'all_products_cache') and self.all_products_cache:
            existing = next((p for p in self.all_products_cache if str(p['code']) == cd), None)
        else:
            existing = next((p for p in get_all_products() if str(p['code']) == cd), None)

        if not hasattr(self, 'p_code_hint_lbl'): return
        
        if existing:
            self.p_code_hint_lbl.config(text="⚠️ Code already exists!", fg="#FF5252")
        else:
            self.p_code_hint_lbl.config(text="✅ Code is unique", fg="#4CAF50")

    def _check_code_uniqueness(self, event=None):
        cd = self.p_code_var.get().strip()
        if not cd: 
            messagebox.showwarning("Required", "Please enter a product code.")
            return "break"
        
        # Check if code already exists in catalog
        existing = next((p for p in get_all_products() if str(p['code']) == cd), None)
        if existing:
            messagebox.showerror("Duplicate Code", f"The code '{cd}' is already used by '{existing['name']}'.\nPlease choose a unique code.")
            self.p_ent_code.focus_set()
            return "break"
        
        # Move to next field
        self.p_ent_name.focus_set()
        return "break"

    def _save_product(self):
        n = self.p_name_var.get().strip()
        cd = self.p_code_var.get().strip()
        cmp = self.p_comp_var.get().strip()
        sale = self.p_price_var.get().strip()
        retail = self.p_retail_var.get().strip()
        
        if not n or not cd: 
            messagebox.showwarning("Incomplete", "Product Code and Name are required.")
            return

        try: 
            # Check if code already exists
            existing = next((p for p in get_all_products() if str(p['code']) == cd), None)
            if existing:
                messagebox.showerror("Conflict", f"Product code '{cd}' is already assigned to '{existing['name']}'.")
                return

            pid = add_product(n, float(sale or 0), cost_price=0, code=cd, company=cmp, retail_price=float(retail or 0))
            if self.p_status_lbl:
                self.p_status_lbl.config(text=f"✅ Success: Added {n}", fg="#00E676")
            self._refresh_product_list_cache()
            self._refresh_products_table()
            messagebox.showinfo("Success", "Product saved and added to catalog.")
            self._reset_product_setup_form()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _unlock_product_fields(self, event=None):

        query = self.p_code_var.get().strip()
        name_query = self.p_name_var.get().strip()
        
        if not query and not name_query: return
        
        # Check for existing product in cache
        all_p = get_all_products()
        existing = None
        
        # 1. Try search by the primary field (QUERY)
        if query:
            # Try Code match
            existing = next((dict(p) for p in all_p if p['code'] == query), None)
            
            # Try Name match (case-insensitive)
            if not existing:
                existing = next((dict(p) for p in all_p if p['name'].lower() == query.lower()), None)
            
            # Try Numeric ID match
            if not existing and query.isdigit():
                qid = int(query)
                existing = next((dict(p) for p in all_p if p['id'] == qid), None)
        
        # 2. Try search by Name field if primary field didn't find anything
        if not existing and name_query:
            existing = next((dict(p) for p in all_p if p['name'].lower() == name_query.lower()), None)
        
        # UI Activation
        for ent in [self.p_ent_comp, self.p_ent_batch, self.p_ent_price]:
            ent.config(state="normal")
        
        if existing:
            self.p_editing_id = existing['id']
            self.p_code_var.set(existing.get('code', ''))
            self.p_name_var.set(existing['name'])
            self.p_comp_var.set(existing.get('company', ''))
            self.p_batch_var.set(existing.get('batch_no', ''))
            self.p_price_var.set(str(existing['default_price']))
            if self.p_status_lbl: self.p_status_lbl.config(text=f"MODE: EDITING ID {existing['id']}", fg="#FFAB00")
            if self.p_btn_delete: self.p_btn_delete.config(state="normal")
        else:
            self.p_editing_id = None
            if self.p_status_lbl: self.p_status_lbl.config(text="MODE: CREATING NEW PRODUCT", fg="#00E676")
            if self.p_btn_delete: self.p_btn_delete.config(state="disabled")
        
        self.p_ent_name.focus_set()

    def _show_ptree_menu(self, event):
        item = self.ptree.identify_row(event.y)
        if item:
            self.ptree.selection_set(item)
            self.p_menu.post(event.x_root, event.y_root)

    def _edit_product_dialog_action(self):
        sel = self.ptree.selection()
        if not sel:
            messagebox.showwarning("Selection", "Please select a product from the table first.")
            return
        
        vals = self.ptree.item(sel[0])['values']
        p_id = vals[3]
        
        # Find in cache
        p = next((dict(item) for item in get_all_products() if item['id'] == p_id), None)
        if not p: return

        ProductEditDialog(self, p, self._on_product_edited_callback)

    def _on_product_edited_callback(self):
        self._refresh_product_list_cache()
        self._refresh_products_table()
        messagebox.showinfo("Success", "Product updated successfully.")

    def _delete_product_action(self):
        sel = self.ptree.selection()
        if not sel:
            messagebox.showwarning("Selection", "Please select a product from the table first.")
            return
        
        vals = self.ptree.item(sel[0])['values']
        p_code = vals[0]
        p_name = vals[1]
        p_id   = vals[3]
        
        if not messagebox.askyesno("Confirm Delete", f"Delete '{p_name}' (Code: {p_code})?\n\nThis will free up the code but keep historic invoices safe."):
            return
            
        try:
            delete_product(p_id)
            self._refresh_product_list_cache()
            self._refresh_products_table()
            messagebox.showinfo("Deleted", "Product removed from catalog. Code is now free.")
        except Exception as e:
            messagebox.showerror("Error", f"Deletion failed: {str(e)}")

    def _refresh_products_table(self):
        if not hasattr(self, 'ptree') or self.ptree is None: return
        for i in self.ptree.get_children(): self.ptree.delete(i)
        
        term = self.p_filter_var.get().lower().strip()
        all_prods = get_all_products()
        
        # Filter first
        filtered = []
        for row in all_prods:
            p = dict(row)
            if term:
                name_match = term in p['name'].lower()
                code_match = term in str(p.get('code', '')).lower()
                if not (name_match or code_match):
                    continue
            filtered.append(p)
        
        # Sort by ID
        filtered.sort(key=lambda x: x['id'], reverse=self.p_sort_desc)

        # Pagination Logic
        total_items = len(filtered)
        total_pages = max(1, (total_items + self.p_page_size - 1) // self.p_page_size)
        
        if self.p_page > total_pages: self.p_page = total_pages
        if self.p_page < 1: self.p_page = 1
        
        # Label update
        if hasattr(self, 'p_page_lbl'):
            self.p_page_lbl.config(text=f"Page {self.p_page} of {total_pages}")
            
        start = (self.p_page - 1) * self.p_page_size
        end = start + self.p_page_size
        page_items = filtered[start:end]

        for p in page_items:
            self.ptree.insert("", "end", values=(
                p.get('code',''), 
                p['name'], 
                p.get('company',''), 
                p['id']
            ))

    def _change_page(self, d):
        self.p_page += d
        self._refresh_products_table()

    def _toggle_p_sort(self):
        self.p_sort_desc = not self.p_sort_desc
        txt = "⇅ NEWEST FIRST" if self.p_sort_desc else "⇅ OLDEST FIRST"
        self.p_sort_btn.config(text=txt)
        self.p_page = 1 # Reset to page 1 on sort change
        self._refresh_products_table()

    def _build_stock_ui(self, parent):
        P_BG, P_CARD, P_INPUT_BG, P_ACCENT, P_TEXT, P_DIM = \
            self.P_BG, self.P_CARD, self.P_INPUT_BG, self.P_ACCENT, self.P_TEXT, self.P_DIM

        parent.config(bg=P_BG)
        
        # --- HEADER SECTION (Vendor & Meta) ---
        header = tk.Frame(parent, bg=P_BG, padx=25, pady=5)
        header.pack(fill="x")

        # Left: Vendor Card
        v_frame = tk.Frame(header, bg=P_BG)
        v_frame.pack(side="left")
        
        tk.Label(v_frame, text="SUPPLIER / VENDOR ID", font=("Segoe UI", 8, "bold"), bg=P_BG, fg=P_DIM).grid(row=0, column=0, sticky="w")
        self.v_id_ent = tk.Entry(v_frame, textvariable=self.vendor_id_var, font=("Segoe UI", 11, "bold"), bg=P_INPUT_BG, fg=P_ACCENT, width=12, relief="flat", insertbackground="white")
        self.v_id_ent.grid(row=1, column=0, sticky="w", pady=(2, 10), padx=(0, 15), ipady=3)
        
        tk.Label(v_frame, text="VENDOR NAME", font=("Segoe UI", 8, "bold"), bg=P_BG, fg=P_DIM).grid(row=0, column=1, sticky="w")
        self.v_name_ent = tk.Entry(v_frame, textvariable=self.vendor_name_var, font=("Segoe UI", 11, "bold"), bg=P_INPUT_BG, fg=P_TEXT, width=35, relief="flat", insertbackground="white")
        self.v_name_ent.grid(row=1, column=1, sticky="w", pady=(2, 10), padx=(0, 15), ipady=3)

        tk.Label(v_frame, text="⚡ ENTER: Add Product  |  CTRL+S: Save Purchase  |  CTRL+D: Remove Selected  |  CTRL+R: Clear Form", 
                 font=("Segoe UI", 8, "bold"), bg=P_BG, fg="#00E676").grid(row=2, column=0, columnspan=3, sticky="w", pady=(5, 0))

        # Prominent Vendor Balance Hint
        self.lbl_vbal_hint = tk.Label(v_frame, text="Prev Balance: 0", font=("Segoe UI", 10, "bold"), bg=P_BG, fg=P_DIM)
        self.lbl_vbal_hint.grid(row=1, column=2, sticky="sw", pady=2)

        # Right: TOP ACTION BAR & TOTAL SPOTLIGHT
        r_header = tk.Frame(header, bg=P_BG)
        r_header.pack(side="right", anchor="ne")
        
        # 1. Action Buttons Row (Top)
        btn_row = tk.Frame(r_header, bg=P_BG)
        btn_row.pack(side="top", anchor="e", pady=(0, 5))
        
        tk.Button(btn_row, text="💾 SAVE PURCHASE (Ctrl+S)", bg="#28A745", fg="white", font=("Segoe UI", 9, "bold"), padx=15, pady=5, relief="flat", command=self._finalize_stock_entry, cursor="hand2").pack(side="left", padx=5)
        tk.Button(btn_row, text="🏠 MENU", font=("Segoe UI", 8, "bold"), bg="#2A2F3D", fg=P_DIM, relief="flat", padx=15, pady=6, cursor="hand2", command=lambda: self._toggle_sidebar(force=True)).pack(side="left", padx=5)

        # 2. Main Total spotlight (Clean & Professional)
        t_row = tk.Frame(r_header, bg=P_BG)
        t_row.pack(side="top", anchor="e")
        
        self.stock_total_lbl = tk.Label(t_row, text="Rs. 0.00", font=("Segoe UI", 12, "bold"), bg=P_BG, fg="#00E676")
        self.stock_total_lbl.pack(side="left", padx=5)

        # 3. Meta Info (Date)
        tk.Label(r_header, text="DATE", font=("Segoe UI", 7, "bold"), bg=P_BG, fg=P_DIM).pack(side="top", anchor="e", pady=(5,0))
        self.stock_date_var = tk.StringVar(value=datetime.date.today().strftime("%d %b, %Y"))
        tk.Label(r_header, textvariable=self.stock_date_var, font=("Segoe UI", 9, "bold"), bg=P_BG, fg=P_TEXT).pack(side="top", anchor="e")

        # --- Real-time Vendor Link ---
        def _on_vendor_change(*args):
            val = self.vendor_id_var.get().strip()
            if not val or val == "0":
                self.vendor_name_var.set("CASH VENDOR")
                self.lbl_vbal_hint.config(text="Balance: 0", fg=P_DIM)
                self._recalc_stock_totals()
                return
            try:
                orig = get_db_mode()
                set_db_mode('debit')
                v_row = fetch_one("SELECT * FROM vendors WHERE id = ?", (val,))
                if v_row:
                    self.vendor_name_var.set(v_row['name'])
                    txs = fetch_all("SELECT type, amount FROM vendor_transactions WHERE vendor_id = ?", (val,))
                    bal = float(v_row['opening_balance'] or 0)
                    for t in txs:
                        if t['type'] == 'debit': bal += t['amount']
                        elif t['type'] == 'paid': bal -= t['amount']
                    
                    color = "#EF4444" if bal > 0 else "#00E676"
                    self.lbl_vbal_hint.config(text=f"Balance: Rs {bal:,.2f}", fg=color)
                else:
                    self.vendor_name_var.set("NOT FOUND")
                set_db_mode(orig)
            except: pass
            self._recalc_stock_totals()

        self.vendor_id_var.trace_add("write", _on_vendor_change)

        # Separator Line
        tk.Frame(parent, bg="#2A2F3D", height=1).pack(fill="x", padx=25, pady=5)

        # --- INPUT FORM SECTION (Main Entry Card) ---
        f_top = tk.Frame(parent, bg=P_BG)
        f_top.pack(fill="x", padx=25, pady=5)
        
        f = tk.Frame(f_top, bg=P_CARD, highlightthickness=1, highlightbackground="#232938")
        f.pack(fill="x", padx=10, pady=10)

        # Row 1: Product & Batch
        p_label_frame = tk.Frame(f, bg=P_CARD)
        p_label_frame.grid(row=0, column=0, columnspan=2, sticky="w", padx=10)
        tk.Label(p_label_frame, text="SELECT PRODUCT (Press Enter for Popup):", font=("Segoe UI", 8, "bold"), bg=P_CARD, fg=P_ACCENT).pack(side="left")
        self.lbl_stock_hint = tk.Label(p_label_frame, text="STOCK: --", font=("Segoe UI", 8, "bold"), bg=P_CARD, fg="#00E676")
        self.lbl_stock_hint.pack(side="left", padx=15)

        self.stock_ac = AutocompleteEntryInvoice(f, width=45, on_select_callback=self._stock_proceed_to_batch)
        self.stock_ac.grid(row=1, column=0, columnspan=2, sticky="ew", padx=10, pady=12)

        tk.Label(f, text="BATCH NO:", font=("Segoe UI", 8, "bold"), bg=P_CARD, fg=P_DIM).grid(row=0, column=2, sticky="w", padx=10)
        self.stock_ent_batch = tk.Entry(f, textvariable=self.stock_batch_var, font=("Segoe UI", 11), bg=P_INPUT_BG, fg=P_TEXT, relief="flat", insertbackground="white", width=20)
        self.stock_ent_batch.grid(row=1, column=2, columnspan=2, sticky="ew", padx=10, pady=12, ipady=3)

        # Row 2: Qty, Cost, Retail, Sale
        tk.Label(f, text="QUANTITY:", font=("Segoe UI", 8, "bold"), bg=P_CARD, fg=P_DIM).grid(row=2, column=0, sticky="w", padx=10)
        self.stock_ent_qty = tk.Entry(f, textvariable=self.stock_qty_var, font=("Segoe UI", 11, "bold"), bg=P_INPUT_BG, fg="#00E676", relief="flat", insertbackground="white", width=12)
        self.stock_ent_qty.grid(row=3, column=0, sticky="w", padx=10, pady=12, ipady=3)

        tk.Label(f, text="PURCHASE COST:", font=("Segoe UI", 8, "bold"), bg=P_CARD, fg=P_DIM).grid(row=2, column=1, sticky="w", padx=10)
        self.stock_ent_cost = tk.Entry(f, textvariable=self.stock_cost_var, font=("Segoe UI", 11), bg=P_INPUT_BG, fg=P_TEXT, relief="flat", insertbackground="white", width=12)
        self.stock_ent_cost.grid(row=3, column=1, sticky="w", padx=10, pady=12, ipady=3)

        tk.Label(f, text="RETAIL PRICE:", font=("Segoe UI", 8, "bold"), bg=P_CARD, fg=P_DIM).grid(row=2, column=2, sticky="w", padx=10)
        self.stock_ent_retail = tk.Entry(f, textvariable=self.stock_retail_var, font=("Segoe UI", 11), bg=P_INPUT_BG, fg=P_TEXT, relief="flat", insertbackground="white", width=12)
        self.stock_ent_retail.grid(row=3, column=2, sticky="w", padx=10, pady=12, ipady=3)

        tk.Label(f, text="SALE PRICE:", font=("Segoe UI", 8, "bold"), bg=P_CARD, fg=P_DIM).grid(row=2, column=3, sticky="w", padx=10)
        self.stock_ent_price = tk.Entry(f, textvariable=self.stock_price_var, font=("Segoe UI", 11), bg=P_INPUT_BG, fg=P_TEXT, relief="flat", insertbackground="white", width=12)
        self.stock_ent_price.grid(row=3, column=3, sticky="w", padx=10, pady=12, ipady=3)

        # Add Button
        btn_frame = tk.Frame(f, bg=P_CARD)
        btn_frame.grid(row=3, column=4, padx=15, pady=12, sticky="e")
        tk.Button(btn_frame, text="➕ ADD TO LIST", bg=P_ACCENT, fg="white", font=("Segoe UI", 9, "bold"), padx=25, pady=6, relief="flat", command=self._add_to_stock_list, cursor="hand2").pack()

        # --- PENDING LIST SECTION (Expanded & Professional) ---
        t_cont = tk.Frame(parent, bg=P_BG)
        t_cont.pack(fill="both", expand=True, padx=25, pady=20)

        tk.Label(t_cont, text="PENDING STOCK ENTRIES", font=("Segoe UI", 9, "bold"), bg=P_BG, fg=P_DIM).pack(anchor="w", pady=15)

        cols = ("name", "batch", "qty", "cost", "avg", "retail", "sale", "total")
        self.stock_tree = ttk.Treeview(t_cont, columns=cols, show="headings", style="Modern.Treeview")
        
        col_map = {
            "name": ("PRODUCT NAME", 250),
            "batch": ("BATCH NO", 120),
            "qty": ("QTY", 80),
            "cost": ("PURC PR", 100),
            "avg": ("NEW AVG", 100),
            "retail": ("RETAIL", 100),
            "sale": ("SALE PR", 100),
            "total": ("TOTAL", 120)
        }
        for cid, (txt, w) in col_map.items():
            self.stock_tree.heading(cid, text=txt)
            self.stock_tree.column(cid, width=w, anchor="w" if cid=="name" else "center")
        
        self.stock_tree.pack(fill="both", expand=True)

        # --- ENTER KEY CHAIN (The Workflow Magic) ---
        self.v_id_ent.bind("<Return>", lambda e: self.v_name_ent.focus_set())
        self.v_name_ent.bind("<Return>", lambda e: self.stock_ac.entry.focus_set())
        self.stock_ent_batch.bind("<Return>", lambda e: self.stock_ent_qty.focus_set())
        self.stock_ent_qty.bind("<Return>", lambda e: self.stock_ent_cost.focus_set())
        self.stock_ent_cost.bind("<Return>", lambda e: self.stock_ent_retail.focus_set())
        self.stock_ent_retail.bind("<Return>", lambda e: self.stock_ent_price.focus_set())
        self.stock_ent_price.bind("<Return>", lambda e: self._add_to_stock_list())

        # Shortcuts are handled by central dispatcher
        
        # --- FOOTER SUMMARY ---
        footer = tk.Frame(parent, bg=P_BG, padx=25, pady=5)
        footer.pack(fill="x", side="bottom")

        # Center Balance Spotlight
        f_mid = tk.Frame(footer, bg=P_BG)
        f_mid.pack(side="left", expand=True)
        tk.Label(f_mid, text="NET VENDOR BALANCE", font=("Segoe UI", 8, "bold"), bg=P_BG, fg="#FFAB00").pack()
        self.lbl_v_new_bal = tk.Label(f_mid, text="0.00", font=("Segoe UI", 20, "bold"), bg=P_BG, fg="#FFAB00")
        self.lbl_v_new_bal.pack()

        # Right Summary Grid
        f_right = tk.Frame(footer, bg=P_BG)
        f_right.pack(side="right")
        
        def add_vsum(label, row, col, color=P_TEXT, font_size=11):
            tk.Label(f_right, text=label, font=("Segoe UI", 7, "bold"), bg=P_BG, fg=P_DIM).grid(row=row, column=col, sticky="e", padx=10)
            lbl = tk.Label(f_right, text="0.00", font=("Segoe UI", font_size, "bold"), bg=P_BG, fg=color)
            lbl.grid(row=row+1, column=col, sticky="e", padx=10)
            return lbl

        self.lbl_v_bill = add_vsum("BILL TOTAL", 0, 0)
        self.lbl_v_prev = add_vsum("OLD BALANCE", 0, 1)

        # Start focus at Vendor ID if it's the first visit
        self.v_id_ent.focus_set()


    def _stock_autofill_prices(self):
        name = self.stock_ac.get().strip()
        row = next((p for p in self.all_products_cache if p['name'] == name), None)
        if row:
            p = dict(row)
            self.stock_cost_var.set(str(p.get('cost_price', 0)))
            self.stock_price_var.set(str(p.get('default_price', 0)))
            self.stock_retail_var.set(str(p.get('retail_price', 0)))
            self.stock_batch_var.set(str(p.get('batch_no', '')))
            # Update Current Stock Hint
            stk = p.get('stock', 0)
            self.lbl_stock_hint.config(text=f"STOCK: {stk}")

    def _stock_proceed_to_batch(self):
        """Autofill then move focus to batch."""
        self._stock_autofill_prices()
        self.stock_ent_batch.focus_set()

    def _refresh_stock_picker(self):
        """Refresh the visual product sidebar in Stock Entry."""
        if not hasattr(self, 'stock_picker_tree'): return
        term = self.stock_pick_search_var.get().lower().strip()
        if term == "search catalog...": term = ""
        
        for i in self.stock_picker_tree.get_children(): self.stock_picker_tree.delete(i)
        
        for p in self.all_products_cache:
            if term in str(p['code']).lower() or term in p['name'].lower():
                code_val = p['code'] if p['code'] else ""
                self.stock_picker_tree.insert("", "end", values=(code_val, p['name']))

    def _on_stock_picker_select(self):
        """Handle double-click in visual picker."""
        sel = self.stock_picker_tree.selection()
        if not sel: return
        item = self.stock_picker_tree.item(sel[0])
        name = item['values'][1]
        self.stock_ac.set(name)
        self._stock_proceed_to_batch()

    def _add_to_stock_list(self):
        name = self.stock_ac.get().strip()
        qty_str = self.stock_qty_var.get().strip()
        cost_str = self.stock_cost_var.get().strip()
        price_str = self.stock_price_var.get().strip()
        retail_str = self.stock_retail_var.get().strip()
        batch = self.stock_batch_var.get().strip()

        # Robust lookup (handles manual typing or case differences)
        p_obj = next((p for p in self.all_products_cache if p['name'].strip().lower() == name.lower()), None)
        if not p_obj:
            messagebox.showerror("Error", f"Could not find product '{name}' in catalog. Please select it from the dropdown.")
            return

        try:
            qty = float(qty_str)
            cost = float(cost_str)
            price = float(price_str)
            retail = float(retail_str)
            if qty <= 0: raise ValueError
        except:
            messagebox.showwarning("Input Error", "Please enter valid numbers for Quantity and Prices.")
            return

        # Calculate Projected Average for Visual Confirmation
        curr_qty = max(0, float(p_obj['stock'] or 0))
        curr_cost = float(p_obj['cost_price'] or 0)
        total_qty = curr_qty + qty
        if total_qty > 0:
            proj_avg = ((curr_qty * curr_cost) + (qty * cost)) / total_qty
        else:
            proj_avg = cost

        subtotal = qty * cost
        new_item = {
            'product_id': p_obj['id'],
            'name': name,
            'qty': qty,
            'cost': cost,
            'avg': proj_avg,
            'sale': price,
            'retail': retail,
            'batch_no': batch,
            'total': subtotal
        }
        self.stock_items_list.append(new_item)
        self._redraw_stock_tree()
        self._recalc_stock_totals()
        
        # Clear inputs
        # Clear ALL inputs for high-speed purchase entries
        self.stock_ac.set("")
        self.stock_qty_var.set("")
        self.stock_batch_var.set("")
        self.stock_cost_var.set("")
        self.stock_retail_var.set("")
        self.stock_price_var.set("")
        self.lbl_stock_hint.config(text="STOCK: --")
        self.stock_ac.entry.focus_set()

    def _remove_from_stock_list(self):
        sel = self.stock_tree.selection()
        if not sel: return
        idx = self.stock_tree.index(sel[0])
        if idx < len(self.stock_items_list):
            self.stock_items_list.pop(idx)
            self._redraw_stock_tree()
            self._recalc_stock_totals()

    def _recalc_stock_totals(self, *args):
        try:
            # 1. Total of current purchase list
            total_buy = sum(float(i['qty']) * float(i['cost']) for i in self.stock_items_list)
            
            # 2. Current Debt to Vendor (from hint label)
            prev_bal = 0.0
            try:
                txt = self.lbl_vbal_hint.cget("text")
                if "Rs" in txt:
                    # Robust extraction: get everything after Rs
                    parts = txt.split("Rs")
                    prev_bal = float(parts[-1].replace(",", "").strip())
                else:
                    # Fallback for "Prev Balance: 0"
                    num_part = "".join(filter(lambda x: x.isdigit() or x=='.', txt))
                    if num_part: prev_bal = float(num_part)
            except: pass
            
            new_bal = prev_bal + total_buy
            
            # 3. Update modern summary (footer)
            if hasattr(self, 'lbl_v_bill'): self.lbl_v_bill.config(text=f"{total_buy:,.2f}")
            if hasattr(self, 'lbl_v_prev'): self.lbl_v_prev.config(text=f"{prev_bal:,.2f}")
            if hasattr(self, 'lbl_v_new_bal'):
                 color = "#FFAB00" if new_bal > 0.001 else "#00E676"
                 self.lbl_v_new_bal.config(text=f"{new_bal:,.2f}", fg=color)
                 
            # 4. Fallback for legacy total label
            if hasattr(self, 'stock_total_lbl'):
                 self.stock_total_lbl.config(text=f"TOTAL BILL: Rs {total_buy:,.2f}")
        except: pass

    def _redraw_stock_tree(self): self._refresh_stock_tree()

    def _refresh_stock_tree(self):
        for i in self.stock_tree.get_children(): self.stock_tree.delete(i)
        for item in self.stock_items_list:
            self.stock_tree.insert("", "end", values=(
                item['name'], item['batch_no'], item['qty'], 
                f"{item['cost']:.2f}", f"{item['avg']:.2f}", f"{item['retail']:.2f}", f"{item['sale']:.2f}", f"{item['total']:.2f}"
            ))

    def _clear_stock_form(self, event=None):
        if self.stock_items_list:
            if not messagebox.askyesno("Confirm Refresh", "This will clear all pending stock entries. Continue?"):
                return
            
        self.stock_items_list = []
        self._redraw_stock_tree()
        self._recalc_stock_totals()
        
        # Clear Vendor & Inputs
        self.vendor_id_var.set("0")
        self.vendor_name_var.set("Local Stock")
        self._show_stock() # Resets focus to Vendor ID

    def _finalize_stock_entry(self):
        if not self.stock_items_list:
            messagebox.showwarning("Empty", "Your pending stock list is empty.")
            return
        
        if not messagebox.askyesno("Confirm", f"Finalize entries for {len(self.stock_items_list)} products?"):
            return

        try:
            v_id = self.vendor_id_var.get().strip() or "0"
            v_name = self.vendor_name_var.get().strip() or "Local Stock"
            
            if self.editing_stock_purchase_id:
                p_no = update_stock_purchase(self.editing_stock_purchase_id, self.stock_items_list, vendor_id=v_id, vendor_name=v_name)
                messagebox.showinfo("Success", f"Stock Entry '{p_no}' Updated successfully.")
            else:
                p_no = save_stock_purchase(self.stock_items_list, vendor_id=v_id, vendor_name=v_name)
                messagebox.showinfo("Success", f"Stock Entry '{p_no}' for '{v_name}' saved successfully.")
            
            self.stock_items_list = []
            self.vendor_id_var.set("0")
            self.vendor_name_var.set("Local Stock")
            self.editing_stock_purchase_id = None
            self._refresh_stock_tree()
            self._refresh_product_list_cache() 
            self._refresh_products_table()     
        except Exception as e:
            messagebox.showerror("Error", str(e))

    # --- TAB 4: SEARCH INVOICES ---
    def _build_search_ui(self, parent):
        header = tk.Frame(parent, bg=COLORS["bg_primary"], padx=20, pady=10)
        header.pack(fill="x")
        tk.Label(header, text="Search Invoices", font=FONTS["title"], bg=COLORS["bg_primary"], fg=COLORS["text_primary"]).pack(anchor="w")

        # --- MODE SELECTOR ---
        mode_container = tk.Frame(parent, bg=COLORS["bg_primary"], padx=20)
        mode_container.pack(fill="x")

        self.btn_search_cust = tk.Button(mode_container, text="👤 SEARCH BY CUSTOMER / INV #", 
                                       font=("Segoe UI", 9, "bold"), bg=COLORS["accent"], fg="white", 
                                       padx=15, pady=8, relief="flat", cursor="hand2",
                                       command=lambda: self._set_search_mode("customer"))
        self.btn_search_cust.pack(side="left", padx=(0, 10))

        self.btn_search_prod = tk.Button(mode_container, text="📦 SEARCH BY PRODUCT", 
                                       font=("Segoe UI", 9, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"], 
                                       padx=15, pady=8, relief="flat", cursor="hand2",
                                       command=lambda: self._set_search_mode("product"))
        self.btn_search_prod.pack(side="left")

        # --- SEARCH BAR AREA ---
        self.search_bar_frame = tk.Frame(parent, bg=COLORS["bg_secondary"], padx=20, pady=20)
        self.search_bar_frame.pack(fill="x", padx=20, pady=15)
        
        self._build_active_search_bar()

        t_frame = tk.Frame(parent, bg=COLORS["bg_primary"], padx=20)
        t_frame.pack(fill="both", expand=True)

        self.search_tree = ttk.Treeview(t_frame, columns=("inv", "date", "name", "total", "id"), show="headings", style="Modern.Treeview")
        self.search_tree.heading("inv", text="INVOICE NO")
        self.search_tree.heading("date", text="DATE")
        self.search_tree.heading("name", text="CUSTOMER NAME")
        self.search_tree.heading("total", text="TOTAL AMOUNT")
        
        self.search_tree.column("inv", width=120, anchor="w")
        self.search_tree.column("date", width=150, anchor="w")
        self.search_tree.column("name", width=300, anchor="w")
        self.search_tree.column("total", width=150, anchor="e")
        self.search_tree.column("id", width=0, stretch=False)
        
        self.search_tree.pack(fill="both", expand=True)
        self.search_tree.bind("<Double-1>", self._view_invoice_action)

    def _set_search_mode(self, mode):
        self.search_mode = mode
        # Update colors
        if mode == "customer":
            self.btn_search_cust.config(bg=COLORS["accent"], fg="white")
            self.btn_search_prod.config(bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"])
        else:
            self.btn_search_cust.config(bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"])
            self.btn_search_prod.config(bg=COLORS["accent"], fg="white")
        
        self.search_term.set("")
        self._build_active_search_bar()
        self._refresh_search_table()

    def _build_active_search_bar(self):
        for widget in self.search_bar_frame.winfo_children():
            widget.destroy()

        if self.search_mode == "customer":
            tk.Label(self.search_bar_frame, text="Enter Customer Name, Bill # or Mobile:", 
                     font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_primary"]).pack(side="left", padx=(0,10))
            ent = tk.Entry(self.search_bar_frame, textvariable=self.search_term, font=FONTS["body"], 
                           bg=COLORS["bg_card"], fg=COLORS["text_primary"], width=50)
            ent.pack(side="left", ipady=5)
            ent.focus_set()
            self.search_term.trace_add("write", lambda *a: self._refresh_search_table())
        else:
            tk.Label(self.search_bar_frame, text="Select Product (Press Enter for Search Dialog):", 
                     font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_primary"]).pack(side="left", padx=(0,10))
            self.search_ac = AutocompleteEntryInvoice(self.search_bar_frame, width=50, on_select_callback=self._refresh_search_table)
            self.search_ac.update_values_full(self.all_products_cache)
            self.search_ac.pack(side="left")
            self.search_ac.entry.focus_set()
            # Link the search_ac variable to the logic
            self.search_term = self.search_ac.var 
            self.search_term.trace_add("write", lambda *a: self._refresh_search_table())

    def _view_invoice_action(self, event):
        tree = event.widget
        sel = tree.selection()
        if not sel: return
        iid = tree.item(sel[0], 'values')[-1]
        
        full_data = get_invoice_full(iid)
        if full_data:
            # Switch to Tab 5 (History/Browser) and load the invoice
            self._show_history()
            self._load_invoice_to_dashboard(full_data)

    def _refresh_search_table(self):
        if not hasattr(self, 'search_tree'): return
        for i in self.search_tree.get_children(): self.search_tree.delete(i)
        
        term = self.search_term.get().strip()
        if not term: return # Don't search for empty

        invs = get_invoices(search_term=term)
        
        for v in invs[:100]: # Increased limit for search
            self.search_tree.insert("", "end", values=(v['invoice_no'], v['date'], v['customer_name'], f"Rs {v['net_total']:,.2f}", v['id']))

    # --- TAB 5: ADVANCED INVOICE BROWSER ---
    def _build_history_ui(self, parent):
        self.current_view_invoice = None
        
        # Main Container
        main = tk.Frame(parent, bg=COLORS["bg_primary"], padx=25, pady=10)
        main.pack(fill="both", expand=True)

        # 1. Top Bar: Search & Title
        top = tk.Frame(main, bg=COLORS["bg_primary"])
        top.pack(fill="x", pady=(0, 20))
        
        tk.Label(top, text="INVOICE VIEW", font=("Segoe UI", 16, "bold"), bg=COLORS["bg_primary"], fg=COLORS["accent"]).pack(side="left")
        
        search_f = tk.Frame(top, bg=COLORS["bg_secondary"], padx=10, pady=5)
        search_f.pack(side="right")
        tk.Label(search_f, text="Enter Invoice No:", font=("Segoe UI", 9), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(side="left", padx=5)
        self.inv_jump_var = tk.StringVar()
        jump_ent = tk.Entry(search_f, textvariable=self.inv_jump_var, font=("Segoe UI", 11, "bold"), bg=COLORS["bg_card"], fg=COLORS["text_primary"], width=20, borderwidth=0)
        jump_ent.pack(side="left", ipady=3)
        jump_ent.bind("<Return>", self._jump_to_invoice)

        # 2. Info Cards (Customer & Invoice Stats)
        cards = tk.Frame(main, bg=COLORS["bg_primary"])
        cards.pack(fill="x", pady=(0, 20))
        
        # Customer Card
        self.c_card = tk.Frame(cards, bg=COLORS["bg_secondary"], padx=20, pady=15, highlightthickness=1, highlightbackground="#2A2F3D")
        self.c_card.pack(side="left", fill="both", expand=True, padx=(0, 10))
        
        tk.Label(self.c_card, text="CUSTOMER DETAILS", font=("Segoe UI", 8, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent_light"]).pack(anchor="w")
        self.lbl_v_cust_name = tk.Label(self.c_card, text="---", font=("Segoe UI", 14, "bold"), bg=COLORS["bg_secondary"], fg="white")
        self.lbl_v_cust_name.pack(anchor="w", pady=(5, 0))
        self.lbl_v_cust_more = tk.Label(self.c_card, text="Acc: --- | Address: ---", font=("Segoe UI", 9), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"])
        self.lbl_v_cust_more.pack(anchor="w")

        # Invoice Card
        self.i_card = tk.Frame(cards, bg=COLORS["bg_secondary"], padx=20, pady=15, highlightthickness=1, highlightbackground="#2A2F3D")
        self.i_card.pack(side="left", fill="both", expand=True)
        
        tk.Label(self.i_card, text="INVOICE INFORMATION", font=("Segoe UI", 8, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent_light"]).pack(anchor="w")
        self.lbl_v_inv_no = tk.Label(self.i_card, text="INV-00-0000", font=("Segoe UI", 14, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent"])
        self.lbl_v_inv_no.pack(anchor="w", pady=(5, 0))
        self.lbl_v_inv_date = tk.Label(self.i_card, text="Date: ---", font=("Segoe UI", 9), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"])
        self.lbl_v_inv_date.pack(anchor="w")

        # 3. Items Table
        t_frame = tk.Frame(main, bg=COLORS["bg_primary"])
        t_frame.pack(fill="both", expand=True)
        
        cols = ("code", "name", "qty", "rate", "total")
        self.v_tree = ttk.Treeview(t_frame, columns=cols, show="headings", style="Modern.Treeview")
        self.v_tree.heading("code", text="CODE")
        self.v_tree.heading("name", text="ITEM NAME")
        self.v_tree.heading("qty", text="QTY")
        self.v_tree.heading("rate", text="RATE")
        self.v_tree.heading("total", text="NET AMOUNT")
        
        self.v_tree.column("code", width=100)
        self.v_tree.column("name", width=400)
        self.v_tree.column("qty", width=80, anchor="center")
        self.v_tree.column("rate", width=120, anchor="e")
        self.v_tree.column("total", width=150, anchor="e")
        self.v_tree.pack(fill="both", expand=True)

        # 4. Footer: Nav Hints & Total
        footer = tk.Frame(main, bg=COLORS["bg_primary"], pady=20)
        footer.pack(fill="x")
        
        hint = tk.Label(footer, text="⌨ Use UP / DOWN keys to browse | F4 to Print", font=("Segoe UI", 9, "italic"), bg=COLORS["bg_primary"], fg=COLORS["text_secondary"])
        hint.pack(side="left")

        tk.Button(footer, text="🖨 PRINT INVOICE", font=("Segoe UI", 10, "bold"), bg=COLORS["accent"], fg="white", 
                  padx=20, pady=8, relief="flat", cursor="hand2", command=self._print_current_invoice).pack(side="left", padx=20)
        
        tk.Button(footer, text="✏ EDIT BILL", font=("Segoe UI", 10, "bold"), bg="#FFA000", fg="white", 
                  padx=20, pady=8, relief="flat", cursor="hand2", command=self._edit_current_invoice).pack(side="left", padx=5)
        
        self.lbl_v_grand_total = tk.Label(footer, text="Rs 0.00", font=("Segoe UI", 24, "bold"), bg=COLORS["bg_primary"], fg="#00E676")
        self.lbl_v_grand_total.pack(side="right")
        tk.Label(footer, text="GRAND TOTAL:", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]).pack(side="right", padx=10, pady=8)

        # Bindings for Navigation (Bind to root for reliability, check frame visibility)
        self.bind("<Up>", lambda e: self._nav_invoice_global('prev'))
        self.bind("<Down>", lambda e: self._nav_invoice_global('next'))
        self.bind("<F4>", lambda e: self._print_current_invoice())

    def _nav_invoice_global(self, direction):
        # Only navigate if the History/Browser frame is currently visible
        if self.frames['history'].winfo_viewable():
            # If the search entry has focus, let it handle the keys
            focused = self.focus_get()
            if isinstance(focused, tk.Entry): return
            
            self._nav_invoice(direction)

    def _load_invoice_to_dashboard(self, data):
        if not data: return
        self.current_view_invoice = data['invoice']
        inv = data['invoice']
        items = data['items']
        
        # Update Info
        self.lbl_v_cust_name.config(text=inv['customer_name'].upper())
        
        # Fetch Real-time Customer Balance (Lookup by Name as fallback)
        cust_bal = 0.0
        try:
            cust_name = inv.get('customer_name')
            print(f"[DEBUG] Looking up credit balance for: '{cust_name}'")
            if cust_name and cust_name.upper() != "COUNTER SALE":
                orig = get_db_mode()
                set_db_mode('credit')
                c_row = fetch_one("SELECT id, opening_balance FROM customers WHERE UPPER(TRIM(name)) = UPPER(TRIM(?))", (cust_name,))
                print(f"[DEBUG] Customer row found: {dict(c_row) if c_row else 'NONE - Customer not in Credit Book'}")
                if c_row:
                    cust_id = c_row['id']
                    txs = fetch_all("SELECT type, amount FROM transactions WHERE customer_id = ?", (cust_id,))
                    print(f"[DEBUG] Transactions found: {len(txs)} rows")
                    cust_bal = float(c_row['opening_balance'] or 0)
                    for t in txs:
                        if t['type'] == 'credit': cust_bal += t['amount']
                        elif t['type'] == 'received': cust_bal -= t['amount']
                    print(f"[DEBUG] Final balance: Rs {cust_bal}")
                set_db_mode(orig)
        except Exception as debug_err:
            print(f"[DEBUG] ERROR in balance fetch: {debug_err}")
        
        color = "#EF4444" if cust_bal > 0 else "#00E676"
        self.lbl_v_cust_more.config(text=f"Mob: {inv.get('mobile','---')} | NTN: {inv.get('ntn','---')} | LEDGER: Rs {cust_bal:,.2f}", fg=color)
        
        self.lbl_v_inv_no.config(text=inv['invoice_no'])
        self.lbl_v_inv_date.config(text=f"Date: {inv['date']}")
        self.lbl_v_grand_total.config(text=f"Rs {inv['net_total']:,.2f}")
        
        # Update Items
        for i in self.v_tree.get_children(): self.v_tree.delete(i)
        for itm in items:
            self.v_tree.insert("", "end", values=(
                itm.get('barcode','---'), itm['name'], itm['qty'], 
                f"{itm['rate']:,.2f}", f"{(itm['qty']*itm['rate']):,.2f}"
            ))

    def _jump_to_invoice(self, event=None):
        no = self.inv_jump_var.get().strip()
        if not no: return
        data = get_invoice_by_no(no)
        if data:
            self._load_invoice_to_dashboard(data)
            self.inv_jump_var.set("")
        else:
            messagebox.showwarning("Not Found", f"Invoice '{no}' not found.")

    def _nav_invoice(self, direction):
        if not self.current_view_invoice or self.current_view_invoice is None:
            # Starting point: Get the LATEST invoice
            results = get_invoices()
            if results:
                data = get_invoice_full(results[0]['id'])
                self._load_invoice_to_dashboard(data)
            return
            
        data = get_adjacent_invoice(self.current_view_invoice['id'], direction)
        if data:
            self._load_invoice_to_dashboard(data)

    def _print_current_invoice(self):
        if not self.current_view_invoice:
            messagebox.showwarning("No Invoice", "Please select an invoice to print first.")
            return
            
        full_data = get_invoice_full(self.current_view_invoice['id'])
        if not full_data: return

        path = filedialog.asksaveasfilename(
            title="Save Invoice", defaultextension=".pdf",
            initialfile=f"{full_data['invoice']['invoice_no']}.pdf"
        )
        if path:
            export_invoice_pdf(full_data, path)
            os.startfile(path)

    def _edit_current_invoice(self):
        if not self.current_view_invoice:
            messagebox.showwarning("No Invoice", "Please select an invoice to edit first.")
            return
            
        full_data = get_invoice_full(self.current_view_invoice['id'])
        if not full_data: return

        self._switching_to_edit = True
        self._show_make()
        self._switching_to_edit = False

        inv = full_data['invoice']
        self.editing_invoice_id = inv['id']
        self.lbl_edit_warning.config(text=f"⚠️ EDITING MODE: Updating {inv['invoice_no']}")
        
        # Override visual details
        self.make_inv_no_var.set(inv['invoice_no'])
        self.make_cust_var.set(inv['customer_name'])
        self.make_mob_var.set(inv.get('mobile', ''))
        self.make_addr_var.set(inv.get('address', ''))
        self.make_ntn_var.set(inv.get('ntn', ''))
        self.make_disc_var.set(str(inv.get('discount', 0)))

        # CRITICAL: Recover Customer ID for Ledger Sync
        orig = get_db_mode()
        set_db_mode('credit')
        # Use Case-Insensitive matching to be robust
        c_row = fetch_one("SELECT id FROM customers WHERE UPPER(TRIM(name)) = UPPER(TRIM(?))", (inv['customer_name'],))
        if c_row:
            self.make_cust_code_var.set(str(c_row['id']))
        else:
            self.make_cust_code_var.set("0")
        set_db_mode(orig)
        
        # Load items into cart
        self.cart_items = []
        for itm in full_data['items']:
            self.cart_items.append({
                'product_id': itm['product_id'], 
                'name': itm['name'], 
                'qty': itm['qty'], 
                'rate': itm['rate'], 
                'cost': itm.get('cost_price', 0),
                'discount': 0, # Line-item discount not inherently tracked per legacy schema but can be set 0
                'total': itm['total']
            })
        self.make_disc_var.set(str(inv.get('discount', 0)))
        
        self._show_make()
        self._redraw_invoice_cart()

    # --- TAB 6: ADVANCED STOCK HISTORY BROWSER ---
    def _build_stock_history_ui(self, parent):
        self.current_view_stock_p = None
        
        main = tk.Frame(parent, bg=COLORS["bg_primary"], padx=25, pady=10)
        main.pack(fill="both", expand=True)

        # 1. Top Bar
        top = tk.Frame(main, bg=COLORS["bg_primary"])
        top.pack(fill="x", pady=(0, 20))
        tk.Label(top, text="STOCK ADDITION HISTORY", font=("Segoe UI", 16, "bold"), bg=COLORS["bg_primary"], fg="#FFD700").pack(side="left")
        
        # 2. Info Cards
        cards = tk.Frame(main, bg=COLORS["bg_primary"])
        cards.pack(fill="x", pady=(0, 20))
        
        self.sp_card = tk.Frame(cards, bg=COLORS["bg_secondary"], padx=20, pady=15, highlightthickness=1, highlightbackground="#2A2F3D")
        self.sp_card.pack(side="left", fill="both", expand=True, padx=(0, 10))
        tk.Label(self.sp_card, text="PURCHASE / VENDOR INFO", font=("Segoe UI", 8, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent_light"]).pack(anchor="w")
        self.lbl_v_sp_no = tk.Label(self.sp_card, text="PCH-00-0000", font=("Segoe UI", 14, "bold"), bg=COLORS["bg_secondary"], fg="#FFD700")
        self.lbl_v_sp_no.pack(anchor="w", pady=(5, 0))
        self.lbl_v_sp_vendor = tk.Label(self.sp_card, text="Vendor: Local Stock", font=("Segoe UI", 11, "bold"), bg=COLORS["bg_secondary"], fg="white")
        self.lbl_v_sp_vendor.pack(anchor="w")
        self.lbl_v_sp_date = tk.Label(self.sp_card, text="Date: ---", font=("Segoe UI", 9), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"])
        self.lbl_v_sp_date.pack(anchor="w")

        # Total Bill Card (Moved to top for visibility)
        self.t_card = tk.Frame(cards, bg=COLORS["bg_secondary"], padx=20, pady=15, highlightthickness=1, highlightbackground="#2A2F3D")
        self.t_card.pack(side="right", fill="both", expand=True)
        tk.Label(self.t_card, text="SESSION TOTAL", font=("Segoe UI", 8, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent_light"]).pack(anchor="e")
        self.lbl_v_sp_total = tk.Label(self.t_card, text="Rs 0.00", font=("Segoe UI", 22, "bold"), bg=COLORS["bg_secondary"], fg="#00E676")
        self.lbl_v_sp_total.pack(anchor="e", pady=(5, 0))
        tk.Label(self.t_card, text="⌨ Use UP/DOWN to browse", font=("Segoe UI", 8, "italic"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(anchor="e")

        # 4. Footer (Packed first at bottom)
        footer = tk.Frame(main, bg=COLORS["bg_primary"], pady=20)
        footer.pack(side="bottom", fill="x")
        
        hint = tk.Label(footer, text="⌨ Use UP / DOWN keys to browse", font=("Segoe UI", 9, "italic"), bg=COLORS["bg_primary"], fg=COLORS["text_secondary"])
        hint.pack(side="left")

        tk.Button(footer, text="🖨 PRINT STOCK", font=("Segoe UI", 10, "bold"), bg=COLORS["accent"], fg="white", 
                  padx=20, pady=8, relief="flat", cursor="hand2", command=self._print_current_stock).pack(side="left", padx=20)
        
        tk.Button(footer, text="✏ EDIT BILL", font=("Segoe UI", 10, "bold"), bg="#FFA000", fg="white", 
                  padx=20, pady=8, relief="flat", cursor="hand2", command=self._edit_current_stock).pack(side="left", padx=5)

        # 3. Table (Takes remaining space)
        t_frame = tk.Frame(main, bg=COLORS["bg_primary"])
        t_frame.pack(side="top", fill="both", expand=True)
        
        self.v_sp_tree = ttk.Treeview(t_frame, columns=("name", "qty", "cost", "sale", "batch"), show="headings", style="Modern.Treeview")
        self.v_sp_tree.heading("name", text="PRODUCT NAME")
        self.v_sp_tree.heading("qty", text="QTY")
        self.v_sp_tree.heading("cost", text="COST PRICE")
        self.v_sp_tree.heading("sale", text="SALE PRICE")
        self.v_sp_tree.heading("batch", text="BATCH NO")
        
        self.v_sp_tree.column("name", width=350)
        self.v_sp_tree.column("qty", width=80, anchor="center")
        self.v_sp_tree.column("cost", width=120, anchor="e")
        self.v_sp_tree.column("sale", width=120, anchor="e")
        self.v_sp_tree.column("batch", width=120, anchor="center")
        self.v_sp_tree.pack(fill="both", expand=True)

        # Separator Line
        tk.Frame(main, bg="#232938", height=1).pack(side="bottom", fill="x", pady=10)

        # Bindings
        parent.bind("<Up>", lambda e: self._nav_stock_p_global('prev'))
        parent.bind("<Down>", lambda e: self._nav_stock_p_global('next'))

    def _nav_stock_p_global(self, direction):
        if self.frames['stock_history'].winfo_viewable():
            self._nav_stock_p(direction)

    def _load_stock_to_dashboard(self, data):
        if not data: return
        self.current_view_stock_p = data['purchase']
        p = data['purchase']
        items = data['items']
        self.lbl_v_sp_no.config(text=p['purchase_no'])
        self.lbl_v_sp_vendor.config(text=f"Vendor: {p.get('vendor_name','Local Stock')}")
        self.lbl_v_sp_date.config(text=f"Date: {p['date']}")
        self.lbl_v_sp_total.config(text=f"Rs {p['total_cost']:,.2f}")
        for i in self.v_sp_tree.get_children(): self.v_sp_tree.delete(i)
        for itm in items:
            self.v_sp_tree.insert("", "end", values=(itm['name'], itm['qty'], itm['cost'], itm['sale_price'], itm['batch_no']))

    def _nav_stock_p(self, direction):
        if not self.current_view_stock_p or self.current_view_stock_p is None:
            res = get_stock_purchases()
            if res: self._load_stock_to_dashboard(get_stock_purchase_full(res[0]['id']))
            return
        data = get_adjacent_stock_purchase(self.current_view_stock_p['id'], direction)
        if data: self._load_stock_to_dashboard(data)

    def _print_current_stock(self):
        if not self.current_view_stock_p:
            messagebox.showwarning("No Selection", "Please select a stock purchase to print first.")
            return
        
        full_data = get_stock_purchase_full(self.current_view_stock_p['id'])
        if not full_data: return

        path = filedialog.asksaveasfilename(
            title="Save Stock Purchase", defaultextension=".pdf",
            initialfile=f"{full_data['purchase']['purchase_no']}.pdf"
        )
        if path:
            from utils.pdf_export import export_stock_purchase_pdf
            export_stock_purchase_pdf(full_data, path)
            os.startfile(path)

    def _edit_current_stock(self):
        if not self.current_view_stock_p:
            messagebox.showwarning("No Selection", "Please select a stock purchase to edit first.")
            return
            
        full_data = get_stock_purchase_full(self.current_view_stock_p['id'])
        if not full_data: return

        p = full_data['purchase']
        self.editing_stock_purchase_id = p['id']

        self.vendor_id_var.set(str(p.get('vendor_id', '0')))
        self.vendor_name_var.set(p.get('vendor_name', 'Local Stock'))
        
        self.stock_items_list = []
        for itm in full_data['items']:
            self.stock_items_list.append({
                'product_id': itm['product_id'],
                'name': itm['name'],
                'qty': itm['qty'],
                'cost': itm['cost'],
                'sale': itm['sale_price'],
                'retail': itm['retail_price'],
                'batch_no': itm.get('batch_no', ''),
                'avg': itm['cost'], # Added to fix KeyError: 'avg'
                'total': itm['qty'] * itm['cost']
            })
            
        self._show_stock()
        self._refresh_stock_tree()

    # --- TAB 7: SALES & PROFIT ANALYTICS ---
    def _build_analytics_ui(self, parent):
        self.canvas_daily = None
        self.canvas_monthly = None
        
        # Filter & Pagination Vars
        self.ana_start_var = tk.StringVar(value=datetime.date.today().strftime("%Y-%m-%d"))
        self.ana_end_var = tk.StringVar(value=datetime.date.today().strftime("%Y-%m-%d"))
        self.ana_page = 1
        self.ana_page_size = 15

        # 1. Scrollable Container Setup
        canv_cont = tk.Frame(parent, bg=COLORS["bg_primary"])
        canv_cont.pack(fill="both", expand=True)
        
        self.ana_canvas = tk.Canvas(canv_cont, bg=COLORS["bg_primary"], highlightthickness=0)
        v_scroll = ttk.Scrollbar(canv_cont, orient="vertical", command=self.ana_canvas.yview)
        
        self.scroll_f = tk.Frame(self.ana_canvas, bg=COLORS["bg_primary"], padx=25, pady=20)
        self.ana_canvas.create_window((0, 0), window=self.scroll_f, anchor="nw", width=parent.winfo_width())
        
        self.ana_canvas.configure(yscrollcommand=v_scroll.set)
        v_scroll.pack(side="right", fill="y")
        self.ana_canvas.pack(side="left", fill="both", expand=True)
        
        # Adjust scroll region dynamically
        self.scroll_f.bind("<Configure>", lambda e: self.ana_canvas.configure(scrollregion=self.ana_canvas.bbox("all")))
        parent.bind("<Configure>", lambda e: self.ana_canvas.itemconfigure(1, width=e.width - 20))

        main = self.scroll_f

        # --- NEW DATE FILTER BAR ---
        filter_bar = tk.Frame(main, bg="#1C212E", padx=20, pady=15, highlightthickness=1, highlightbackground="#2A2F3D")
        filter_bar.pack(fill="x", pady=(0, 25))

        tk.Label(filter_bar, text="📅 FILTER ANALYTICS:", font=("Segoe UI", 9, "bold"), bg="#1C212E", fg="#4A90E2").pack(side="left", padx=(0, 20))
        
        tk.Label(filter_bar, text="FROM:", font=("Segoe UI", 8, "bold"), bg="#1C212E", fg=COLORS["text_secondary"]).pack(side="left", padx=5)
        e_start = tk.Entry(filter_bar, textvariable=self.ana_start_var, font=("Segoe UI", 10), bg="#232938", fg="white", relief="flat", width=12)
        e_start.pack(side="left", padx=5, ipady=3)

        tk.Label(filter_bar, text="TO:", font=("Segoe UI", 8, "bold"), bg="#1C212E", fg=COLORS["text_secondary"]).pack(side="left", padx=5)
        e_end = tk.Entry(filter_bar, textvariable=self.ana_end_var, font=("Segoe UI", 10), bg="#232938", fg="white", relief="flat", width=12)
        e_end.pack(side="left", padx=5, ipady=3)

        def _set_today_filter():
            today = datetime.date.today().strftime("%Y-%m-%d")
            self.ana_start_var.set(today)
            self.ana_end_var.set(today)
            self._refresh_analytics()

        def _set_month_filter():
            today = datetime.date.today()
            first = today.replace(day=1).strftime("%Y-%m-%d")
            self.ana_start_var.set(first)
            self.ana_end_var.set(today.strftime("%Y-%m-%d"))
            self._refresh_analytics()

        tk.Button(filter_bar, text="🔍 APPLY FILTER", bg=COLORS["accent"], fg="white", font=("Segoe UI", 8, "bold"), padx=15, relief="flat", command=self._refresh_analytics, cursor="hand2").pack(side="left", padx=15)
        tk.Button(filter_bar, text="TODAY SALES", bg="#28A745", fg="white", font=("Segoe UI", 8, "bold"), padx=10, relief="flat", command=_set_today_filter, cursor="hand2").pack(side="left", padx=5)
        tk.Button(filter_bar, text="MONTHLY SALES", bg="#FFA000", fg="white", font=("Segoe UI", 8, "bold"), padx=10, relief="flat", command=_set_month_filter, cursor="hand2").pack(side="left", padx=5)


        # Header Row (Title + Refresh)
        header = tk.Frame(main, bg=COLORS["bg_primary"])
        header.pack(fill="x", pady=(0, 25))
        tk.Label(header, text="SALES & PROFIT ANALYTICS", font=("Segoe UI", 20, "bold"), bg=COLORS["bg_primary"], fg="white").pack(side="left")
        
        tk.Button(header, text="🔄 REFRESH DATA", font=("Segoe UI", 9, "bold"), bg=COLORS["accent"], fg="white", 
                  padx=15, pady=8, relief="flat", cursor="hand2", command=self._refresh_analytics).pack(side="right")

        # 2. Performance Cards
        card_row = tk.Frame(main, bg=COLORS["bg_primary"])
        card_row.pack(fill="x", pady=(0, 25))

        self.ana_cards = {}
        card_configs = [
            ("TODAY'S SALE", "sale_today", COLORS["accent"]),
            ("RANGE PROFIT", "profit_today", "#00E676"),
            ("TOTAL EXPENSES", "expense_range", COLORS["danger"]),
            ("NET PROFIT", "net_profit", "#4A90E2")
        ]

        for title, key, color in card_configs:
            f = tk.Frame(card_row, bg=COLORS["bg_secondary"], padx=20, pady=20, highlightthickness=1, highlightbackground="#2A2F3D")
            f.pack(side="left", fill="both", expand=True, padx=5)
            tk.Label(f, text=title, font=("Segoe UI", 8, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(anchor="w")
            lbl = tk.Label(f, text="Rs 0.00", font=("Segoe UI", 18, "bold"), bg=COLORS["bg_secondary"], fg=color)
            lbl.pack(anchor="w", pady=(10, 0))
            self.ana_cards[key] = lbl

        # 3. Graph Analysis Navigation (Hidden by Default)
        graph_nav = tk.Frame(main, bg="#1C212E", padx=20, pady=25, highlightthickness=1, highlightbackground="#2A2F3D")
        graph_nav.pack(fill="x", pady=10)
        
        tk.Label(graph_nav, text="📈 VISUAL ANALYTICS:", font=("Segoe UI", 9, "bold"), bg="#1C212E", fg="#4A90E2").pack(side="left", padx=(0, 25))

        btn_style = {"font": ("Segoe UI", 9, "bold"), "fg": "white", "padx": 25, "pady": 10, "relief": "flat", "cursor": "hand2"}
        
        tk.Button(graph_nav, text="📅 VIEW DAILY PERFORMANCE GRAPH", bg=COLORS["accent"], command=lambda: self._zoom_graph("daily"), **btn_style).pack(side="left", padx=10)
        tk.Button(graph_nav, text="📊 VIEW MONTHLY PROFIT REPORT", bg="#00C853", command=lambda: self._zoom_graph("monthly"), **btn_style).pack(side="left", padx=10)
        
        tk.Label(graph_nav, text="Choose a view to open detailed visualization", font=("Segoe UI", 8, "italic"), bg="#1C212E", fg=COLORS["text_secondary"]).pack(side="left", padx=20)

        # Main UI handles no static canvases now
        self.canvas_daily = None
        self.canvas_monthly = None

        # 4. Detailed Invoice Log (Real-time Profit per invoice)
        inv_log_f = tk.Frame(main, bg=COLORS["bg_primary"], pady=30)
        inv_log_f.pack(fill="both", expand=True)
        tk.Label(inv_log_f, text="DETAILED BILL-BY-BILL PROFIT LOG", font=("Segoe UI", 12, "bold"), bg=COLORS["bg_primary"], fg="#FFD700").pack(anchor="w", pady=(0, 15))
        
        self.ana_inv_tree = ttk.Treeview(inv_log_f, columns=("inv", "cust", "date", "sale", "profit"), show="headings", style="Modern.Treeview", height=12)
        self.ana_inv_tree.heading("inv", text="BILL NO")
        self.ana_inv_tree.heading("cust", text="CUSTOMER")
        self.ana_inv_tree.heading("date", text="DATE")
        self.ana_inv_tree.heading("sale", text="BILL TOTAL")
        self.ana_inv_tree.heading("profit", text="PROFIT")
        
        self.ana_inv_tree.column("inv", width=120, anchor="center")
        self.ana_inv_tree.column("cust", width=250, anchor="w")
        self.ana_inv_tree.column("date", width=100, anchor="center")
        self.ana_inv_tree.column("sale", width=120, anchor="e")
        self.ana_inv_tree.column("profit", width=120, anchor="e")
        self.ana_inv_tree.pack(fill="both", expand=True)

        # Pagination for Invoice Log
        self.ana_pag_f = tk.Frame(inv_log_f, bg=COLORS["bg_primary"], pady=10)
        self.ana_pag_f.pack(fill="x")
        
        self.btn_ana_prev = tk.Button(self.ana_pag_f, text="◀ PREVIOUS", font=("Segoe UI", 8, "bold"), bg="#1C212E", fg=COLORS["text_secondary"], relief="flat", padx=15, pady=5, command=lambda: self._change_ana_page(-1))
        self.btn_ana_prev.pack(side="left")
        
        self.lbl_ana_page = tk.Label(self.ana_pag_f, text="Page 1 of 1", font=("Segoe UI", 9, "bold"), bg=COLORS["bg_primary"], fg="white", width=20)
        self.lbl_ana_page.pack(side="left", padx=20)
        
        self.btn_ana_next = tk.Button(self.ana_pag_f, text="NEXT ▶", font=("Segoe UI", 8, "bold"), bg="#1C212E", fg=COLORS["text_secondary"], relief="flat", padx=15, pady=5, command=lambda: self._change_ana_page(1))
        self.btn_ana_next.pack(side="left")

        # 5. Day-wise Summary Log
        sum_log_f = tk.Frame(main, bg=COLORS["bg_primary"], pady=20)
        sum_log_f.pack(fill="both", expand=True)
        tk.Label(sum_log_f, text="DAY-WISE AGGREGATED SUMMARY", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]).pack(anchor="w", pady=(0, 10))
        
        self.ana_tree = ttk.Treeview(sum_log_f, columns=("date", "sale", "gross", "exp", "net", "margin"), show="headings", style="Modern.Treeview", height=6)
        self.ana_tree.heading("date", text="DATE")
        self.ana_tree.heading("sale", text="SALE")
        self.ana_tree.heading("gross", text="GROSS PROFIT")
        self.ana_tree.heading("exp", text="EXPENSES")
        self.ana_tree.heading("net", text="NET PROFIT")
        self.ana_tree.heading("margin", text="MARGIN %")
        
        self.ana_tree.column("date", width=100, anchor="center")
        self.ana_tree.column("sale", width=120, anchor="e")
        self.ana_tree.column("gross", width=120, anchor="e")
        self.ana_tree.column("exp", width=110, anchor="e")
        self.ana_tree.column("net", width=120, anchor="e")
        self.ana_tree.column("margin", width=80, anchor="center")
        self.ana_tree.pack(fill="both", expand=True)

    def _change_ana_page(self, delta):
        self.ana_page += delta
        if self.ana_page < 1: self.ana_page = 1
        self._refresh_analytics()

    def _refresh_analytics(self, reset_page=False):
        if reset_page: self.ana_page = 1
        
        try:
            start = self.ana_start_var.get()
            end = self.ana_end_var.get()
            
            # Fetch Data
            summary = get_analytics_summary(end)
            daily = get_daily_sales_analytics(30)
            monthly = get_monthly_sales_analytics(12)
            
            # Pagination Logic
            total_items = get_analytics_total_count(start, end)
            total_pages = max(1, (total_items + self.ana_page_size - 1) // self.ana_page_size)
            
            if self.ana_page > total_pages: self.ana_page = total_pages
            offset = (self.ana_page - 1) * self.ana_page_size
            
            invoices = get_invoice_profit_analytics(limit=self.ana_page_size, offset=offset, start_date=start, end_date=end)

            # Update Pagination UI
            self.lbl_ana_page.config(text=f"Page {self.ana_page} of {total_pages}")
            self.btn_ana_prev.config(state="normal" if self.ana_page > 1 else "disabled")
            self.btn_ana_next.config(state="normal" if self.ana_page < total_pages else "disabled")

            # Update Cards
            filtered_daily = [d for d in daily if start <= d['date'] <= end]
            range_sale = sum(d['sale'] for d in filtered_daily)
            range_gross = sum(d['gross_profit'] for d in filtered_daily)
            
            # Fetch total expenses for the range directly from DB
            # This ensures expenses are counted even on days with 0 sales
            range_exp = get_total_expenses(start, end)
            range_net = range_gross - range_exp
            
            self.ana_cards['sale_today'].config(text=f"Rs {range_sale:,.2f}")
            self.ana_cards['profit_today'].config(text=f"Rs {range_gross:,.2f}")
            self.ana_cards['expense_range'].config(text=f"Rs {range_exp:,.2f}")
            self.ana_cards['net_profit'].config(text=f"Rs {range_net:,.2f}")

            # Update Invoice Log
            for i in self.ana_inv_tree.get_children(): self.ana_inv_tree.delete(i)
            for r in invoices:
                self.ana_inv_tree.insert("", "end", values=(
                    r['invoice_no'], r['customer_name'], r['date'], 
                    f"Rs {r['sale']:,.2f}", f"Rs {r['profit']:,.2f}"
                ))

            # Update Day-wise Summary
            for i in self.ana_tree.get_children(): self.ana_tree.delete(i)
            display_daily = filtered_daily if filtered_daily else daily
            for r in reversed(display_daily):
                margin = (r['profit'] / r['sale'] * 100) if r['sale'] > 0 else 0
                self.ana_tree.insert("", "end", values=(
                    r['date'], 
                    f"Rs {r['sale']:,.2f}", 
                    f"Rs {r['gross_profit']:,.2f}", 
                    f"Rs {r['expenses']:,.2f}", 
                    f"Rs {r['profit']:,.2f}", 
                    f"{margin:.1f}%"
                ))

            # Draw Graphs
            self.update_idletasks()
            self._draw_bar_chart(self.canvas_daily, daily)
            # (Monthly chart removed)
        except Exception as e:
            print(f"Analytics Error: {e}")

    def _draw_chart_axes(self, canvas, w, h, max_val, padding):
        chart_h = h - (padding * 2)
        # Grid lines (5 levels)
        for i in range(6):
            y = h - padding - (i * chart_h / 5)
            val = (max_val / 5) * i
            canvas.create_line(padding, y, w - padding, y, fill="#2A2F3D", dash=(2, 2))
            canvas.create_text(padding - 5, y, text=f"{val/1000:.0f}k" if val >= 1000 else f"{val:.0f}", fill=COLORS["text_secondary"], font=("Segoe UI", 7), anchor="e")

    def _draw_bar_chart(self, canvas, data, is_monthly=False):
        if not canvas: return
        canvas.delete("all")
        
        # Check if this is a large/zoomed canvas
        is_large = canvas.winfo_height() > 300
        
        w = canvas.winfo_width()
        h = canvas.winfo_height()
        if w < 100: w = 400 
        if h < 100: h = 220

        if not data: return
        # Focus on PROFIT only as requested
        max_val = max((d['profit'] for d in data), default=1)
        if max_val == 0: max_val = 1
        
        padding_l = 60 if is_large else 45 
        padding_r = 20
        padding_tb = 50 if is_large else 30
        
        chart_w = w - padding_l - padding_r
        chart_h = h - (padding_tb * 2)

        # Draw Axes
        self._draw_chart_axes(canvas, w, h, max_val, padding_tb)
        
        # Legend (Profit Only)
        canvas.create_rectangle(w-40, 5, w-30, 15, fill="#00E676", outline="")
        canvas.create_text(w-25, 10, text="Gross Profit", fill=COLORS["text_secondary"], font=("Segoe UI", 7), anchor="w")
        
        bar_w = min(50, chart_w / len(data)) # Cap bar width to avoid 'too wider' look
        gap = (chart_w - (bar_w * len(data))) / 2 # Center if bars are narrow
        
        for i, d in enumerate(data):
            # Profit bar only
            prof_h = (d['profit'] / max_val) * chart_h
            x1 = padding_l + gap + (i * bar_w) + 4
            x2 = x1 + bar_w - 8
            
            y_base = h - padding_tb
            py1 = y_base - prof_h
            
            tag = f"bar_{i}"
            # Draw a single solid Profit bar
            canvas.create_rectangle(x1, py1, x2, y_base, fill="#00E676", outline="", tags=(tag, "bar"))

            # Top label for Profit
            if d['profit'] == max_val or (i % 2 == 0 or len(data) < 10):
                 # Show full amount if possible, or k if large
                 txt_val = f"Rs {d['profit']:,.0f}" if d['profit'] < 10000 else f"{d['profit'] / 1000:.1f}k"
                 canvas.create_text((x1+x2)/2, py1 - 10, text=txt_val, fill="white", font=("Segoe UI", 8, "bold"))

            # X label (Day or Month)
            x_txt = d['month'] if is_monthly else d['date'][-2:]
            if i % 2 == 0 or i == len(data)-1:
                canvas.create_text((x1+x2)/2, h - 15, text=x_txt, fill=COLORS["text_secondary"], font=("Segoe UI", 7))

        # Tooltip Logic (Simplified)
        def _on_hover(event):
            canvas.delete("tooltip")
            item = canvas.find_closest(event.x, event.y)
            tags = canvas.gettags(item)
            for t in tags:
                if t.startswith("bar_"):
                    idx = int(t.split("_")[1])
                    d = data[idx]
                    date_val = d.get('date') or d.get('month', 'N/A')
                    txt = f"{date_val}\nProfit: Rs {d['profit']:,.0f}"
                    # Draw background
                    tw = 100; th = 45
                    tx = event.x + 10; ty = event.y - 50
                    if tx + tw > w: tx -= tw + 20
                    canvas.create_rectangle(tx, ty, tx+tw, ty+th, fill="#1C212E", outline=COLORS["accent"], tags="tooltip")
                    canvas.create_text(tx+5, ty+5, text=txt, fill="white", font=("Segoe UI", 7 if not is_large else 9), anchor="nw", tags="tooltip")
                    break

        canvas.bind("<Motion>", _on_hover)

    def _zoom_graph(self, type):
        """Open Daily or Monthly Analytics in a larger window."""
        top = tk.Toplevel(self)
        top.title(f"{'DAILY' if type=='daily' else 'MONTHLY PROFIT'} REPORT - FULL VIEW")
        top.geometry("900x650") # Reduced width as requested
        top.configure(bg=COLORS["bg_primary"])
        
        header = tk.Frame(top, bg=COLORS["bg_primary"], padx=30, pady=20)
        header.pack(fill="x")
        title = "DETAILED DAILY PERFORMANCE" if type=="daily" else "DETAILED MONTHLY PROFIT TRENDS"
        tk.Label(header, text=title, font=("Segoe UI", 18, "bold"), bg=COLORS["bg_primary"], fg="white").pack(side="left")
        tk.Button(header, text="CLOSE WINDOW", bg="#2A2F3D", fg="white", font=("Segoe UI", 9, "bold"), padx=20, relief="flat", command=top.destroy).pack(side="right")
        
        c_frame = tk.Frame(top, bg=COLORS["bg_secondary"], padx=20, pady=20, highlightthickness=1, highlightbackground="#2A2F3D")
        c_frame.pack(fill="both", expand=True, padx=30, pady=(0, 30))
        
        canvas = tk.Canvas(c_frame, bg=COLORS["bg_secondary"], highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        
        top.update_idletasks()
        if type == "daily":
            daily = get_daily_sales_analytics(45)
            self._draw_bar_chart(canvas, daily)
        else:
            monthly = get_monthly_sales_analytics(12)
            # Use bar chart for monthly as well
            self._draw_bar_chart(canvas, monthly, is_monthly=True)

    def _draw_line_chart(self, canvas, data):
        if not canvas: return
        canvas.delete("all")
        w = canvas.winfo_width()
        h = canvas.winfo_height()
        if w < 100: w = 400
        if h < 100: h = 220

        if not data: return
        # Focus on PROFIT as requested
        max_val = max((d['profit'] for d in data), default=1)
        if max_val == 0: max_val = 1
        
        padding_l = 45
        padding_tb = 50
        chart_w = w - padding_l - 40
        chart_h = h - (padding_tb * 2)

        self._draw_chart_axes(canvas, w, h, max_val, padding_tb)
        
        # Legend
        canvas.create_rectangle(w-100, 10, w-90, 20, fill="#00E676", outline="")
        canvas.create_text(w-85, 15, text="Monthly Profit", fill="#00E676", font=("Segoe UI", 8, "bold"), anchor="w")

        step_w = chart_w / (len(data) - 1) if len(data) > 1 else chart_w
        
        points = []
        for i, d in enumerate(data):
            val_h = (d['profit'] / max_val) * chart_h
            px = padding_l + (i * step_w)
            py = h - padding_tb - val_h
            points.extend([px, py])
            
            # Data point circle
            canvas.create_oval(px-4, py-4, px+4, py+4, fill="#00E676", outline="white", width=1)
            
            # Label
            canvas.create_text(px, py - 15, text=f"{d['profit']/1000:.1f}k", fill="white", font=("Segoe UI", 7))

            # Month Label
            canvas.create_text(px, h - 15, text=d['month'], fill=COLORS["text_secondary"], font=("Segoe UI", 7))

        if len(points) >= 4:
            canvas.create_line(points, fill="#00E676", width=3, smooth=True)
            area = points + [points[-2], h-padding_tb, points[0], h-padding_tb]
            try:
                # Green gradient area (simulated)
                canvas.create_polygon(area, fill="#1B3A2B", outline="")
            except: 
                canvas.create_polygon(area, fill="#1C212E", outline="")

        # Simple Tooltip
        def _on_move(event):
            canvas.delete("tooltip")
            # Find closest x point
            closest_idx = round((event.x - padding_l) / step_w)
            if 0 <= closest_idx < len(data):
                d = data[closest_idx]
                px = padding_l + (closest_idx * step_w)
                py = h - padding_tb - (d['profit'] / max_val) * chart_h
                
                txt = f"{d['month']}\nProfit: Rs {d['profit']:,.0f}"
                canvas.create_rectangle(event.x+10, event.y-40, event.x+110, event.y, fill="#1C212E", outline="#00E676", tags="tooltip")
                canvas.create_text(event.x+15, event.y-35, text=txt, fill="white", font=("Segoe UI", 8), anchor="nw", tags="tooltip")
                canvas.create_line(px, 0, px, h, fill="#3A404F", dash=(2,2), tags="tooltip")

        canvas.bind("<Motion>", _on_move)

    def _show_stock_report(self):
        self._show_frame("stock_report")
        self._load_stock_report()

    def _build_stock_report_ui(self, parent):
        P_BG = COLORS["bg_primary"]
        P_CARD = COLORS["bg_card"]
        P_ACCENT = COLORS["accent"]
        P_TEXT = COLORS["text_primary"]
        P_DIM = COLORS["text_secondary"]
        
        self.sr_current_page = 1
        self.sr_page_size = 50

        # --- Top Header ---
        header = tk.Frame(parent, bg=P_BG, padx=30, pady=20)
        header.pack(fill="x")

        title_frame = tk.Frame(header, bg=P_BG)
        title_frame.pack(side="left")
        tk.Label(title_frame, text="STOCK VALUATION REPORT", font=("Segoe UI", 18, "bold"), bg=P_BG, fg=P_TEXT).pack(anchor="w")
        tk.Label(title_frame, text="Shows active stock value based on purchase cost", font=("Segoe UI", 10), bg=P_BG, fg=P_DIM).pack(anchor="w", pady=(2,0))

        # Grand Total Container
        total_frame = tk.Frame(header, bg=P_CARD, padx=20, pady=10, highlightthickness=1, highlightbackground="#2A2F3D")
        total_frame.pack(side="right")
        tk.Label(total_frame, text="GRAND TOTAL STOCK VALUE", font=("Segoe UI", 8, "bold"), bg=P_CARD, fg=P_DIM).pack(anchor="e")
        self.lbl_stock_grand_total = tk.Label(total_frame, text="Rs 0", font=("Segoe UI", 24, "bold"), bg=P_CARD, fg="#00E676")
        self.lbl_stock_grand_total.pack(anchor="e")

        # --- Controls Bar ---
        ctrl_bar = tk.Frame(parent, bg=P_BG, padx=30)
        ctrl_bar.pack(fill="x", pady=(0, 10))

        tk.Label(ctrl_bar, text="Search Product:", font=FONTS["body"], bg=P_BG, fg=P_DIM).pack(side="left", padx=(0, 10))
        self.stock_report_search_var = tk.StringVar()
        search_ent = tk.Entry(ctrl_bar, textvariable=self.stock_report_search_var, font=FONTS["body"], bg=P_CARD, fg=P_TEXT, insertbackground="white", relief="flat", width=30)
        search_ent.pack(side="left", ipady=4, padx=(0, 15))
        
        # Reset page on search
        def _on_search(*args):
            self.sr_current_page = 1
            if hasattr(self, '_sr_timer'): self.after_cancel(self._sr_timer)
            self._sr_timer = self.after(300, self._load_stock_report)
        self.stock_report_search_var.trace_add("write", _on_search)

        tk.Button(ctrl_bar, text="Refresh", font=FONTS["small"], bg="#2A2F3D", fg="white", relief="flat", padx=15, pady=4, cursor="hand2", command=self._load_stock_report).pack(side="left")
        tk.Button(ctrl_bar, text="📄 VALUATION PDF", font=FONTS["small"], bg="#28A745", fg="white", relief="flat", padx=15, pady=4, cursor="hand2", command=lambda: self._export_stock_pdf_action(valuation=True)).pack(side="left", padx=5)
        tk.Button(ctrl_bar, text="📄 QTY ONLY PDF", font=FONTS["small"], bg="#4A90E2", fg="white", relief="flat", padx=15, pady=4, cursor="hand2", command=lambda: self._export_stock_pdf_action(valuation=False)).pack(side="left", padx=5)

        # --- Data Table ---
        t_frame = tk.Frame(parent, bg=P_BG, padx=30, pady=10)
        t_frame.pack(fill="both", expand=True)

        self.sr_tree = ttk.Treeview(t_frame, columns=("id", "code", "name", "qty", "cost", "total"), show="headings", style="Modern.Treeview")
        self.sr_tree.heading("id", text="ID")
        self.sr_tree.heading("code", text="CODE")
        self.sr_tree.heading("name", text="PRODUCT NAME")
        self.sr_tree.heading("qty", text="STOCK QTY")
        self.sr_tree.heading("cost", text="COST PRICE")
        self.sr_tree.heading("total", text="TOTAL AMOUNT")

        self.sr_tree.column("id", width=60, anchor="center")
        self.sr_tree.column("code", width=100, anchor="center")
        self.sr_tree.column("name", width=350, anchor="w")
        self.sr_tree.column("qty", width=120, anchor="center")
        self.sr_tree.column("cost", width=150, anchor="e")
        self.sr_tree.column("total", width=150, anchor="e")

        sb = ttk.Scrollbar(t_frame, orient="vertical", command=self.sr_tree.yview)
        self.sr_tree.configure(yscrollcommand=sb.set)
        self.sr_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        
        # --- Pagination Bar ---
        self.sr_nav_frame = tk.Frame(parent, bg=P_BG, pady=15)
        self.sr_nav_frame.pack(fill="x")
        
        self.sr_btn_prev = tk.Button(self.sr_nav_frame, text="◀ PREVIOUS", font=FONTS["small"], bg=P_CARD, fg=P_TEXT, relief="flat", padx=15, pady=5, command=self._sr_prev_page)
        self.sr_btn_prev.pack(side="left", padx=(30, 10))
        
        self.lbl_sr_page_info = tk.Label(self.sr_nav_frame, text="Page 1 of 1", font=FONTS["body"], bg=P_BG, fg=P_DIM)
        self.lbl_sr_page_info.pack(side="left", padx=10)
        
        self.sr_btn_next = tk.Button(self.sr_nav_frame, text="NEXT ▶", font=FONTS["small"], bg=P_CARD, fg=P_TEXT, relief="flat", padx=15, pady=5, command=self._sr_next_page)
        self.sr_btn_next.pack(side="left", padx=10)
        
        tk.Label(self.sr_nav_frame, text="|  Total matching items found in stock:", font=FONTS["small"], bg=P_BG, fg=P_DIM).pack(side="left", padx=(20, 10))
        self.lbl_sr_total_count = tk.Label(self.sr_nav_frame, text="0", font=("Segoe UI", 10, "bold"), bg=P_BG, fg=P_ACCENT)
        self.lbl_sr_total_count.pack(side="left")

    def _load_stock_report(self):
        try:
            orig = get_db_mode()
            set_db_mode('invoice')
            
            search_term = self.stock_report_search_var.get().strip().upper()
            
            query_base = """
                FROM invoice_products p
                JOIN invoice_stock s ON p.id = s.product_id
                WHERE s.qty != 0
            """
            params = []
            if search_term:
                query_base += " AND (UPPER(p.name) LIKE ? OR UPPER(p.code) LIKE ? OR CAST(p.id AS TEXT) LIKE ?)"
                like_term = f"%{search_term}%"
                params.extend([like_term, like_term, like_term])
            
            # 1. Get Total Count for Pagination
            count_res = fetch_one("SELECT COUNT(*) as total_count " + query_base, params)
            total_items = count_res['total_count'] if count_res else 0
            self.sr_total_pages = max(1, (total_items + self.sr_page_size - 1) // self.sr_page_size)
            
            # Cap current page
            if self.sr_current_page > self.sr_total_pages: self.sr_current_page = self.sr_total_pages
            if self.sr_current_page < 1: self.sr_current_page = 1
            
            # 2. Get Paginated Data
            offset = (self.sr_current_page - 1) * self.sr_page_size
            query = "SELECT p.id, p.code, p.name, p.cost_price, s.qty " + query_base + " ORDER BY p.name ASC LIMIT ? OFFSET ?"
            paginated_params = params + [self.sr_page_size, offset]
            
            rows = fetch_all(query, paginated_params)
            set_db_mode(orig)
            
            # Note: For PDF export, we might need ALL data. 
            # We'll fetch it on-demand in the export action to keep this UI call fast.
            
            # Update Nav UI
            self.lbl_sr_page_info.config(text=f"Page {self.sr_current_page} of {self.sr_total_pages}")
            self.lbl_sr_total_count.config(text=str(total_items))
            self.sr_btn_prev.config(state="normal" if self.sr_current_page > 1 else "disabled")
            self.sr_btn_next.config(state="normal" if self.sr_current_page < self.sr_total_pages else "disabled")
            
            # Clear existing view
            for item in self.sr_tree.get_children():
                self.sr_tree.delete(item)
                
            grand_total = 0.0
            
            for r in rows:
                qty = float(r['qty'] or 0)
                cost = float(r['cost_price'] or 0)
                total_val = qty * cost
                grand_total += total_val
                
                # Format
                cost_str = f"{cost:,.2f}"
                total_str = f"{total_val:,.2f}"
                qty_str = f"{qty:g}"  # remove trailing zeros
                
                # Tag minus stock visually
                tags = ()
                if qty < 0: tags = ('minus',)

                self.sr_tree.insert("", "end", values=(
                    r['id'],
                    r['code'] or "",
                    r['name'],
                    qty_str,
                    cost_str,
                    total_str
                ), tags=tags)
                
            self.sr_tree.tag_configure('minus', foreground='#EF4444')
            
            # Update Grand Total
            color = "#00E676" if grand_total >= 0 else "#EF4444"
            self.lbl_stock_grand_total.config(text=f"Rs {grand_total:,.2f}", fg=color)
            
        except Exception as e:
            print("Error loading stock report:", e)

    def _sr_next_page(self):
        if self.sr_current_page < self.sr_total_pages:
            self.sr_current_page += 1
            self._load_stock_report()
            
    def _sr_prev_page(self):
        if self.sr_current_page > 1:
            self.sr_current_page -= 1
            self._load_stock_report()

    def _export_stock_pdf_action(self, valuation=True):
        # We need ALL filtered data for the PDF, not just the current page
        try:
            orig = get_db_mode()
            set_db_mode('invoice')
            
            search_term = self.stock_report_search_var.get().strip().upper()
            query = """
                SELECT p.id, p.code, p.name, p.cost_price, s.qty
                FROM invoice_products p
                JOIN invoice_stock s ON p.id = s.product_id
                WHERE s.qty != 0
            """
            params = []
            if search_term:
                query += " AND (UPPER(p.name) LIKE ? OR UPPER(p.code) LIKE ? OR CAST(p.id AS TEXT) LIKE ?)"
                like_term = f"%{search_term}%"
                params.extend([like_term, like_term, like_term])
            
            query += " ORDER BY p.name ASC"
            full_data = fetch_all(query, params)
            set_db_mode(orig)
            
            if not full_data:
                messagebox.showwarning("Empty", "No data to export.")
                return
                
            from tkinter import filedialog
            from utils.pdf_export import export_stock_report_pdf
            from datetime import date
            
            today = date.today().strftime("%Y-%m-%d")
            suffix = "Valuation" if valuation else "QtyOnly"
            fp = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"Stock_{suffix}_{today}.pdf")
            if fp:
                export_stock_report_pdf(today, full_data, fp, valuation=valuation)
                messagebox.showinfo("Success", f"Full Stock {suffix} PDF exported successfully!")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export PDF: {e}")
            set_db_mode(orig)


    def _show_expenses(self):
        self._show_frame("expenses")
        self._refresh_expenses()

    def _build_expenses_ui(self, parent):
        self.exp_amount_var = tk.StringVar()
        self.exp_cat_var = tk.StringVar()
        self.exp_desc_var = tk.StringVar()
        self.exp_date_var = tk.StringVar(value=datetime.date.today().strftime("%Y-%m-%d"))

        # Main Layout
        left_p = tk.Frame(parent, bg=COLORS["bg_primary"], padx=30, pady=30)
        left_p.pack(side="left", fill="both", expand=True)

        tk.Label(left_p, text="EXPENSE MANAGEMENT", font=("Segoe UI", 18, "bold"), bg=COLORS["bg_primary"], fg="white").pack(anchor="w", pady=(0, 20))

        # Filter Section
        filter_f = tk.Frame(left_p, bg=COLORS["bg_primary"])
        filter_f.pack(fill="x", pady=(0, 10))
        
        tk.Label(filter_f, text="SELECT MONTH:", font=("Segoe UI", 9, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]).pack(side="left", padx=(0, 10))
        
        self.exp_month_var = tk.StringVar()
        self.exp_month_cb = ttk.Combobox(filter_f, textvariable=self.exp_month_var, state="readonly", width=20)
        self.exp_month_cb.pack(side="left", padx=5)
        self.exp_month_cb.bind("<<ComboboxSelected>>", lambda e: self._refresh_expenses())

        # Populate months
        self._update_expense_month_list()
        # Default to current month (first in list usually)
        if self.exp_month_cb['values']:
            self.exp_month_cb.current(0)

        # Form Section
        form_f = tk.Frame(left_p, bg=COLORS["bg_secondary"], padx=20, pady=20, highlightthickness=1, highlightbackground="#2A2F3D")
        form_f.pack(fill="x", pady=(0, 30))

        # Date & Category Row
        r1 = tk.Frame(form_f, bg=COLORS["bg_secondary"])
        r1.pack(fill="x", pady=5)
        
        tk.Label(r1, text="Date:", font=("Segoe UI", 9), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).grid(row=0, column=0, sticky="w")
        tk.Entry(r1, textvariable=self.exp_date_var, font=("Segoe UI", 10), bg="#1C212E", fg="white", relief="flat", width=15).grid(row=1, column=0, padx=(0, 15), pady=5)

        tk.Label(r1, text="Category:", font=("Segoe UI", 9), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).grid(row=0, column=1, sticky="w")
        self.exp_cat_ac = AutocompleteEntry(r1, values=get_expense_categories(), width=25)
        self.exp_cat_ac.grid(row=1, column=1, pady=5)
        self.exp_cat_var = self.exp_cat_ac.var

        # Amount & Description Row
        r2 = tk.Frame(form_f, bg=COLORS["bg_secondary"])
        r2.pack(fill="x", pady=5)

        tk.Label(r2, text="Amount (Rs):", font=("Segoe UI", 9), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).grid(row=0, column=0, sticky="w")
        self.exp_amt_ent = tk.Entry(r2, textvariable=self.exp_amount_var, font=("Segoe UI", 12, "bold"), bg="#1C212E", fg="#FF5252", relief="flat", width=15)
        self.exp_amt_ent.grid(row=1, column=0, padx=(0, 15), pady=5)

        tk.Label(r2, text="Description / Comment:", font=("Segoe UI", 9), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).grid(row=0, column=1, sticky="w")
        self.exp_desc_ent = tk.Entry(r2, textvariable=self.exp_desc_var, font=("Segoe UI", 10), bg="#1C212E", fg="white", relief="flat", width=40)
        self.exp_desc_ent.grid(row=1, column=1, pady=5)

        # Keyboard Navigation Bindings
        def _to_cat(e): self.exp_cat_ac.entry.focus_set(); return "break"
        def _to_amt(e): self.exp_amt_ent.focus_set(); return "break"
        def _to_desc(e): self.exp_desc_ent.focus_set(); return "break"
        
        # We bind to the widgets themselves to avoid conflicts with global shortcuts
        # but also to the vars if needed.
        # For AutocompleteEntry, we use its built-in return handling
        
        self.exp_cat_ac.entry.bind("<Return>", _to_amt)
        self.exp_amt_ent.bind("<Return>", _to_desc)
        self.exp_desc_ent.bind("<Return>", lambda e: _save_exp())

        def _save_exp():
            try:
                amt_str = self.exp_amount_var.get().replace(",","").strip()
                if not amt_str:
                    messagebox.showwarning("Incomplete", "Please enter an amount.")
                    return
                amt = float(amt_str)
                cat = self.exp_cat_var.get().strip()
                desc = self.exp_desc_var.get().strip()
                date_s = self.exp_date_var.get().strip()
                
                if amt <= 0 or not cat:
                    messagebox.showwarning("Incomplete", "Please enter a valid amount and category.")
                    return
                
                # Call backend
                res = add_expense(amt, cat, desc, date_s)
                
                if res:
                    # Reset Form
                    self.exp_amount_var.set("")
                    self.exp_desc_var.set("")
                    self.exp_cat_var.set("")
                    self._refresh_expenses()
                    messagebox.showinfo("Success", "Expense saved successfully!")
                    self.exp_cat_ac.entry.focus_set()
                else:
                    messagebox.showerror("Error", "Failed to save to database.")
                    
            except ValueError:
                messagebox.showerror("Error", "Invalid amount. Please enter a number.")
            except Exception as e:
                messagebox.showerror("Database Error", f"An unexpected error occurred: {e}")

        # Save Button Container
        btn_f = tk.Frame(form_f, bg=COLORS["bg_secondary"])
        btn_f.pack(fill="x", pady=10)
        
        tk.Button(btn_f, text="💾 SAVE EXPENSE (Enter)", bg="#28A745", fg="white", font=("Segoe UI", 10, "bold"), padx=40, pady=10, relief="flat", command=_save_exp, cursor="hand2").pack(side="right")
        
        tk.Button(btn_f, text="Clear", bg="#3A404F", fg="white", font=("Segoe UI", 9), padx=20, pady=8, relief="flat", command=lambda: [self.exp_amount_var.set(""), self.exp_desc_var.set(""), self.exp_cat_var.set("")], cursor="hand2").pack(side="right", padx=15)

        tk.Button(btn_f, text="🖨️ Print Report (PDF)", bg="#4A90E2", fg="white", font=("Segoe UI", 9, "bold"), padx=20, pady=8, relief="flat", command=self._export_expenses_pdf, cursor="hand2").pack(side="left")

        # Expense Table
        table_f = tk.Frame(left_p, bg=COLORS["bg_primary"])
        table_f.pack(fill="both", expand=True)
        
        self.exp_tree = ttk.Treeview(table_f, columns=("date", "cat", "desc", "amt"), show="headings", style="Modern.Treeview")
        self.exp_tree.heading("date", text="DATE")
        self.exp_tree.heading("cat", text="CATEGORY")
        self.exp_tree.heading("desc", text="DESCRIPTION")
        self.exp_tree.heading("amt", text="AMOUNT")
        
        self.exp_tree.column("date", width=120, anchor="center")
        self.exp_tree.column("cat", width=150, anchor="w")
        self.exp_tree.column("desc", width=300, anchor="w")
        self.exp_tree.column("amt", width=120, anchor="e")
        self.exp_tree.pack(side="left", fill="both", expand=True)

        sb = ttk.Scrollbar(table_f, orient="vertical", command=self.exp_tree.yview)
        self.exp_tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")

        # Context Menu for Delete
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Delete Expense", command=self._delete_selected_expense)
        self.exp_tree.bind("<Button-3>", lambda e: menu.post(e.x_root, e.y_root))

    def _update_expense_month_list(self):
        # Format YYYY-MM to "Month Name YYYY"
        raw_months = get_expense_months()
        display_names = []
        for rm in raw_months:
            try:
                dt = datetime.datetime.strptime(rm, "%Y-%m")
                display_names.append(dt.strftime("%B %Y"))
            except:
                display_names.append(rm)
        self.exp_month_cb['values'] = display_names

    def _refresh_expenses(self):
        for i in self.exp_tree.get_children(): self.exp_tree.delete(i)
        
        sel_month_name = self.exp_month_var.get()
        start, end = None, None
        
        if sel_month_name:
            try:
                dt = datetime.datetime.strptime(sel_month_name, "%B %Y")
                start = dt.replace(day=1).strftime("%Y-%m-%d")
                # Last day of month
                if dt.month == 12:
                    next_month = dt.replace(year=dt.year+1, month=1, day=1)
                else:
                    next_month = dt.replace(month=dt.month+1, day=1)
                end = (next_month - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
            except:
                pass
            
        data = get_expenses(start_date=start, end_date=end)
        for r in data:
            self.exp_tree.insert("", "end", iid=str(r['id']), values=(r['date'], r['category'], r['description'], f"Rs {r['amount']:,.2f}"))
        
        # Update categories
        cats = get_expense_categories()
        self.exp_cat_ac.update_values(cats)

    def _delete_selected_expense(self):
        sel = self.exp_tree.selection()
        if not sel: return
        if messagebox.askyesno("Confirm", "Delete this expense record?"):
            delete_expense(sel[0])
            self._refresh_expenses()

    def _export_expenses_pdf(self):
        try:
            # Get current filtered data from the tree
            rows = []
            for item in self.exp_tree.get_children():
                v = self.exp_tree.item(item)['values']
                # Values: Date, Cat, Desc, Amount(Str)
                amt = float(str(v[3]).replace("Rs ","").replace(",",""))
                rows.append({'date': v[0], 'category': v[1], 'description': v[2], 'amount': amt})
                
            if not rows:
                messagebox.showwarning("Empty", "No expenses found in current view to export.")
                return
            
            period_label = self.exp_month_var.get() or str(datetime.date.today().strftime("%B %Y"))
            
            # Use filedialog to save
            from tkinter import filedialog
            fpath = filedialog.asksaveasfilename(
                defaultextension=".pdf",
                filetypes=[("PDF files", "*.pdf")],
                initialfile=f"Expense_Report_{period_label.replace(' ', '_')}_{datetime.date.today()}.pdf"
            )
            if not fpath: return
            
            # Sort by date for the PDF report
            sorted_data = sorted(rows, key=lambda x: x['date'])
            start = sorted_data[0]['date']
            end = sorted_data[-1]['date']
            
            export_expenses_pdf(sorted_data, start, end, fpath)
            
            if messagebox.askyesno("Success", "Expense report exported successfully!\nDo you want to open it?"):
                os.startfile(fpath)
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export PDF: {e}")

if __name__ == "__main__":
    app = InvoiceWindow()
    app.mainloop()
