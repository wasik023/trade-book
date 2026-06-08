# ui/godown_manager.py
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from config import COLORS, FONTS
from modules.inventory import add_item, get_all_items, update_item, delete_item
from ui.autocomplete_entry import AutocompleteEntry
from db.database import execute, fetch_all, fetch_one, set_db_mode, get_db_mode
import datetime
import os

class GodownWindow(tk.Tk):
    def __init__(self, standalone=True):
        super().__init__()
        self.standalone = standalone
        self.title("Godown Manager")
        self.configure(bg=COLORS["bg_primary"])
        set_db_mode('inventory')
        try: self.state('zoomed')
        except: pass
        self._setup_interface()

    def _setup_interface(self):
        # ── Sidebar ──────────────────────────────────────────
        sidebar = tk.Frame(self, bg=COLORS["bg_secondary"], width=260)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        tk.Label(
            sidebar, text="GODOWN", font=("Segoe UI", 24, "bold"),
            bg=COLORS["bg_secondary"], fg=COLORS["accent"], pady=30
        ).pack()

        tk.Frame(sidebar, bg=COLORS["border"], height=1).pack(fill="x", padx=20, pady=(0, 20))

        nav_items = [
            ("📊 Stock Report",  self._show_report, "1"),
            ("📦 Manage Catalog", self._show_manage, "2"),
            ("📥 Stock Entry",   self._show_stock_in, "3"),
            ("📤 Stock Removal", self._show_stock_out, "4"),
            ("📜 Movement Log",  self._show_history, "5"),
        ]

        self.nav_btns = {}
        for text, cmd, key in nav_items:
            btn = tk.Button(
                sidebar, text=f"  {text} (Ctrl+{key})", 
                font=("Segoe UI", 10), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"],
                activebackground=COLORS["bg_card"], activeforeground=COLORS["accent"],
                relief="flat", anchor="w", padx=25, pady=12, cursor="hand2",
                command=cmd
            )
            btn.pack(fill="x")
            self.nav_btns[text.split()[-1].lower()] = btn
            self.bind(f"<Control-Key-{key}>", lambda e, c=cmd: c())

        # Exit Button
        exit_lbl = "← Dashboard" if self.standalone else "✕ Close"
        tk.Button(
            sidebar, text=f"  {exit_lbl} (Ctrl+6)", 
            font=("Segoe UI", 10, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["danger"],
            activebackground=COLORS["bg_card"], activeforeground=COLORS["danger"],
            relief="flat", anchor="w", padx=25, pady=12, cursor="hand2",
            command=self._back_to_dashboard
        ).pack(fill="x")
        self.bind("<Control-Key-6>", lambda e: self._back_to_dashboard())

        # ── Branding Section ──
        brand_frame = tk.Frame(sidebar, bg=COLORS["bg_secondary"], pady=20)
        brand_frame.pack(side="bottom", fill="x")
        tk.Label(brand_frame, text="TradeBook", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack()
        tk.Label(brand_frame, text="Made by Wasik Rehman", font=("Segoe UI", 8), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack()
        tk.Label(brand_frame, text="+92 3325909293", font=("Segoe UI", 8), bg=COLORS["bg_secondary"], fg=COLORS["accent"]).pack()

        self.main_content = tk.Frame(self, bg=COLORS["bg_primary"])
        self.main_content.pack(side="left", fill="both", expand=True)
        self.frames = {}
        self._init_frames()
        self._show_report()

    def _init_frames(self):
        self.menu = tk.Menu(self, tearoff=0)
        self.menu.add_command(label="Edit", command=self._edit_selected_item)
        self.menu.add_command(label="Delete", command=self._delete_selected_item)

        self.cart_menu = tk.Menu(self, tearoff=0)
        self.cart_menu.add_command(label="Remove Item", command=self._remove_from_cart)

        # Global Styling for Treeviews
        style = ttk.Style()
        style.configure("Report.Treeview", background=COLORS["bg_card"], foreground=COLORS["text_primary"], rowheight=35, font=("Segoe UI", 10), fieldbackground=COLORS["bg_card"], borderwidth=0)
        style.configure("Report.Treeview.Heading", background=COLORS["bg_secondary"], foreground=COLORS["text_secondary"], font=("Segoe UI", 9, "bold"), relief="flat")
        style.map("Report.Treeview", background=[('selected', COLORS["accent"])])

        for name in ["report", "manage", "stock_in", "stock_out", "history"]:
            self.frames[name] = tk.Frame(self.main_content, bg=COLORS["bg_primary"])
            if name == "report": self._build_report_ui(self.frames[name])
            elif name == "manage": self._build_manage_ui(self.frames[name])
            elif name == "stock_in": self._build_in_ui(self.frames[name])
            elif name == "stock_out": self._build_out_ui(self.frames[name])
            elif name == "history": self._build_combined_history_ui(self.frames[name])

    def _show_frame(self, name):
        for f in self.frames.values(): f.pack_forget()
        self.frames[name].pack(fill="both", expand=True)

    def _show_report(self): 
        self._show_frame("report"); self._refresh_report()
        if hasattr(self, 'report_search_entry'): self.report_search_entry.focus_set()
        
    def _show_manage(self): 
        self._show_frame("manage"); self._refresh_item_list(); self._refresh_manage_ac()
        if hasattr(self, 'manage_ac'): self.manage_ac.entry.focus_set()
        
    def _show_stock_in(self): 
        self._show_frame("stock_in"); self._refresh_in_ac()
        if hasattr(self, 'in_ac'): self.in_ac.entry.focus_set()
        
    def _show_stock_out(self): 
        self._show_frame("stock_out"); self._refresh_out_ac()
        if hasattr(self, 'out_ac'): self.out_ac.entry.focus_set()
    
    def _show_history(self):
        self._show_frame("history")
        if not hasattr(self, 'current_date'): self.current_date = datetime.date.today()
        if not hasattr(self, '_active_hist'): self._active_hist = "IN"
        self._update_filter_buttons()
        self._refresh_history()

    def _build_report_ui(self, parent):
        # ── Header ──────────────────────────────────────────
        header = tk.Frame(parent, bg=COLORS["bg_primary"], padx=30, pady=20)
        header.pack(fill="x")
        
        tk.Label(
            header, text="INVENTORY DASHBOARD", font=("Segoe UI", 20, "bold"),
            bg=COLORS["bg_primary"], fg=COLORS["text_primary"]
        ).pack(anchor="w")
        tk.Label(
            header, text="Manage your godown stock levels and product catalog", 
            font=("Segoe UI", 10), bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]
        ).pack(anchor="w")

        # ── Actions / Filters ──────────────────────────────────
        filter_bar = tk.Frame(parent, bg=COLORS["bg_primary"], padx=30)
        filter_bar.pack(fill="x", pady=(0, 20))

        search_container = tk.Frame(filter_bar, bg=COLORS["bg_card"], highlightthickness=1, highlightbackground=COLORS["border"])
        search_container.pack(side="left", fill="y")

        tk.Label(search_container, text=" 🔍 ", bg=COLORS["bg_card"], fg=COLORS["text_secondary"]).pack(side="left")
        
        self.report_search_var = tk.StringVar()
        self.report_search_var.trace_add("write", lambda *a: self._refresh_report())
        
        self.report_search_entry = tk.Entry(
            search_container, textvariable=self.report_search_var, 
            font=("Segoe UI", 11), bg=COLORS["bg_card"], fg=COLORS["text_primary"],
            insertbackground=COLORS["text_primary"], relief="flat", width=40
        )
        self.report_search_entry.pack(side="left", ipady=8, padx=(0, 10))

        tk.Button(
            filter_bar, text="📥 EXPORT PDF", font=("Segoe UI", 9, "bold"),
            bg=COLORS["accent"], fg=COLORS["bg_primary"],
            relief="flat", padx=20, pady=8, cursor="hand2",
            command=self._download_report_pdf
        ).pack(side="right")

        # ── Table Section ───────────────────────────────────
        table_container = tk.Frame(parent, bg=COLORS["bg_primary"], padx=30)
        table_container.pack(fill="both", expand=True)

        self.report_tree = ttk.Treeview(table_container, columns=("name", "p_ctn", "c", "total_p"), show="headings", style="Report.Treeview")
        
        headings = {
            "name": ("PRODUCT NAME", 400, "w"),
            "p_ctn": ("P/CTN", 120, "c"),
            "c": ("STOCK (CTN)", 150, "c"),
            "total_p": ("TOTAL PACKS", 150, "c")
        }
        for col, (text, width, anchor) in headings.items():
            self.report_tree.heading(col, text=text)
            self.report_tree.column(col, width=width, anchor=anchor)

        sb = ttk.Scrollbar(table_container, orient="vertical", command=self.report_tree.yview)
        self.report_tree.configure(yscrollcommand=sb.set)
        self.report_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        
        self.report_tree.bind("<Button-3>", lambda e: self._show_context_menu(e, self.report_tree))

        # ── Summary Dash (Bottom) ──────────────────────────
        footer = tk.Frame(parent, bg=COLORS["bg_primary"], padx=30, pady=20)
        footer.pack(fill="x", side="bottom")

        self.tile_total_items = self._add_stat_card(footer, "CATALOG ITEMS", COLORS["accent"])
        self.tile_total_cartons = self._add_stat_card(footer, "TOTAL STOCK", COLORS["success"])
        self.tile_low_stock = self._add_stat_card(footer, "LOW STOCK ALERTS", COLORS["danger"])

    def _add_stat_card(self, parent, label, color):
        card = tk.Frame(parent, bg=COLORS["bg_secondary"], padx=20, pady=10, highlightthickness=1, highlightbackground=COLORS["border"])
        card.pack(side="left", padx=(0, 15))
        
        tk.Label(card, text=label, font=("Segoe UI", 8, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(anchor="w")
        val_lbl = tk.Label(card, text="0", font=("Segoe UI", 16, "bold"), bg=COLORS["bg_secondary"], fg=color)
        val_lbl.pack(anchor="w")
        return val_lbl

    def _build_manage_ui(self, parent):
        header = tk.Frame(parent, bg=COLORS["bg_primary"], padx=30, pady=20)
        header.pack(fill="x")
        tk.Label(header, text="CATALOG MANAGEMENT", font=("Segoe UI", 20, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"]).pack(anchor="w")
        tk.Label(header, text="Define and edit product specifications", font=("Segoe UI", 10), bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]).pack(anchor="w")

        container = tk.Frame(parent, bg=COLORS["bg_primary"], padx=30)
        container.pack(fill="both", expand=True)
        
        lp = tk.Frame(container, bg=COLORS["bg_secondary"], padx=20, pady=20, width=350, highlightthickness=1, highlightbackground=COLORS["border"])
        lp.pack(side="left", fill="y", padx=(0, 20), pady=(0, 20))
        lp.pack_propagate(False)
        
        tk.Label(lp, text="ADD / EDIT ITEM", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent"]).pack(anchor="w", pady=(0, 20))
        tk.Label(lp, text="ITEM NAME", font=("Segoe UI", 8, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(anchor="w")
        self.manage_ac = AutocompleteEntry(lp)
        self.manage_ac.pack(fill="x", ipady=8, pady=(5, 15))
        
        tk.Label(lp, text="PACKS PER CARTON", font=("Segoe UI", 8, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(anchor="w")
        self.p_ctn_var = tk.StringVar(value="0")
        self.p_ctn_entry = tk.Entry(lp, textvariable=self.p_ctn_var, font=("Segoe UI", 11), bg=COLORS["bg_card"], fg=COLORS["text_primary"], relief="flat", highlightthickness=1, highlightbackground=COLORS["border"], insertbackground=COLORS["text_primary"])
        self.p_ctn_entry.pack(fill="x", ipady=8, pady=(5, 25))
        
        tk.Button(lp, text="SAVE ITEM", font=("Segoe UI", 10, "bold"), bg=COLORS["accent"], fg=COLORS["bg_primary"], relief="flat", pady=12, cursor="hand2", command=self._save_definition).pack(fill="x")
        self.manage_result_label = tk.Label(lp, text="", font=("Segoe UI", 9), bg=COLORS["bg_secondary"])
        self.manage_result_label.pack(fill="x", pady=20)
        
        rp = tk.Frame(container, bg=COLORS["bg_primary"])
        rp.pack(side="left", fill="both", expand=True)

        search_row = tk.Frame(rp, bg=COLORS["bg_card"], highlightthickness=1, highlightbackground=COLORS["border"])
        search_row.pack(fill="x", pady=(0, 15))
        tk.Label(search_row, text=" 🔍 ", bg=COLORS["bg_card"], fg=COLORS["text_secondary"]).pack(side="left")
        self.item_search_var = tk.StringVar()
        self.item_search_var.trace_add("write", lambda *a: self._refresh_item_list())
        search_entry = tk.Entry(search_row, textvariable=self.item_search_var, font=("Segoe UI", 11), bg=COLORS["bg_card"], fg=COLORS["text_primary"], relief="flat", insertbackground=COLORS["text_primary"])
        search_entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 10))

        self.item_list_tree = self._create_tree(rp, ("name", "p_ctn"), ("PRODUCT NAME", "PACKS / CTN"))
        self.item_list_tree.configure(style="Report.Treeview")
        self.item_list_tree.bind("<Button-3>", lambda e: self._show_context_menu(e, self.item_list_tree))
        self._bind_manage_shortcuts()

    def _build_in_ui(self, parent):
        header = tk.Frame(parent, bg=COLORS["bg_primary"], padx=30, pady=20)
        header.pack(fill="x")
        tk.Label(header, text="STOCK ENTRY (IN)", font=("Segoe UI", 20, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"]).pack(anchor="w")
        tk.Label(header, text="Add items to the godown inventory", font=("Segoe UI", 10), bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]).pack(anchor="w")

        container = tk.Frame(parent, bg=COLORS["bg_primary"], padx=30)
        container.pack(fill="both", expand=True)

        top_card = tk.Frame(container, bg=COLORS["bg_secondary"], padx=20, pady=20, highlightthickness=1, highlightbackground=COLORS["border"])
        top_card.pack(fill="x", pady=(0, 20))
        
        form_f = tk.Frame(top_card, bg=COLORS["bg_secondary"])
        form_f.pack(fill="x")
        
        tk.Label(form_f, text="SELECT PRODUCT", font=("Segoe UI", 8, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(side="left", padx=(0, 10))
        self.in_ac = AutocompleteEntry(form_f, on_select=self._on_in_item_selected, enforce_selection=True)
        self.in_ac.pack(side="left", fill="x", expand=True, padx=(0, 20))
        
        tk.Label(form_f, text="CARTONS", font=("Segoe UI", 8, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(side="left", padx=(0, 10))
        self.in_c = tk.StringVar(value="0")
        self.in_c_entry = tk.Entry(form_f, textvariable=self.in_c, width=12, font=("Segoe UI", 12, "bold"), bg=COLORS["bg_card"], fg=COLORS["text_primary"], relief="flat", highlightthickness=1, highlightbackground=COLORS["border"], insertbackground=COLORS["text_primary"])
        self.in_c_entry.pack(side="left", padx=(0, 20), ipady=5)
        
        tk.Button(form_f, text="ADD TO LIST", bg=COLORS["accent"], fg=COLORS["bg_primary"], font=("Segoe UI", 9, "bold"), padx=20, pady=8, command=self._add_to_cart_in).pack(side="left")

        self.in_stock_label = tk.Label(top_card, text="", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent"])
        self.in_stock_label.pack(anchor="w", pady=(10, 0))
        self.in_result_label = tk.Label(top_card, text="", font=("Segoe UI", 9), bg=COLORS["bg_secondary"])
        self.in_result_label.pack(anchor="w", pady=(2, 0))

        self.cart_tree_in = self._create_tree(container, ("name", "qty"), ("PRODUCT NAME", "CARTONS TO ADD"))
        self.cart_tree_in.configure(style="Report.Treeview")
        self.cart_tree_in.bind("<Button-3>", lambda e: self._show_context_menu(e, self.cart_tree_in, self.cart_menu))
        
        bottom_bar = tk.Frame(container, bg=COLORS["bg_primary"], pady=20)
        bottom_bar.pack(fill="x")
        tk.Button(bottom_bar, text="CONFIRM ALL ENTRIES", bg=COLORS["success"], fg=COLORS["bg_primary"], font=("Segoe UI", 10, "bold"), pady=12, padx=30, command=self._submit_in).pack(side="right")
        self._bind_in_shortcuts()

    def _build_out_ui(self, parent):
        header = tk.Frame(parent, bg=COLORS["bg_primary"], padx=30, pady=20)
        header.pack(fill="x")
        tk.Label(header, text="STOCK REMOVAL (OUT)", font=("Segoe UI", 20, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"]).pack(anchor="w")
        tk.Label(header, text="Deduct items sent to shop or sold", font=("Segoe UI", 10), bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]).pack(anchor="w")

        container = tk.Frame(parent, bg=COLORS["bg_primary"], padx=30)
        container.pack(fill="both", expand=True)

        top_card = tk.Frame(container, bg=COLORS["bg_secondary"], padx=20, pady=20, highlightthickness=1, highlightbackground=COLORS["border"])
        top_card.pack(fill="x", pady=(0, 20))
        
        form_f = tk.Frame(top_card, bg=COLORS["bg_secondary"])
        form_f.pack(fill="x")
        
        tk.Label(form_f, text="SELECT PRODUCT", font=("Segoe UI", 8, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(side="left", padx=(0, 10))
        self.out_ac = AutocompleteEntry(form_f, on_select=self._on_out_item_selected, enforce_selection=True)
        self.out_ac.pack(side="left", fill="x", expand=True, padx=(0, 20))
        
        tk.Label(form_f, text="CARTONS", font=("Segoe UI", 8, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(side="left", padx=(0, 10))
        self.out_c = tk.StringVar(value="0")
        self.out_c_entry = tk.Entry(form_f, textvariable=self.out_c, width=12, font=("Segoe UI", 12, "bold"), bg=COLORS["bg_card"], fg=COLORS["text_primary"], relief="flat", highlightthickness=1, highlightbackground=COLORS["border"], insertbackground=COLORS["text_primary"])
        self.out_c_entry.pack(side="left", padx=(0, 20), ipady=5)
        
        tk.Button(form_f, text="ADD TO LIST", bg=COLORS["accent"], fg=COLORS["bg_primary"], font=("Segoe UI", 9, "bold"), padx=20, pady=8, command=self._add_to_cart).pack(side="left")

        self.out_stock_label = tk.Label(top_card, text="", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent"])
        self.out_stock_label.pack(anchor="w", pady=(10, 0))
        self.out_result_label = tk.Label(top_card, text="", font=("Segoe UI", 9), bg=COLORS["bg_secondary"])
        self.out_result_label.pack(anchor="w", pady=(2, 0))

        self.cart_tree = self._create_tree(container, ("name", "qty"), ("PRODUCT NAME", "CARTONS TO REMOVE"))
        self.cart_tree.configure(style="Report.Treeview")
        self.cart_tree.bind("<Button-3>", lambda e: self._show_context_menu(e, self.cart_tree, self.cart_menu))
        
        bottom_bar = tk.Frame(container, bg=COLORS["bg_primary"], pady=20)
        bottom_bar.pack(fill="x")
        tk.Button(bottom_bar, text="PROCESS ALL REMOVALS", bg=COLORS["danger"], fg=COLORS["bg_primary"], font=("Segoe UI", 10, "bold"), pady=12, padx=30, command=self._submit_out).pack(side="right")
        self._bind_out_shortcuts()

    def _build_combined_history_ui(self, parent):
        header = tk.Frame(parent, bg=COLORS["bg_primary"], padx=30, pady=20)
        header.pack(fill="x")
        tk.Label(header, text="MOVEMENT LOG", font=("Segoe UI", 20, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"]).pack(anchor="w")
        tk.Label(header, text="Review stock ins and outs for any specific date", font=("Segoe UI", 10), bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]).pack(anchor="w")

        container = tk.Frame(parent, bg=COLORS["bg_primary"], padx=30)
        container.pack(fill="both", expand=True)

        top_bar = tk.Frame(container, bg=COLORS["bg_primary"])
        top_bar.pack(fill="x", pady=(0, 20))

        filter_f = tk.Frame(top_bar, bg=COLORS["bg_card"], highlightthickness=1, highlightbackground=COLORS["border"])
        filter_f.pack(side="left")
        self.hist_in_btn = tk.Button(filter_f, text="STOCK IN", font=("Segoe UI", 9, "bold"), bg=COLORS["success"], fg=COLORS["bg_primary"], relief="flat", padx=20, pady=10, cursor="hand2", command=lambda: self._set_history_filter("IN"))
        self.hist_in_btn.pack(side="left")
        self.hist_out_btn = tk.Button(filter_f, text="STOCK OUT", font=("Segoe UI", 9, "bold"), bg=COLORS["bg_card"], fg=COLORS["text_secondary"], relief="flat", padx=20, pady=10, cursor="hand2", command=lambda: self._set_history_filter("OUT"))
        self.hist_out_btn.pack(side="left")

        date_f = tk.Frame(top_bar, bg=COLORS["bg_primary"])
        date_f.pack(side="left", padx=40)
        tk.Button(date_f, text="◀", bg=COLORS["bg_card"], fg=COLORS["accent"], font=("Segoe UI", 12), relief="flat", cursor="hand2", command=lambda: self._move_date(-1), padx=10).pack(side="left")
        self.hist_date_label = tk.Label(date_f, text="", font=("Segoe UI", 12, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"], width=15)
        self.hist_date_label.pack(side="left")
        tk.Button(date_f, text="▶", bg=COLORS["bg_card"], fg=COLORS["accent"], font=("Segoe UI", 12), relief="flat", cursor="hand2", command=lambda: self._move_date(1), padx=10).pack(side="left")

        self.hist_tile_qty = self._add_stat_card(top_bar, "TOTAL QTY", COLORS["success"])
        self.hist_tile_items = self._add_stat_card(top_bar, "UNIQUE ITEMS", COLORS["accent"])
        tk.Button(top_bar, text="📄 PDF", bg=COLORS["danger"], fg=COLORS["text_primary"], font=("Segoe UI", 9, "bold"), padx=15, pady=8, command=self._download_pdf).pack(side="right")

        self.history_tree = ttk.Treeview(container, columns=("name", "qty"), show="headings", style="Report.Treeview")
        self.history_tree.heading("name", text="PRODUCT NAME"); self.history_tree.heading("qty", text="TOTAL QTY")
        self.history_tree.column("name", width=500, anchor="w"); self.history_tree.column("qty", width=150, anchor="center")
        self.history_tree.pack(fill="both", expand=True)

    def _bind_in_shortcuts(self):
        def _in_next(e):
            if self.in_ac.is_selection_valid(): self.in_c_entry.focus_set()
            return "break"
        self.in_ac.entry.bind("<Return>", _in_next, add="+")
        self.in_c_entry.bind("<Return>", lambda e: [self._add_to_cart_in(), self.in_ac.entry.focus_set()])
        for entry in [self.in_ac.entry, self.in_c_entry]:
            entry.bind("<Control-s>", lambda e: self._submit_in()); entry.bind("<Control-S>", lambda e: self._submit_in())

    def _bind_out_shortcuts(self):
        def _out_next(e):
            if self.out_ac.is_selection_valid(): self.out_c_entry.focus_set()
            return "break"
        self.out_ac.entry.bind("<Return>", _out_next, add="+")
        self.out_c_entry.bind("<Return>", lambda e: [self._add_to_cart(), self.out_ac.entry.focus_set()])
        for entry in [self.out_ac.entry, self.out_c_entry]:
            entry.bind("<Control-s>", lambda e: self._submit_out()); entry.bind("<Control-S>", lambda e: self._submit_out())

    def _bind_manage_shortcuts(self):
        self.manage_ac.entry.bind("<Return>", lambda e: self.p_ctn_entry.focus_set())
        self.p_ctn_entry.bind("<Return>", lambda e: self._save_definition())

    def _set_history_filter(self, h_type):
        self._active_hist = h_type
        self._update_filter_buttons()
        self._refresh_history()

    def _update_filter_buttons(self):
        if self._active_hist == "IN":
            self.hist_in_btn.config(bg=COLORS["success"], fg=COLORS["text_primary"])
            self.hist_out_btn.config(bg=COLORS["bg_card"], fg=COLORS["text_secondary"])
            self.hist_tile_qty.config(fg=COLORS["success"])
            self.history_tree.heading("qty", text="TOTAL QTY (IN)")
        else:
            self.hist_in_btn.config(bg=COLORS["bg_card"], fg=COLORS["text_secondary"])
            self.hist_out_btn.config(bg=COLORS["danger"], fg=COLORS["text_primary"])
            self.hist_tile_qty.config(fg=COLORS["danger"])
            self.history_tree.heading("qty", text="TOTAL QTY (OUT)")

    # ── LOGIC ──

    def _create_tree(self, parent, cols, heads):
        f = tk.Frame(parent, bg=COLORS["bg_primary"])
        f.pack(fill="both", expand=True)
        t = ttk.Treeview(f, columns=cols, show="headings", style="Report.Treeview")
        for c, h in zip(cols, heads): t.heading(c, text=h); t.column(c, width=100, anchor="center")
        t.column(cols[0], width=350, anchor="w")
        
        sb = ttk.Scrollbar(f, orient="vertical", command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        
        return t

    def _show_context_menu(self, e, t, menu_obj=None):
        if menu_obj is None: menu_obj = self.menu
        item = t.identify_row(e.y)
        if item: t.selection_set(item); self._active_t = t; menu_obj.post(e.x_root, e.y_root)

    def _remove_from_cart(self, tree=None):
        t = tree if tree else getattr(self, '_active_t', None)
        if not t: return
        sel = t.selection()
        for item in sel:
            t.delete(item)

    def _edit_selected_item(self):
        t = self._active_t; sel = t.selection()
        if not sel: return
        name = t.item(sel[0], 'values')[0]
        set_db_mode('inventory'); item = fetch_one("SELECT * FROM items WHERE name=?", (name,))
        if item: self._open_edit_popup(item)

    def _open_edit_popup(self, itm):
        pop = tk.Toplevel(self); pop.geometry("350x350"); pop.title("Edit Item"); pop.grab_set()
        self._form_label(pop, "Name"); en = tk.Entry(pop); en.insert(0, itm['name']); en.pack(fill="x", padx=40)
        self._form_label(pop, "Packs per Carton"); ep = tk.Entry(pop); ep.insert(0, str(itm['packs_per_carton'])); ep.pack(fill="x", padx=40)
        def save():
            update_item(itm['id'], en.get(), int(ep.get())); pop.destroy(); self._refresh_report(); self._refresh_item_list()
        tk.Button(pop, text="Update Definition", bg=COLORS["accent"], pady=10, command=save).pack(fill="x", padx=40, pady=30)

    def _delete_selected_item(self):
        t = self._active_t; sel = t.selection()
        if not sel or not messagebox.askyesno("Confirm", "Delete this item and its stock record?"): return
        name = t.item(sel[0], 'values')[0]
        set_db_mode('inventory'); item = fetch_one("SELECT id FROM items WHERE name=?", (name,))
        try: delete_item(item['id']); self._refresh_report(); self._refresh_item_list()
        except Exception as e: messagebox.showerror("Error", str(e))

    def _refresh_report(self):
        for i in self.report_tree.get_children(): self.report_tree.delete(i)
        
        self.report_tree.tag_configure("odd", background=COLORS["bg_secondary"])
        self.report_tree.tag_configure("even", background=COLORS["bg_card"])
        self.report_tree.tag_configure("oos", background=COLORS["bg_secondary"], foreground=COLORS["danger"])

        set_db_mode('inventory')
        query = "SELECT i.name, i.packs_per_carton, s.cartons FROM items i JOIN stock s ON i.id = s.item_id WHERE s.cartons > 0"
        rows = fetch_all(query)
        
        search_term = ""
        if hasattr(self, 'report_search_var'):
            search_term = self.report_search_var.get().lower()

        total_c = 0; unique_items = 0; low_stock_count = 0; display_idx = 0
        
        for r in sorted(rows, key=lambda x: int(x['cartons'] or 0), reverse=True): 
            name = r['name']
            if search_term and search_term not in name.lower(): continue
                
            c = int(r['cartons'] or 0)
            tag = "even" if display_idx % 2 == 0 else "odd"
            if c < 5: 
                low_stock_count += 1
                tag = "oos" 
                
            total_p = int(r['packs_per_carton'] or 1) * c
            self.report_tree.insert("", "end", values=(name, r['packs_per_carton'], c, total_p), tags=(tag,))
            total_c += c; unique_items += 1; display_idx += 1
            
        self.tile_total_items.config(text=str(unique_items))
        self.tile_total_cartons.config(text=str(total_c))
        
        if hasattr(self, 'tile_low_stock'):
            self.tile_low_stock.config(text=str(low_stock_count))

    def _refresh_item_list(self):
        for i in self.item_list_tree.get_children(): self.item_list_tree.delete(i)
        set_db_mode('inventory'); items = get_all_items(); s = self.item_search_var.get().lower()
        for itm in items:
            if not s or s in itm['name'].lower(): self.item_list_tree.insert("", "end", values=(itm['name'], itm['packs_per_carton']))

    def _refresh_manage_ac(self): self.manage_ac.update_values([i['name'] for i in get_all_items()])
    def _refresh_in_ac(self): self.all_items = get_all_items(); self.in_ac.update_values([i['name'] for i in self.all_items])
    def _refresh_out_ac(self):
        set_db_mode('inventory'); rows = fetch_all("SELECT name FROM items")
        self.out_ac.update_values([r['name'] for r in rows])

    def _get_item_stock(self, item_name):
        """Look up available cartons for a given item name."""
        set_db_mode('inventory')
        row = fetch_one(
            "SELECT s.cartons FROM stock s JOIN items i ON s.item_id = i.id WHERE i.name = ?",
            (item_name,)
        )
        return int(row['cartons']) if row else 0

    def _on_in_item_selected(self, name):
        """Called when user picks an item in Stock In autocomplete."""
        cartons = self._get_item_stock(name)
        self.in_stock_label.config(
            text=f"📦 Available Stock: {cartons} Cartons",
            fg=COLORS["success"] if cartons > 0 else COLORS["danger"]
        )

    def _on_out_item_selected(self, name):
        """Called when user picks an item in Stock Out autocomplete."""
        cartons = self._get_item_stock(name)
        color = COLORS["success"] if cartons >= 5 else (COLORS["danger"] if cartons == 0 else COLORS["warning"] if "warning" in COLORS else COLORS["accent"])
        self.out_stock_label.config(
            text=f"📦 Available Stock: {cartons} Cartons",
            fg=color
        )

    def _move_date(self, days):
        self.current_date += datetime.timedelta(days=days)
        self._refresh_history()

    def _go_today(self):
        self.current_date = datetime.date.today()
        self.hist_date_var.set("")
        self._refresh_history()

    def _jump_to_date(self):
        """Parse the manual date entry and jump to that date."""
        raw = self.hist_date_var.get().strip()
        if not raw:
            return
        try:
            from utils.date_utils import parse_date_robust
            iso_date = parse_date_robust(raw)
            self.current_date = datetime.date.fromisoformat(iso_date)
            self.hist_date_var.set("")
            self._refresh_history()
        except ValueError:
            from tkinter import messagebox
            messagebox.showerror("Invalid Date", "Please enter date as DD-MM-YYYY\ne.g. 25-03-2025")


    def _refresh_history(self):
        h_type = getattr(self, '_active_hist', 'IN')
        
        self.hist_date_label.config(text=self.current_date.strftime("%d %b %Y"))
        for i in self.history_tree.get_children(): self.history_tree.delete(i)
        
        set_db_mode('inventory')
        query = "SELECT i.name, SUM(t.cartons) as q FROM stock_transactions t JOIN items i ON t.item_id = i.id WHERE t.type=? AND date(t.date) = date(?) GROUP BY t.item_id ORDER BY q DESC"
        rows = fetch_all(query, (h_type, self.current_date.isoformat(),))
        qty_sum = 0
        for r in rows:
            self.history_tree.insert("", "end", values=(r['name'], f"{r['q']} Ctn"))
            qty_sum += r['q']
        self.hist_tile_qty.config(text=str(int(qty_sum)))
        self.hist_tile_items.config(text=str(len(rows)))

    def _add_to_cart(self):
        if hasattr(self, 'out_result_label'): self.out_result_label.config(text="")
        sel = self.out_ac.get().strip()
        
        # Validation: Must be selected from the list
        if sel not in self.out_ac.all_values:
            if hasattr(self, 'out_result_label'): 
                self.out_result_label.config(text="ERROR: Please select a valid item from suggestions.", fg=COLORS["danger"])
            return

        name = sel
        try:
            c_str = self.out_c.get().strip()
            if not c_str: raise ValueError
            c = float(c_str)
            if c <= 0:
                if hasattr(self, 'out_result_label'): self.out_result_label.config(text="ERROR: Quantity > 0 required.", fg=COLORS["danger"])
                return
            self.cart_tree.insert("", "end", values=(name, c))
            self.out_ac.clear(); self.out_c.set("0")
            self.out_stock_label.config(text="")
            self.out_ac.entry.focus_set()
        except: 
            if hasattr(self, 'out_result_label'): self.out_result_label.config(text="ERROR: Invalid quantity.", fg=COLORS["danger"])

    def _submit_out(self):
        if hasattr(self, 'out_result_label'): self.out_result_label.config(text="")
        children = self.cart_tree.get_children()
        
        if not children:
            if hasattr(self, 'out_result_label'): self.out_result_label.config(text="ERROR: List is empty.", fg=COLORS["danger"])
            return
            
        if not messagebox.askyesno("Confirm", "Deduct all items in list?"): return
        orig = get_db_mode()
        set_db_mode('inventory')
        try:
            for ch in children:
                name, c = self.cart_tree.item(ch, 'values'); c = float(c)
                itm = fetch_one("SELECT id, packs_per_carton FROM items WHERE name=?", (name,))
                if not itm: continue
                s = fetch_one("SELECT cartons, packs FROM stock WHERE item_id=?", (itm['id'],))
                avail = (s['cartons'] * itm['packs_per_carton']) + s['packs']
                if avail < (c * itm['packs_per_carton']): 
                    messagebox.showerror("Short", f"Not enough stock for {name}")
                    return
                execute("UPDATE stock SET cartons=cartons-? WHERE item_id=?", (c, itm['id']))
                execute("INSERT INTO stock_transactions (item_id,type,cartons,packs,comment,date) VALUES (?,'OUT',?,0,'Manual Out',?)",(itm['id'],c,datetime.datetime.now().isoformat()))
        finally:
            set_db_mode(orig)
        if hasattr(self, 'out_result_label'): 
            self.out_result_label.config(text="SUCCESS: Stock successfully deducted!", fg=COLORS["success"])
        [self.cart_tree.delete(ch) for ch in children]
        self._refresh_report()
        self.out_ac.entry.focus_set()

    def _add_to_cart_in(self):
        if hasattr(self, 'in_result_label'): self.in_result_label.config(text="")
        sel = self.in_ac.get().strip()
        
        # Validation: Must be selected from the list
        if sel not in self.in_ac.all_values:
            if hasattr(self, 'in_result_label'): 
                self.in_result_label.config(text="ERROR: Please select a valid item from suggestions.", fg=COLORS["danger"])
            return

        name = sel
        try:
            c_str = self.in_c.get().strip()
            if not c_str: raise ValueError
            c = float(c_str)
            if c <= 0:
                if hasattr(self, 'in_result_label'): self.in_result_label.config(text="ERROR: Quantity > 0 required.", fg=COLORS["danger"])
                return
            self.cart_tree_in.insert("", "end", values=(name, c))
            self.in_ac.clear(); self.in_c.set("0")
            self.in_stock_label.config(text="")
            self.in_ac.entry.focus_set()
        except:
            if hasattr(self, 'in_result_label'): self.in_result_label.config(text="ERROR: Invalid quantity.", fg=COLORS["danger"])

    def _submit_in(self):
        if hasattr(self, 'in_result_label'): self.in_result_label.config(text="")
        children = self.cart_tree_in.get_children()
        
        if not children:
            if hasattr(self, 'in_result_label'): self.in_result_label.config(text="ERROR: List is empty.", fg=COLORS["danger"])
            return
            
        if not messagebox.askyesno("Confirm", "Add all items to stock?"): return
        orig = get_db_mode()
        set_db_mode('inventory'); now = datetime.datetime.now().isoformat()
        try:
            for ch in children:
                name, c = self.cart_tree_in.item(ch, 'values'); c = float(c)
                itm = fetch_one("SELECT id FROM items WHERE name=?", (name,))
                if not itm: continue
                execute("UPDATE stock SET cartons=cartons+? WHERE item_id=?", (c, itm['id']))
                execute("INSERT INTO stock_transactions (item_id,type,cartons,packs,comment,date) VALUES (?,'IN',?,0,'Add Stock',?)",(itm['id'],c,now))
            if hasattr(self, 'in_result_label'):
                self.in_result_label.config(text="SUCCESS: Stock Added Successfully!", fg=COLORS["success"])
            [self.cart_tree_in.delete(ch) for ch in children]
            self._refresh_report()
            self.in_ac.entry.focus_set()
        except Exception as e: messagebox.showerror("Error", str(e))
        finally: set_db_mode(orig)

    def _download_pdf(self):
        from utils.pdf_export import export_inventory_pdf
        h_type = self._active_hist
        tree = self.history_tree
        
        # 1. Gather Data with Left Stock
        orig = get_db_mode()
        set_db_mode('inventory')
        try:
            rows = []
            for i in tree.get_children():
                name = tree.item(i, 'values')[0]
                qty  = tree.item(i, 'values')[1]
                
                # Get current stock
                stk = fetch_one("SELECT cartons FROM stock WHERE item_id = (SELECT id FROM items WHERE name=?)", (name.split(" Ctn")[0],))
                left = f"{int(stk['cartons'])} Ctn" if stk else "0 Ctn"
                rows.append({'name': name, 'qty': qty, 'left': left})
        finally:
            set_db_mode(orig)
            
        if not rows: return messagebox.showwarning("Empty", "Nothing to export")
        
        default_filename = f"Godown_{h_type}_History_{self.current_date.isoformat()}.pdf"
        path = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF Document", "*.pdf")],
            initialfile=default_filename,
            title="Save PDF Report"
        )
        if not path:
            return  # User cancelled
        
        try:
            export_inventory_pdf(self.current_date.isoformat(), rows, h_type, path)
            messagebox.showinfo("Success", f"Saved to:\n{path}"); os.startfile(path)
        except Exception as e: messagebox.showerror("Error", str(e))

    def _download_report_pdf(self):
        from utils.pdf_export import export_stock_report_pdf
        
        # 2. Gather Data from Treeview
        rows = []
        for i in self.report_tree.get_children():
            values = self.report_tree.item(i, 'values')
            rows.append({
                'name': values[0],
                'p_ctn': values[1],
                'qty': values[2]
            })
            
        if not rows: return messagebox.showwarning("Empty", "No stock data available to export.")
        
        date_str = datetime.date.today().isoformat()
        default_filename = f"Stock_Report_{date_str}.pdf"
        
        filepath = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            initialfile=default_filename,
            title="Save Stock Report As",
            filetypes=[("PDF files", "*.pdf")]
        )
        
        if not filepath:
            return
            
        try:
            export_stock_report_pdf(date_str, rows, filepath, valuation=False)
            messagebox.showinfo("Success", f"Report saved successfully:\n{filepath}")
            os.startfile(filepath)
        except Exception as e:
            messagebox.showerror("Error", f"Could not save PDF:\n{str(e)}")

    def _save_definition(self):
        if hasattr(self, 'manage_result_label'):
            self.manage_result_label.config(text="")
            
        n = self.manage_ac.get().strip()
        if not n:
            if hasattr(self, 'manage_result_label'):
                self.manage_result_label.config(text="ERROR: Item Name is required.", fg=COLORS["danger"])
            return
            
        try:
            p_str = self.p_ctn_var.get().strip()
            if not p_str:
                raise ValueError("Packs per carton is required.")
            p = int(p_str)
            if p <= 0:
                raise ValueError("Packs per carton must be greater than 0.")
                
            add_item(n, p)
            
            if hasattr(self, 'manage_result_label'):
                self.manage_result_label.config(text=f"SUCCESS: Product '{n}' added!", fg=COLORS["success"])
                
            self.manage_ac.clear()
            self.p_ctn_var.set("0")
            self._refresh_manage_ac()
            self._refresh_item_list()
            self.manage_ac.entry.focus_set()
        except ValueError as e:
            if hasattr(self, 'manage_result_label'):
                self.manage_result_label.config(text=f"ERROR: {str(e)}", fg=COLORS["danger"])
        except Exception as e:
            if hasattr(self, 'manage_result_label'):
                self.manage_result_label.config(text=f"ERROR: {str(e)}", fg=COLORS["danger"])

    def _form_label(self, p, t): tk.Label(p, text=t, font=FONTS["small"], bg=p.cget("bg"), fg=COLORS["accent_light"]).pack(anchor="w", pady=(8, 2))
    def _form_entry(self, p, v):
        e = tk.Entry(p, textvariable=v, font=FONTS["body"], bg=COLORS["bg_primary"], relief="flat", highlightthickness=1)
        e.pack(fill="x", ipady=4)
        return e
    def _back_to_dashboard(self): 
        self.destroy()
        if self.standalone:
            from ui.dashboard import DashboardWindow
            DashboardWindow().mainloop()

if __name__ == "__main__": GodownWindow().mainloop()
