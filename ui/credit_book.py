# ui/credit_book.py
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import date, timedelta
from config import COLORS, FONTS
from modules.credit_book import get_credit_book_rows, get_date_summary
from utils.pdf_export import export_credit_book_pdf

class CreditBook(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLORS["bg_primary"])
        self.selected_date = date.today().strftime('%Y-%m-%d')
        
        # State variables for search, sort, pagination
        self.all_rows = []
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *args: self._refresh_view(reset_page=True))
        self.current_page = 1
        self.page_size = 50
        self.sort_col = "id"
        self.sort_desc = False

        self._build_ui()
        self.load_data()

    def _build_ui(self):
        # ── Top Bar ───────────────────────────
        topbar = tk.Frame(self, bg=COLORS["bg_primary"], padx=20)
        topbar.pack(fill="x", pady=(20, 10))

        self.win = self.winfo_toplevel()
        self.is_debit = hasattr(self.win, 'mode') and self.win.mode == 'debit'

        title_text = "DEBIT BOOK" if self.is_debit else "CREDIT BOOK"
        tk.Label(
            topbar, text=title_text, font=("Segoe UI", 24, "bold"),
            bg=COLORS["bg_primary"], fg=COLORS["accent"]
        ).pack(side="left")

        # Action Buttons (New Bill / Receive)
        btn_frame = tk.Frame(topbar, bg=COLORS["bg_primary"])
        btn_frame.pack(side="left", padx=30)

        tk.Button(
            btn_frame,
            text="+ NEW BILL",
            font=("Segoe UI", 10, "bold"),
            bg=COLORS["success"],
            fg=COLORS["bg_primary"],
            activebackground=COLORS["accent"],
            relief="flat",
            padx=20, pady=8,
            cursor="hand2",
            command=self._open_new_bill
        ).pack(side="left", padx=5)

        btn_receive_text = "RECEIVE" if not self.is_debit else "PAYMENT"
        tk.Button(
            btn_frame,
            text=btn_receive_text,
            font=("Segoe UI", 10, "bold"),
            bg=COLORS["accent"],
            fg=COLORS["bg_primary"],
            activebackground=COLORS["accent_light"],
            relief="flat",
            padx=20, pady=8,
            cursor="hand2",
            command=self._open_receive
        ).pack(side="left", padx=5)

        # Date Controls (Far Right)
        date_controls = tk.Frame(topbar, bg=COLORS["bg_primary"])
        date_controls.pack(side="right")

        tk.Button(
            date_controls, text="◀", font=("Segoe UI", 12), bg=COLORS["bg_card"], fg=COLORS["accent"],
            relief="flat", padx=10, pady=4, cursor="hand2", command=self._prev_day
        ).pack(side="left", padx=2)

        self.date_label = tk.Label(
            date_controls, text=self._format_date(self.selected_date),
            font=("Segoe UI", 11, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"],
            padx=10
        )
        self.date_label.pack(side="left")

        tk.Button(
            date_controls, text="▶", font=("Segoe UI", 12), bg=COLORS["bg_card"], fg=COLORS["accent"],
            relief="flat", padx=10, pady=4, cursor="hand2", command=self._next_day
        ).pack(side="left", padx=2)

        tk.Button(
            date_controls, text="PDF", font=("Segoe UI", 10, "bold"), bg=COLORS["danger"], fg=COLORS["text_primary"],
            relief="flat", padx=15, pady=6, cursor="hand2", command=self._export_pdf
        ).pack(side="left", padx=(10, 0))

        # ── Search & Filters ──────────────────────────────────
        filter_bar = tk.Frame(self, bg=COLORS["bg_primary"], padx=20)
        filter_bar.pack(fill="x", pady=(0, 15))

        search_container = tk.Frame(filter_bar, bg=COLORS["bg_card"], highlightthickness=1, highlightbackground=COLORS["border"])
        search_container.pack(side="left", fill="y")

        tk.Label(search_container, text=" 🔍 ", bg=COLORS["bg_card"], fg=COLORS["text_secondary"]).pack(side="left")
        
        search_entry = tk.Entry(
            search_container,
            textvariable=self.search_var,
            font=("Segoe UI", 11),
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            insertbackground=COLORS["text_primary"],
            relief="flat",
            width=35
        )
        search_entry.pack(side="left", ipady=6, padx=(0, 10))

        # ── Table Section ───────────────────────────────────
        table_container = tk.Frame(self, bg=COLORS["bg_primary"], padx=20)
        table_container.pack(fill="both", expand=True)

        self._style_table()
        
        columns = ("id", "name", "opening", "new_bill", "total", "received", "new_balance")
        self.tree = ttk.Treeview(table_container, columns=columns, show="headings", style="Book.Treeview")
        
        # ... (columns setup remains similar but we'll refresh the styling)
        headings = {
            "id":          ("ID",             50,  "c"),
            "name":        ("Name",           200, "w"),
            "opening":     ("Opening",        130, "e"),
            "new_bill":    ("Current",        120, "e"),
            "total":       ("Total",          120, "e"),
            "received":    ("Received",       120, "e"),
            "new_balance": ("Balance",        130, "e"),
        }
        
        for col, (text, width, anchor) in headings.items():
            self.tree.heading(col, text=text.upper(), command=lambda c=col: self._sort_by(c))
            self.tree.column(col, width=width, anchor=anchor)

        sb = ttk.Scrollbar(table_container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        # ── Footer / Pagination ───────────────────────────────
        footer = tk.Frame(self, bg=COLORS["bg_primary"], padx=20, pady=10)
        footer.pack(fill="x", side="bottom")

        pagination_f = tk.Frame(footer, bg=COLORS["bg_primary"])
        pagination_f.pack(side="right")

        self.btn_prev = tk.Button(
            pagination_f, text="PREV", font=("Segoe UI", 9, "bold"), bg=COLORS["bg_card"], fg=COLORS["text_secondary"],
            relief="flat", padx=12, pady=4, cursor="hand2", command=lambda: self._change_page(-1)
        )
        self.btn_prev.pack(side="left", padx=5)

        self.lbl_page = tk.Label(
            pagination_f, text="Page 1 of 1", font=("Segoe UI", 9), bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]
        )
        self.lbl_page.pack(side="left", padx=10)

        self.btn_next = tk.Button(
            pagination_f, text="NEXT", font=("Segoe UI", 9, "bold"), bg=COLORS["bg_card"], fg=COLORS["text_secondary"],
            relief="flat", padx=12, pady=4, cursor="hand2", command=lambda: self._change_page(1)
        )
        self.btn_next.pack(side="left", padx=5)

        # ── Summary Cards ──────────────────────
        self.summary_container = tk.Frame(footer, bg=COLORS["bg_primary"])
        self.summary_container.pack(side="left")

        self.lbl_count = self._add_summary_card("COUNT", "0", COLORS["accent"])
        self.lbl_billed = self._add_summary_card("BILLED", "Rs. 0", COLORS["danger"])
        self.lbl_received = self._add_summary_card("RECEIVED", "Rs. 0", COLORS["success"])
        self.lbl_outstanding = self._add_summary_card("OUTSTANDING", "Rs. 0", "#FACC15")

    def _add_summary_card(self, label, value, color):
        card = tk.Frame(self.summary_container, bg=COLORS["bg_secondary"], padx=10, pady=5, highlightthickness=1, highlightbackground=COLORS["border"])
        card.pack(side="left", padx=(0, 8))
        
        tk.Label(card, text=label, font=("Segoe UI", 7, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(anchor="w")
        val_lbl = tk.Label(card, text=value, font=("Segoe UI", 10, "bold"), bg=COLORS["bg_secondary"], fg=color)
        val_lbl.pack(anchor="w")
        return val_lbl

    def _style_table(self):
        style = ttk.Style()
        style.configure("Book.Treeview", background=COLORS["bg_card"], foreground=COLORS["text_primary"], 
                        rowheight=35, font=FONTS["body"], fieldbackground=COLORS["bg_card"], borderwidth=0)
        style.configure("Book.Treeview.Heading", background=COLORS["bg_secondary"], foreground=COLORS["text_secondary"], 
                        font=FONTS["small"], relief="flat")
        style.map("Book.Treeview", background=[('selected', COLORS["accent"])])

    def load_data(self):
        self.all_rows = get_credit_book_rows(self.selected_date)
        summary = get_date_summary(self.selected_date)
        
        # Calculate outstanding from all rows for the summary
        tot_out = sum(r['new_balance'] for r in self.all_rows)

        if self.is_debit:
            self.lbl_count.config(text=f"{len(self.all_rows)}")
            self.lbl_billed.config(text=f"Rs. {summary['total_billed']:,.0f}")
            self.lbl_received.config(text=f"Rs. {summary['total_received']:,.0f}")
            self.lbl_outstanding.config(text=f"Rs. {tot_out:,.0f}", fg=COLORS["danger"] if tot_out > 0 else COLORS["success"])
        else:
            self.lbl_count.config(text=f"{len(self.all_rows)}")
            self.lbl_billed.config(text=f"Rs. {summary['total_billed']:,.0f}")
            self.lbl_received.config(text=f"Rs. {summary['total_received']:,.0f}")
            self.lbl_outstanding.config(text=f"Rs. {tot_out:,.0f}", fg=COLORS["danger"] if tot_out > 0 else COLORS["success"])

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
            filtered = [r for r in self.all_rows if query in str(r['customer_id']).lower() or query in r['name'].lower()]

        # 2. Sort
        # Mapping treeview columns to data dict keys
        col_map = {
            "id": "customer_id",
            "name": "name",
            "opening": "opening",
            "new_bill": "new_bill",
            "total": "total",
            "received": "received",
            "new_balance": "new_balance"
        }
        sort_key = col_map.get(self.sort_col, "customer_id")
        
        if sort_key == "name":
            filtered.sort(key=lambda x: x[sort_key].lower(), reverse=self.sort_desc)
        else:
            filtered.sort(key=lambda x: x[sort_key], reverse=self.sort_desc)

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

        for i, r in enumerate(page_rows):
            tag = "even" if i % 2 == 0 else "odd"
            if r['received'] > 0: 
                t_tag = "received"
            elif r['new_bill'] > 0: 
                t_tag = "billed"
            else: 
                t_tag = "neutral"

            self.tree.insert("", "end", values=(
                r['customer_id'], 
                r['name'], 
                f"Rs. {r['opening']:,.2f}",
                f"Rs. {r['new_bill']:,.2f}" if r['new_bill'] else "-",
                f"Rs. {r['total']:,.2f}",
                f"Rs. {r['received']:,.2f}" if r['received'] else "-",
                f"Rs. {r['new_balance']:,.2f}"
            ), tags=(tag, t_tag))

        self.tree.tag_configure("odd", background=COLORS["bg_secondary"])
        self.tree.tag_configure("even", background=COLORS["bg_card"])
        self.tree.tag_configure("billed", foreground=COLORS["danger"])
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

    def _export_pdf(self):
        prefix = "Debit_Book" if self.is_debit else "Credit_Book"
        
        filepath = filedialog.asksaveasfilename(
            defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")],
            initialfile=f"{prefix}_{self.selected_date}.pdf", title="Save Daily Report"
        )
        if filepath:
            try:
                # PDF should export sorted/filtered data
                query = self.search_var.get().strip().lower()
                filtered = self.all_rows
                if query:
                    filtered = [r for r in self.all_rows if query in str(r['customer_id']).lower() or query in r['name'].lower()]
                
                col_map = {
                    "id": "customer_id", "name": "name", "opening": "opening",
                    "new_bill": "new_bill", "total": "total", "received": "received", "new_balance": "new_balance"
                }
                sort_key = col_map.get(self.sort_col, "customer_id")
                if sort_key == "name":
                    filtered.sort(key=lambda x: x[sort_key].lower(), reverse=self.sort_desc)
                else:
                    filtered.sort(key=lambda x: x[sort_key], reverse=self.sort_desc)

                summary = get_date_summary(self.selected_date)
                export_credit_book_pdf(self.selected_date, filtered, summary, filepath, is_debit=self.is_debit)
                messagebox.showinfo("Success", "Daily PDF report generated successfully!")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save PDF: {str(e)}")

    def _get_selected_customer_id(self):
        selection = self.tree.selection()
        if selection:
            values = self.tree.item(selection[0], "values")
            if values:
                return values[0] # The ID column
        return None

    def _open_new_bill(self):
        cid = self._get_selected_customer_id()
        main_win = self.winfo_toplevel()
        if hasattr(main_win, '_show_add_bill'):
            main_win._show_add_bill(customer_id=cid)

    def _open_receive(self):
        cid = self._get_selected_customer_id()
        main_win = self.winfo_toplevel()
        if hasattr(main_win, '_show_receive'):
            main_win._show_receive(customer_id=cid)

    def focus_first_field(self):
        self.tree.focus_set()