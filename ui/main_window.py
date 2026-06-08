# ui/main_window.py
import tkinter as tk
from tkinter import messagebox
from config import COLORS, FONTS, APP_NAME, WINDOW_WIDTH, WINDOW_HEIGHT
from ui.customer_list import CustomerList
from ui.credit_book import CreditBook
from ui.add_bill import AddBill
from ui.receive_voucher import ReceiveVoucher
from ui.statement_view import StatementView
from ui.history_view import HistoryView


from db.database import set_db_mode

class MainWindow(tk.Tk):

    def __init__(self, mode='credit'):
        super().__init__()
        self.mode = mode
        set_db_mode(mode)
        
        title_suffix = "Debit Book (Vendors)" if mode == 'debit' else "Credit Book (Customers)"
        self.title(f"{APP_NAME} - {title_suffix}")
        self.configure(bg=COLORS["bg_primary"])
        self.resizable(True, True)
        self.minsize(900, 580)
        try:
            self.state('zoomed') # Maximize on Windows
        except:
            pass
        self._build_layout()
        self._bind_global_shortcuts()
        
        # Start at the relevant view
        if self.mode == 'debit':
            self._show_credit_book() # Shows Vendor debit book
        else:
            self._show_credit_book()

    def _bind_global_shortcuts(self):
        # Global Shortcut: Ctrl + C for Add Customer
        self.bind_all("<Control-c>", self._trigger_add_customer)
        self.bind_all("<Control-C>", self._trigger_add_customer)
        
        # Tab Shortcuts: Ctrl + 1 to 6
        self.bind_all("<Control-Key-1>", lambda e: self._show_customers())
        self.bind_all("<Control-Key-2>", lambda e: self._show_credit_book())
        self.bind_all("<Control-Key-3>", lambda e: self._show_add_bill())
        self.bind_all("<Control-Key-4>", lambda e: self._show_receive())
        self.bind_all("<Control-Key-5>", lambda e: self._show_statements())
        self.bind_all("<Control-Key-6>", lambda e: self._show_history())
        self.bind_all("<Control-Key-7>", lambda e: self._go_back_to_dashboard())

    def _trigger_add_customer(self, event=None):
        """Open the Add Customer popup from anywhere."""
        # Note: We need a callback to refresh the current view if it's CustomerList
        on_save_cb = None
        if hasattr(self, 'current_frame') and isinstance(self.current_frame, CustomerList):
            on_save_cb = self.current_frame.load_customers
        
        from ui.customer_form import CustomerForm
        CustomerForm(self, on_save=on_save_cb)

    def _build_layout(self):
        # Add menu
        menubar = tk.Menu(self)
        self.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Exit", command=self.quit)
        menubar.add_cascade(label="File", menu=file_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="About", command=lambda: messagebox.showinfo("About", "TradeBook\nMade by Wasik Rehman\n+92 3325909293"))
        menubar.add_cascade(label="Help", menu=help_menu)

        self.sidebar = tk.Frame(self, bg=COLORS["bg_secondary"], width=200)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        tk.Label(
            self.sidebar,
            text=APP_NAME,
            font=FONTS["heading"],
            bg=COLORS["bg_secondary"],
            fg=COLORS["text_primary"],
            pady=20
        ).pack(fill="x", padx=16)

        tk.Frame(self.sidebar, bg=COLORS["border"], height=1).pack(
            fill="x", padx=16, pady=(0, 8)
        )

        # Back to Dashboard Button
        tk.Button(
            self.sidebar,
            text="← Back to Dashboard",
            font=FONTS["body"],
            bg=COLORS["bg_secondary"],
            fg=COLORS["accent_light"],
            activebackground=COLORS["bg_card"],
            activeforeground=COLORS["accent"],
            relief="flat",
            anchor="w",
            padx=20, pady=10,
            cursor="hand2",
            command=self._go_back_to_dashboard
        ).pack(fill="x", pady=(0, 8))

        if self.mode == 'debit':
            nav_items = [
                ("Vendors (Ctrl+1)",    self._show_customers, "Vendors"),
                ("Debit Book (Ctrl+2)",  self._show_credit_book, "Debit Book"),
                ("Add Pur. Bill (Ctrl+3)", self._show_add_bill, "Add Pur. Bill"),
                ("Payment (Ctrl+4)",    self._show_receive, "Payment"),
                ("Statements (Ctrl+5)", self._show_statements, "Statements"),
                ("History (Ctrl+6)",    self._show_history,    "History"),
                ("Exit (Ctrl+7)",       self._go_back_to_dashboard, "Exit"),
            ]
        else:
            nav_items = [
                ("Customers (Ctrl+1)",  self._show_customers, "Customers"),
                ("Credit Book (Ctrl+2)",self._show_credit_book, "Credit Book"),
                ("Add Bill (Ctrl+3)",   self._show_add_bill, "Add Bill"),
                ("Receive (Ctrl+4)",    self._show_receive, "Receive"),
                ("Statements (Ctrl+5)", self._show_statements, "Statements"),
                ("History (Ctrl+6)",    self._show_history,    "History"),
                ("Exit (Ctrl+7)",       self._go_back_to_dashboard, "Exit"),
            ]

        self.nav_buttons = {}
        for label, command, name in nav_items:
            btn = tk.Button(
                self.sidebar,
                text=label,
                font=FONTS["body"],
                bg=COLORS["bg_secondary"],
                fg=COLORS["text_secondary"],
                relief="flat",
                anchor="w",
                padx=20, pady=10,
                cursor="hand2",
                activebackground=COLORS["bg_card"],
                activeforeground=COLORS["text_primary"],
                command=command
            )
            btn.pack(fill="x")
            self.nav_buttons[name] = btn

        # Software info at the bottom
        app_info = "TradeBook\nMade by Wasik Rehman\n+92 3325909293"
        tk.Label(
            self.sidebar,
            text=app_info,
            font=FONTS["small"],
            bg=COLORS["bg_secondary"],
            fg=COLORS["text_secondary"],
            pady=20,
            justify="center"
        ).pack(side="bottom", fill="x", padx=16)

        self.content = tk.Frame(self, bg=COLORS["bg_primary"])
        self.content.pack(side="right", fill="both", expand=True)
        self.current_frame = None

    def _set_active_nav(self, label):
        for name, btn in self.nav_buttons.items():
            if name == label:
                btn.config(bg=COLORS["bg_card"],    fg=COLORS["text_primary"])
            else:
                btn.config(bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"])

    def _switch_frame(self, FrameClass, nav_label, **kwargs):
        if self.current_frame:
            self.current_frame.destroy()
        self.current_frame = FrameClass(self.content, **kwargs)
        self.current_frame.pack(fill="both", expand=True)
        self._set_active_nav(nav_label)
        
        # Auto-focus the first logical field
        if hasattr(self.current_frame, 'focus_first_field'):
            self.current_frame.focus_first_field()

    def _center_window(self, w, h):
        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x  = (sw - w) // 2
        y  = (sh - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

    def _go_back_to_dashboard(self):
        self.destroy()   # Close Main Window
        from ui.dashboard import DashboardWindow
        app = DashboardWindow()
        app.mainloop()

    def _show_customers(self):
        self._switch_frame(CustomerList, "Vendors" if self.mode == 'debit' else "Customers")

    def _show_credit_book(self):
        self._switch_frame(CreditBook, "Debit Book" if self.mode == 'debit' else "Credit Book")

    def _show_add_bill(self, edit_tx_id=None, customer_id=None):
        self._switch_frame(AddBill, "Add Pur. Bill" if self.mode == 'debit' else "Add Bill", edit_tx_id=edit_tx_id, customer_id=customer_id)

    def _show_receive(self, edit_tx_id=None, customer_id=None):
        self._switch_frame(ReceiveVoucher, "Payment" if self.mode == 'debit' else "Receive", edit_tx_id=edit_tx_id, customer_id=customer_id)

    def _show_statements(self):
        self._switch_frame(StatementView, "Statements")

    def _show_history(self):
        self._switch_frame(HistoryView, "History")

    def _placeholder(self, label):
        if self.current_frame:
            self.current_frame.destroy()
        self.current_frame = tk.Frame(self.content, bg=COLORS["bg_primary"])
        self.current_frame.pack(fill="both", expand=True)
        tk.Label(
            self.current_frame,
            text=f"{label} — coming soon",
            font=FONTS["title"],
            bg=COLORS["bg_primary"],
            fg=COLORS["text_secondary"]
        ).place(relx=0.5, rely=0.5, anchor="center")
        self._set_active_nav(label)