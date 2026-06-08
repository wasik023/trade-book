# ui/statement_view.py
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import date, datetime, timedelta
from config import COLORS, FONTS, FONT_FAMILY
from modules.customers import get_customer_names_for_autocomplete, get_customer_by_id
from modules.transactions import get_ledger_for_customer
from ui.autocomplete_entry import AutocompleteEntry
from utils.pdf_export import export_statement_pdf

class StatementView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLORS["bg_primary"])
        self.selected_customer = None
        
        self.all_ledger_rows = []
        self.opening_balance = 0.0
        self.current_page = 1
        self.page_size = 50
        self.sort_col = "date"
        self.sort_desc = False

        self._build_ui()

    def _build_ui(self):
        # ── Header Section ──────────────────────────────────
        header = tk.Frame(self, bg=COLORS["bg_primary"], padx=30, pady=20)
        header.pack(fill="x")

        title_frame = tk.Frame(header, bg=COLORS["bg_primary"])
        title_frame.pack(side="left")

        self.win = self.winfo_toplevel()
        self.is_debit = hasattr(self.win, 'mode') and self.win.mode == 'debit'

        title_text = "Vendors Ledger" if self.is_debit else "Customer Ledger"
        tk.Label(
            title_frame, text=title_text, font=FONTS["title"],
            bg=COLORS["bg_primary"], fg=COLORS["text_primary"]
        ).pack(anchor="w")
        
        tk.Label(
            title_frame, text="Detailed account history and transaction tracking", 
            font=FONTS["small"], bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]
        ).pack(anchor="w")

        # ── Filter Card ─────────────────────────────────────
        filter_container = tk.Frame(self, bg=COLORS["bg_primary"], padx=30)
        filter_container.pack(fill="x")

        self.filter_card = tk.Frame(
            filter_container, bg=COLORS["bg_secondary"],
            padx=25, pady=25, highlightthickness=1, highlightbackground=COLORS["border"]
        )
        self.filter_card.pack(fill="x", pady=(0, 20))

        # 1. Search Box
        search_group = tk.Frame(self.filter_card, bg=COLORS["bg_secondary"])
        search_group.grid(row=0, column=0, padx=(0, 30), sticky="w")
        
        label_text = "SEARCH VENDOR (ID OR NAME)" if self.is_debit else "SEARCH CUSTOMER (ID OR NAME)"
        tk.Label(search_group, text=label_text, font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["accent_light"]).pack(anchor="w", pady=(0, 5))
        self.cust_entry = AutocompleteEntry(
            search_group, 
            values=get_customer_names_for_autocomplete(),
            on_select=self._on_customer_selected,
            width=40
        )
        self.cust_entry.pack(fill="x")
        # Add a hint
        tk.Label(search_group, text="Tip: Type '1' for ID or 'A' for Name", font=("Segoe UI", 8, "italic"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(anchor="w", pady=(2, 0))

        # 2. Date Range
        date_group = tk.Frame(self.filter_card, bg=COLORS["bg_secondary"])
        date_group.grid(row=0, column=1, sticky="w")

        tk.Label(date_group, text="DATE RANGE (DD-MM-YY)", font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["accent_light"]).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 5))
        
        self.from_date_var = tk.StringVar(value=(date.today() - timedelta(days=30)).strftime('%d-%m-%y'))
        self.to_date_var = tk.StringVar(value=date.today().strftime('%d-%m-%y'))

        tk.Label(date_group, text="From:", font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).grid(row=1, column=0, padx=(0, 5))
        self._make_date_entry(date_group, self.from_date_var).grid(row=1, column=1, padx=(0, 15))

        tk.Label(date_group, text="To:", font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).grid(row=1, column=2, padx=(0, 5))
        self._make_date_entry(date_group, self.to_date_var).grid(row=1, column=3)

        # 3. Action Buttons
        btn_group = tk.Frame(self.filter_card, bg=COLORS["bg_secondary"])
        btn_group.grid(row=0, column=2, padx=(40, 0), sticky="e")

        tk.Button(
            btn_group, text="🔍 View Statement", font=FONTS["body"],
            bg=COLORS["accent"], fg=COLORS["text_primary"], relief="flat",
            padx=20, pady=10, cursor="hand2", command=self.load_ledger
        ).pack(side="left", padx=5)

        tk.Button(
            btn_group, text="📄 PDF Export", font=FONTS["body"],
            bg=COLORS["bg_card"], fg=COLORS["text_primary"], relief="flat",
            padx=20, pady=10, cursor="hand2", command=self._export_pdf
        ).pack(side="left", padx=5)

        # ── Table Section ───────────────────────────────────
        table_container = tk.Frame(self, bg=COLORS["bg_primary"], padx=30)
        table_container.pack(fill="both", expand=True)

        self._style_table()
        columns = ("date", "type", "desc", "credit", "debit", "balance")
        self.tree = ttk.Treeview(table_container, columns=columns, show="headings", style="Statement.Treeview")
        
        if self.is_debit:
            headings = {
                "date": ("DATE", 100, "c"),
                "type": ("TYPE", 90, "c"),
                "desc": ("DESCRIPTION / REMARKS", 350, "w"),
                "credit": ("PURCHASE (+) ", 120, "e"),
                "debit": ("PAYMENT (-) ", 120, "e"),
                "balance": ("OUTSTANDING ", 140, "e")
            }
        else:
            headings = {
                "date": ("DATE", 100, "c"),
                "type": ("TYPE", 90, "c"),
                "desc": ("DESCRIPTION / REMARKS", 350, "w"),
                "credit": ("CREDIT (IN) ", 120, "e"),
                "debit": ("DEBIT (OUT) ", 120, "e"),
                "balance": ("RUNNING BALANCE ", 140, "e")
            }
        for col, (text, width, anchor) in headings.items():
            self.tree.heading(col, text=text, command=lambda c=col: self._sort_by(c))
            self.tree.column(col, width=width, anchor=anchor)

        sb = ttk.Scrollbar(table_container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        # ── Pagination Bar ──────────────────────────────────
        pagination_bar = tk.Frame(self, bg=COLORS["bg_primary"], padx=30, pady=12)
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

        # ── Summary Dashboard (Bottom) ──────────────────────
        self.summary_frame = tk.Frame(self, bg=COLORS["bg_secondary"], padx=30, pady=15)
        self.summary_frame.pack(fill="x", side="bottom")

        label_in = "TOTAL PURCHASES" if self.is_debit else "TOTAL CREDIT (IN)"
        label_out = "TOTAL PAYMENTS" if self.is_debit else "TOTAL DEBIT (OUT)"
        label_bal = "PRESENT OUTSTANDING" if self.is_debit else "CURRENT BALANCE"

        self.stat_in = self._add_stat_card(self.summary_frame, label_in, "Rs. 0.00", COLORS["success"], "📥")
        self.stat_out = self._add_stat_card(self.summary_frame, label_out, "Rs. 0.00", COLORS["danger"], "📤")
        self.stat_bal = self._add_stat_card(self.summary_frame, label_bal, "Rs. 0.00", COLORS["accent_light"], "💰")

    def _add_stat_card(self, parent, label, value, color, icon):
        card = tk.Frame(parent, bg=COLORS["bg_secondary"], padx=20)
        card.pack(side="left", expand=True)
        
        top = tk.Frame(card, bg=COLORS["bg_secondary"])
        top.pack()
        tk.Label(top, text=icon, font=(FONT_FAMILY, 14), bg=COLORS["bg_secondary"], fg=color).pack(side="left", padx=5)
        tk.Label(top, text=label, font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(side="left")
        
        val_lbl = tk.Label(card, text=value, font=FONTS["heading"], bg=COLORS["bg_secondary"], fg=color)
        val_lbl.pack(pady=(2, 0))
        return val_lbl

    def _style_table(self):
        style = ttk.Style()
        style.configure("Statement.Treeview", background=COLORS["bg_card"], foreground=COLORS["text_primary"], rowheight=35, font=FONTS["body"], fieldbackground=COLORS["bg_card"], borderwidth=0)
        style.configure("Statement.Treeview.Heading", background=COLORS["bg_secondary"], foreground=COLORS["text_secondary"], font=FONTS["small"], relief="flat")
        style.map("Statement.Treeview", background=[('selected', COLORS["accent"])])

    def _format_date_for_db(self, date_str):
        from utils.date_utils import parse_date_robust
        return parse_date_robust(date_str)

    def _format_date_for_ui(self, iso_date):
        return datetime.strptime(iso_date, "%Y-%m-%d").strftime("%d-%m-%y")

    def _make_date_entry(self, parent, var):
        return tk.Entry(parent, textvariable=var, font=FONTS["body"], bg=COLORS["bg_card"], fg=COLORS["text_primary"], relief="flat", width=10, highlightthickness=1, highlightbackground=COLORS["border"], insertbackground=COLORS["text_primary"])

    def _on_customer_selected(self, val):
        try:
            cid = int(val.split(" - ")[-1])
            self.selected_customer = get_customer_by_id(cid)
            if self.selected_customer:
                self.cust_entry.set(str(self.selected_customer['id']))
        except:
            self.selected_customer = None

    def load_ledger(self):
        if not self.selected_customer:
            messagebox.showwarning("Selection Required", "Please search and select a customer first.")
            return

        try:
            from_iso = self._format_date_for_db(self.from_date_var.get())
            to_iso = self._format_date_for_db(self.to_date_var.get())
            self.all_ledger_rows, self.opening_balance = get_ledger_for_customer(self.selected_customer['id'], from_iso, to_iso)
        except ValueError as e:
            messagebox.showerror("Invalid Date", f"Please enter date as DD-MM-YY (e.g., 25-03-24)\nError: {str(e)}")
            return
        except Exception as e:
            messagebox.showerror("System Error", f"Failed to load ledger: {str(e)}")
            import traceback
            traceback.print_exc()
            return

        tot_in = 0.0
        tot_out = 0.0

        for t in self.all_ledger_rows:
            if t['type'] == 'credit': tot_in += t['amount']
            else: tot_out += t['amount']

        final_bal = self.all_ledger_rows[-1]['running_balance'] if self.all_ledger_rows else self.opening_balance
        self.stat_in.config(text=f"Rs. {tot_in:,.2f}")
        self.stat_out.config(text=f"Rs. {tot_out:,.2f}")
        self.stat_bal.config(text=f"Rs. {final_bal:,.2f}", fg=COLORS["danger"] if final_bal > 0 else COLORS["success"])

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

        # Sort
        filtered = list(self.all_ledger_rows)
        
        col_map = {
            "date": "date",
            "type": "type",
            "desc": "comment",
            "credit": "amount",
            "debit": "amount",
            "balance": "running_balance"
        }
        sort_key = col_map.get(self.sort_col, "date")
        
        if sort_key in ("date", "type", "comment"):
            filtered.sort(key=lambda x: str(x.get(sort_key, '')).lower(), reverse=self.sort_desc)
        else:
            filtered.sort(key=lambda x: x.get(sort_key, 0) or 0, reverse=self.sort_desc)

        # Pagination logic, total rows is +1 for the opening balance row
        total_items = len(filtered) + 1  # 1 for opening balance
        total_pages = max(1, (total_items + self.page_size - 1) // self.page_size)
        
        if self.current_page > total_pages:
            self.current_page = total_pages

        self.lbl_page.config(text=f"Page {self.current_page} of {total_pages}")
        self.btn_prev.config(state="normal" if self.current_page > 1 else "disabled")
        self.btn_next.config(state="normal" if self.current_page < total_pages else "disabled")

        for row in self.tree.get_children(): 
            self.tree.delete(row)

        start_idx = (self.current_page - 1) * self.page_size
        end_idx = start_idx + self.page_size
        
        # Opening balance row logic
        current_display_idx = 0
        has_opening_been_displayed = False
        
        if self.current_page == 1 and not self.sort_desc and self.sort_col == "date":
            # Show opening balance as the first item natively only when sorted by date asc (default)
            self.tree.insert("", "end", values=("-", "INFO", "OPENING BALANCE FORWARD", "-", "-", f"Rs. {self.opening_balance:,.2f}"), tags=("info",))
            current_display_idx += 1
            has_opening_been_displayed = True
        elif start_idx == 0:
            # Inject opening balance if we're on page 1, regardless of sort
            self.tree.insert("", "end", values=("-", "INFO", "OPENING BALANCE FORWARD", "-", "-", f"Rs. {self.opening_balance:,.2f}"), tags=("info",))
            current_display_idx += 1
            has_opening_been_displayed = True

        idx = start_idx
        if has_opening_been_displayed and start_idx == 0:
            # We already took 1 slot
            idx = 0
        elif has_opening_been_displayed:
            idx = start_idx - 1
        else:
            # It should have shifted the items completely if opening balance is at index 0 but page 2
            idx = start_idx - 1 

        idx = max(0, idx)

        for i in range(idx, min(len(filtered), end_idx if start_idx != 0 else end_idx - 1)):
            if current_display_idx >= self.page_size:
                break
                
            t = filtered[i]
            tag = "even" if current_display_idx % 2 == 0 else "odd"
            credit = f"Rs. {t['amount']:,.2f}" if t['type'] == 'credit' else "-"
            debit  = f"Rs. {t['amount']:,.2f}" if t['type'] != 'credit' else "-"
            
            ui_date = self._format_date_for_ui(t['date'])
            desc = t['comment']
            type_label = t['type'].upper()
            
            if self.is_debit:
                if t['type'] == 'credit': type_label = "PURCHASE"
                elif t['type'] == 'received': type_label = "PAYMENT"
            
            self.tree.insert("", "end", values=(ui_date, type_label, desc, credit, debit, f"Rs. {t['running_balance']:,.2f}"), tags=(tag,))
            current_display_idx += 1

        self.tree.tag_configure("info", background=COLORS["bg_secondary"], foreground=COLORS["accent_light"])
        self.tree.tag_configure("odd", background=COLORS["bg_secondary"])
        self.tree.tag_configure("even", background=COLORS["bg_card"])

        # Update headings to indicate sort
        for col in self.tree["columns"]:
            text = self.tree.heading(col)["text"].replace(" ▲", "").replace(" ▼", "")
            if col == self.sort_col:
                text += " ▼" if self.sort_desc else " ▲"
            self.tree.heading(col, text=text)

    def _change_page(self, delta):
        self.current_page += delta
        self._refresh_view()

    def _export_pdf(self):
        if not self.selected_customer:
            messagebox.showwarning("Selection Required", "Please select a customer and load ledger first.")
            return

        try:
            from_iso = self._format_date_for_db(self.from_date_var.get())
            to_iso = self._format_date_for_db(self.to_date_var.get())
            from_ui = self._format_date_for_ui(from_iso)
            to_ui = self._format_date_for_ui(to_iso)
        except:
            return

        prefix = "Vendor_Statement" if self.is_debit else "Statement"
        cust_name = self.selected_customer['name'].replace(' ', '_')

        filepath = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
            initialfile=f"{prefix}_{cust_name}_{from_ui}.pdf",
            title="Export Account Statement"
        )
        if not filepath: return

        try:
            pdf_ledger = []
            for t in self.all_ledger_rows:
                t_dict = dict(t)
                t_dict['date'] = self._format_date_for_ui(t['date'])
                pdf_ledger.append(t_dict)

            export_statement_pdf(self.selected_customer, from_ui, to_ui, pdf_ledger, self.opening_balance, filepath, is_debit=self.is_debit)
            messagebox.showinfo("Success", "Professional PDF report generated successfully!")
        except Exception as e:
            messagebox.showerror("Error", f"Could not save PDF: {str(e)}")

    def focus_first_field(self):
        self.cust_entry.entry.focus_set()
