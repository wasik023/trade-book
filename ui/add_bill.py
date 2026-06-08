# ui/add_bill.py
import tkinter as tk
from tkinter import messagebox
from datetime import date
from config import COLORS, FONTS
from modules.customers import (
    get_all_customers,
    get_customer_by_id,
    get_customer_balance,
    get_customer_names_for_autocomplete
)
from modules.transactions import add_transaction, update_transaction, get_transaction_by_id
from ui.autocomplete_entry import AutocompleteEntry
from utils.number_to_words import number_to_words


class AddBill(tk.Frame):
    """
    Add New Bill screen.
    Shopkeeper picks a customer (with autocomplete), sees their
    current balance, enters a bill amount and optional comment,
    then saves.
    """

    def __init__(self, parent, edit_tx_id=None, customer_id=None):
        super().__init__(parent, bg=COLORS["bg_primary"])
        self.win = self.winfo_toplevel()
        self.is_debit = hasattr(self.win, 'mode') and self.win.mode == 'debit'
        self.edit_tx_id = edit_tx_id
        self.original_amount = 0
        self.pre_customer_id = customer_id
        self._selected_customer = None   # will hold the full row
        self._build_ui()
        self._bind_shortcuts()
        
        if self.edit_tx_id:
            self._load_edit_data()
        elif self.pre_customer_id:
            self._pre_select_customer()

    def _load_edit_data(self):
        tx = get_transaction_by_id(self.edit_tx_id)
        if tx:
            self._selected_customer = {'id': tx['customer_id'], 'name': tx['customer_name']}
            self.name_entry.set(f"{tx['customer_id']} - {tx['customer_name']}")
            self.name_entry.entry.config(state='disabled')
            self.amount_var.set(str(tx['amount']))
            self.date_var.set(tx['date'])
            self.comment_var.set(tx['comment'] or "")
            self.original_amount = tx['amount']
            self.balance_label.config(text=f"Editing ID: {self.edit_tx_id}", fg=COLORS["accent"])
            self.customer_hint.config(text="Customer selection disabled during edit", fg=COLORS["text_secondary"])
            self._update_delta_label()

    def _pre_select_customer(self):
        cust = get_customer_by_id(self.pre_customer_id)
        if cust:
            display_str = f"{cust['name']} - {cust['id']}"
            self.name_entry.set(display_str)
            self._on_customer_selected(display_str)
            # Focus the amount field instead of the name field
            self.after(200, lambda: self.amount_entry.focus_set())

    def _build_ui(self):

        # ── Page title ────────────────────────────────────────
        topbar = tk.Frame(self, bg=COLORS["bg_primary"], padx=24, pady=16)
        topbar.pack(fill="x")

        page_title = "Add Purchase Bill" if self.is_debit else "Add New Bill"
        if self.edit_tx_id:
            page_title = "Edit Purchase Bill" if self.is_debit else "Edit Bill"
            
        tk.Label(
            topbar,
            text=page_title,
            font=FONTS["title"],
            bg=COLORS["bg_primary"],
            fg=COLORS["text_primary"]
        ).pack(side="left")

        # ── Centered form card ────────────────────────────────
        outer = tk.Frame(self, bg=COLORS["bg_primary"])
        outer.pack(fill="both", expand=True)

        card = tk.Frame(
            outer,
            bg=COLORS["bg_secondary"],
            padx=32, pady=28
        )
        card.place(relx=0.5, rely=0.5, anchor="center", width=480)

        # ── Customer/Vendor name with autocomplete ───────────────────
        label_text = "Vendor Name" if self.is_debit else "Customer Name"
        self._form_label(card, label_text)

        names = get_customer_names_for_autocomplete()
        self.name_entry = AutocompleteEntry(
            card,
            values=names,
            on_select=self._on_customer_selected,
            enforce_selection=True,
            width=40
        )
        self.name_entry.pack(fill="x", pady=(0, 4))

        # Hint below the entry
        hint_text = "Search by Vendor ID or Name" if self.is_debit else "Search by Customer ID or Name"
        self.customer_hint = tk.Label(
            card,
            text=hint_text,
            font=FONTS["small"],
            bg=COLORS["bg_secondary"],
            fg=COLORS["text_secondary"]
        )
        self.customer_hint.pack(anchor="w", pady=(0, 16))

        # ── Current balance display ───────────────────────────
        balance_row = tk.Frame(card, bg=COLORS["bg_card"], pady=12, padx=16)
        balance_row.pack(fill="x", pady=(0, 20))

        tk.Label(
            balance_row,
            text="Current Balance",
            font=FONTS["small"],
            bg=COLORS["bg_card"],
            fg=COLORS["text_secondary"]
        ).pack(side="left")

        self.balance_label = tk.Label(
            balance_row,
            text="—",
            font=FONTS["heading"],
            bg=COLORS["bg_card"],
            fg=COLORS["text_secondary"]
        )
        self.balance_label.pack(side="right")

        # ── Bill amount ───────────────────────────────────────
        self._form_label(card, "Bill Amount (Rs.)")
        self.amount_var = tk.StringVar()
        self.amount_entry = tk.Entry(
            card,
            textvariable=self.amount_var,
            font=FONTS["heading"],
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            insertbackground=COLORS["text_primary"],
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent"],
            justify="right"
        )
        self.amount_entry.pack(fill="x", ipady=8, pady=(0, 4))
        
        self.delta_label = tk.Label(
            card,
            text="",
            font=("Segoe UI", 10, "bold"),
            bg=COLORS["bg_secondary"]
        )
        self.delta_label.pack(anchor="e", pady=(0, 4))

        self.amount_words_label = tk.Label(
            card,
            text="",
            font=("Segoe UI", 10, "italic"),
            bg=COLORS["bg_secondary"],
            fg=COLORS["accent"]
        )
        self.amount_words_label.pack(anchor="w", pady=(0, 12))
        self.amount_var.trace_add("write", lambda *args: self._update_amount_words())

        # ── Bill date ─────────────────────────────────────────
        self._form_label(card, "Date")
        date_row = tk.Frame(card, bg=COLORS["bg_secondary"])
        date_row.pack(fill="x", pady=(0, 16))

        self.date_var = tk.StringVar(value=date.today().strftime('%Y-%m-%d'))
        self.date_entry = tk.Entry(
            date_row,
            textvariable=self.date_var,
            font=FONTS["body"],
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            insertbackground=COLORS["text_primary"],
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent"],
            width=16
        )
        self.date_entry.pack(side="left", ipady=6)

        tk.Label(
            date_row,
            text="  YYYY-MM-DD",
            font=FONTS["small"],
            bg=COLORS["bg_secondary"],
            fg=COLORS["text_secondary"]
        ).pack(side="left")

        # ── Comment ───────────────────────────────────────────
        self._form_label(card, "Comment (optional)")
        self.comment_var = tk.StringVar()
        self.comment_entry = tk.Entry(
            card,
            textvariable=self.comment_var,
            font=FONTS["body"],
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            insertbackground=COLORS["text_primary"],
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent"]
        )
        self.comment_entry.pack(fill="x", ipady=6, pady=(0, 24))

        # ── Buttons ───────────────────────────────────────────
        btn_row = tk.Frame(card, bg=COLORS["bg_secondary"])
        btn_row.pack(fill="x")

        tk.Button(
            btn_row,
            text="Clear",
            font=FONTS["body"],
            bg=COLORS["bg_card"],
            fg=COLORS["text_secondary"],
            relief="flat",
            padx=20, pady=8,
            cursor="hand2",
            command=self._clear_form
        ).pack(side="right", padx=(8, 0))

        btn_text = "Save Purchase (Ctrl+S)" if self.is_debit else "Save Bill (Ctrl+S)"
        if self.edit_tx_id:
            btn_text = "Update Purchase (Ctrl+S)" if self.is_debit else "Update Bill (Ctrl+S)"
            
        tk.Button(
            btn_row,
            text=btn_text,
            font=FONTS["body"],
            bg=COLORS["danger"],
            fg=COLORS["text_primary"],
            relief="flat",
            padx=24, pady=8,
            cursor="hand2",
            command=self._save
        ).pack(side="right")

        # ── Success/Result Message ───────────────────────────
        self.result_label = tk.Label(
            card,
            text="",
            font=FONTS["body"],
            bg=COLORS["bg_secondary"],
            pady=10
        )
        self.result_label.pack(fill="x", pady=(10, 0))

    def _bind_shortcuts(self):
        # Sequential Enter navigation - name_entry Enter is handled by autocomplete widget
        # After valid selection, Enter moves to amount field
        def _name_entry_next(e):
            # Only move focus if the selection is valid AND the dropdown is closed
            if self.name_entry.is_selection_valid() and not self.name_entry.is_open():
                self.amount_entry.focus_set()
                return "break"
        self.name_entry.entry.bind("<Return>", _name_entry_next, add="+")
        self.amount_entry.bind("<Return>", lambda e: self.date_entry.focus_set())
        self.date_entry.bind("<Return>", lambda e: self.comment_entry.focus_set())
        self.comment_entry.bind("<Return>", lambda e: self._save())

        # Ctrl + S to Save
        for entry in [self.name_entry.entry, self.amount_entry, self.date_entry, self.comment_entry]:
            entry.bind("<Control-s>", lambda e: self._save())
            entry.bind("<Control-S>", lambda e: self._save())

    def _form_label(self, parent, text):
        tk.Label(
            parent,
            text=text,
            font=FONTS["small"],
            bg=COLORS["bg_secondary"],
            fg=COLORS["text_secondary"]
        ).pack(anchor="w", pady=(0, 4))
        
    def _update_amount_words(self):
        val = self.amount_var.get().strip()
        try:
            num = float(val)
            if num > 0:
                self.amount_words_label.config(text=number_to_words(num))
            else:
                self.amount_words_label.config(text="")
        except ValueError:
            self.amount_words_label.config(text="")
            
        if self.edit_tx_id:
            self._update_delta_label()

    def _update_delta_label(self):
        if not self.edit_tx_id: return
        val = self.amount_var.get().strip()
        try:
            curr = float(val)
            diff = curr - self.original_amount
            if diff == 0:
                self.delta_label.config(text="", fg=COLORS["text_secondary"])
            else:
                sign = "+" if diff > 0 else ""
                color = COLORS["success"] if diff > 0 else COLORS["danger"]
                self.delta_label.config(text=f"ADJUSTMENT: {sign}{diff:,.2f}", fg=color)
        except:
            self.delta_label.config(text="")


    def _on_customer_selected(self, selection_str):
        """
        Called by AutocompleteEntry when user picks a customer.
        selection_str format: "ID - Name"
        """
        if not selection_str or " - " not in selection_str:
            self._selected_customer = None
            self.customer_hint.config(text="Customer not found", fg=COLORS["danger"])
            self.balance_label.config(text="—", fg=COLORS["text_secondary"])
            return
            
        try:
            cust_id_str = selection_str.split(" - ")[-1]
            cust_id = int(cust_id_str)
        except (ValueError, IndexError):
            self._selected_customer = None
            return

        match = get_customer_by_id(cust_id)

        if match:
            self._selected_customer = match
            self.name_entry.set(f"{match['name']} - {match['id']}") # Show full name and ID
            balance = get_customer_balance(match['id'])

            self.customer_hint.config(
                text=f"ID: {match['id']}  |  {match['city']}  |  Phone: {match['phone'] or '—'}",
                fg=COLORS["text_secondary"]
            )
            self.balance_label.config(
                text=f"Rs. {balance:,.2f}",
                fg=COLORS["danger"] if balance > 0 else COLORS["success"]
            )
        else:
            self._selected_customer = None
            self.customer_hint.config(
                text="Customer not found",
                fg=COLORS["danger"]
            )
            self.balance_label.config(
                text="—",
                fg=COLORS["text_secondary"]
            )

    def _save(self):
        """Validate then post the credit transaction."""

        # Must have a customer selected
        if not self._selected_customer:
            messagebox.showwarning("Missing", "Please select a valid customer from the dropdown suggestions.")
            return

        # Validate amount
        amount_str = self.amount_var.get().strip()
        if not amount_str:
            messagebox.showwarning("Missing", "Please enter a bill amount.")
            return
        try:
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Amount", "Amount must be a positive number.")
            return

        # Validate date
        tx_date_raw = self.date_var.get().strip()
        try:
            from utils.date_utils import parse_date_robust
            tx_date = parse_date_robust(tx_date_raw)
            self.date_var.set(tx_date) # Normalize for UI/DB
        except ValueError:
            messagebox.showerror("Invalid Date", "Please enter a valid date (e.g., 25-03-24 or 2024-03-25)")
            return

        comment = self.comment_var.get().strip()

        try:
            if self.edit_tx_id:
                update_transaction(
                    tx_id=self.edit_tx_id,
                    amount=amount,
                    comment=comment,
                    tx_date=tx_date
                )
                msg = f"SUCCESS: Bill updated."
            else:
                add_transaction(
                    customer_id=self._selected_customer['id'],
                    tx_type='credit',
                    amount=amount,
                    comment=comment,
                    tx_date=tx_date
                )
                msg = f"SUCCESS: Bill of Rs. {amount:,.2f} added."

            # Show updated balance after saving
            new_balance = get_customer_balance(self._selected_customer['id'])

            # Show success inline instead of messagebox
            self.result_label.config(
                text=f"SUCCESS: Bill of Rs. {amount:,.2f} added.\nNew Balance: Rs. {new_balance:,.2f}",
                fg=COLORS["success"]
            )
            
            # Clear fields after a short delay or immediately
            self.name_entry.clear()
            self.amount_var.set("")
            self.comment_var.set("")
            self._selected_customer = None
            self.balance_label.config(text="—", fg=COLORS["text_secondary"])
            self.focus_first_field()

        except ValueError as e:
            self.result_label.config(text=f"ERROR: {str(e)}", fg=COLORS["danger"])

    def _clear_form(self):
        """Reset all fields for the next entry."""
        self.name_entry.clear()
        self.amount_var.set("")
        self.comment_var.set("")
        self.date_var.set(date.today().strftime('%Y-%m-%d'))
        self._selected_customer = None
        self.customer_hint.config(
            text="Search by Customer ID or Name",
            fg=COLORS["text_secondary"]
        )
        self.balance_label.config(
            text="—",
            fg=COLORS["text_secondary"]
        )
        self.result_label.config(text="")
        self.focus_first_field()

    def focus_first_field(self):
        self.name_entry.entry.focus_set()