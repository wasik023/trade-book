# ui/customer_form.py
import tkinter as tk
from tkinter import ttk, messagebox
from config import COLORS, FONTS
from modules.customers import (
    add_customer, update_customer, get_customer_by_id, get_customer_by_name
)
from modules.transactions import add_transaction


class CustomerForm(tk.Toplevel):
    """
    Modal popup for adding a new customer or editing an existing one.
    Pass customer_id to open in edit mode, leave None for add mode.
    Pass on_save callback so the parent list refreshes after save.
    """

    def __init__(self, parent, on_save=None, customer_id=None):
        super().__init__(parent)
        self.on_save = on_save
        self.customer_id = customer_id
        self.is_edit = customer_id is not None
        
        self.mode = getattr(parent.winfo_toplevel(), 'mode', 'credit')
        title_prefix = "Vendor" if self.mode == 'debit' else "Customer"

        self.title(f"Edit {title_prefix}" if self.is_edit else f"Add New {title_prefix}")
        self.resizable(False, False)
        self.configure(bg=COLORS["bg_secondary"])

        # Lock focus on this popup (modal behavior)
        self.grab_set()
        self.transient(parent)

        self._build_ui()
        self._bind_shortcuts()
        self._center_window(420, 560)
        
        # Focus ID field on start as requested
        self.after(100, lambda: self.id_entry.focus_set())

        # If editing, load existing data into fields
        if self.is_edit:
            self._load_existing()

    def _build_ui(self):
        header = tk.Frame(self, bg=COLORS["accent"], padx=20, pady=14)
        header.pack(fill="x")
        title_prefix = "Vendor" if self.mode == 'debit' else "Customer"
        tk.Label(
            header,
            text=f"Edit {title_prefix}" if self.is_edit else f"Add New {title_prefix}",
            font=FONTS["heading"],
            bg=COLORS["accent"],
            fg=COLORS["text_primary"]
        ).pack(anchor="w")

        # ── Form body ────────────────────────────────────────
        body = tk.Frame(self, bg=COLORS["bg_secondary"], padx=24, pady=20)
        body.pack(fill="both", expand=True)

        # ID field
        id_label = "Vendor ID (optional)" if self.mode == 'debit' else "Customer ID (optional)"
        self._make_label(body, id_label)
        self.id_var = tk.StringVar()
        self.id_entry = self._make_entry(body, self.id_var)
        self.id_entry.pack(fill="x", pady=(0, 12))
        
        if self.is_edit:
            self.id_entry.config(state="disabled")

        # Name field
        name_label = "Vendor Name *" if self.mode == 'debit' else "Customer Name *"
        self._make_label(body, name_label)
        self.name_var = tk.StringVar()
        self.name_entry = self._make_entry(body, self.name_var)
        self.name_entry.pack(fill="x", pady=(0, 12))

        # City field
        self._make_label(body, "City *")
        self.city_var = tk.StringVar()
        self.city_entry = self._make_entry(body, self.city_var)
        self.city_entry.pack(fill="x", pady=(0, 12))

        # Phone field
        self._make_label(body, "Phone (optional)")
        self.phone_var = tk.StringVar()
        self.phone_entry = self._make_entry(body, self.phone_var)
        self.phone_entry.pack(fill="x", pady=(0, 12))

        # Opening balance field
        self._make_label(body, "Opening Balance (optional)")
        self.balance_var = tk.StringVar(value="0")
        self.balance_entry = self._make_entry(body, self.balance_var)
        self.balance_entry.pack(fill="x", pady=(0, 12))

        # New Bill Amount field (Only for new customers)
        if not self.is_edit:
            self._make_label(body, "Current New Bill (optional)")
            self.bill_var = tk.StringVar(value="0")
            self.bill_entry = self._make_entry(body, self.bill_var)
            self.bill_entry.pack(fill="x", pady=(0, 20))
        else:
            self.bill_var = None

        # ── Buttons ──────────────────────────────────────────
        btn_row = tk.Frame(body, bg=COLORS["bg_secondary"])
        btn_row.pack(fill="x")

        tk.Button(
            btn_row,
            text="Cancel",
            font=FONTS["heading"], # Bigger font
            bg=COLORS["bg_card"],
            fg=COLORS["text_secondary"],
            relief="flat",
            padx=30, pady=12, # Bigger padding
            cursor="hand2",
            command=self.destroy
        ).pack(side="right", padx=(8, 0))

        btn_text = "Save Changes (Ctrl+S)" if self.is_edit else ("Save Vendor (Ctrl+S)" if self.mode == 'debit' else "Save Customer (Ctrl+S)")
        tk.Button(
            btn_row,
            text=btn_text,
            font=FONTS["heading"], # Bigger font
            bg=COLORS["accent"],
            fg=COLORS["text_primary"],
            relief="flat",
            padx=30, pady=12, # Bigger padding
            cursor="hand2",
            command=self._save
        ).pack(side="right")

        if not self.is_edit:
            tk.Button(
                btn_row,
                text="Save & Add Bill",
                font=FONTS["heading"], # Bigger font
                bg=COLORS["success"],
                fg=COLORS["text_primary"],
                relief="flat",
                padx=30, pady=12, # Bigger padding
                cursor="hand2",
                command=lambda: self._save(add_bill=True)
            ).pack(side="right", padx=8)

    def _bind_shortcuts(self):
        # Enter to move to next field
        self.bind("<Return>", self._focus_next)
        # Ctrl + S to Save
        self.bind("<Control-s>", lambda e: self._save())
        self.bind("<Control-S>", lambda e: self._save())

    def _focus_next(self, event=None):
        """Move focus to the next field in sequence. If at the end, do nothing or save."""
        widgets = []
        # ID -> Name -> City -> Phone -> Balance -> Bill
        potential = [self.id_entry, self.name_entry, self.city_entry, self.phone_var_entry if hasattr(self, 'phone_var_entry') else self.phone_entry, self.balance_entry]
        if not self.is_edit:
            potential.append(self.bill_entry)
        
        widgets = []
        for w in potential:
            if w.winfo_exists() and w.cget("state") != "disabled":
                widgets.append(w)
        
        curr = self.focus_get()
        if curr in widgets:
            idx = widgets.index(curr)
            if idx < len(widgets) - 1:
                widgets[idx+1].focus_set()
                return "break"
        return "break"

    def _get_suggestion(self, name, city):
        """Construct a suggested unique name."""
        base_suggestion = f"{name} {city}"
        suggestion = base_suggestion
        counter = 2
        while get_customer_by_name(suggestion):
            suggestion = f"{base_suggestion} {counter}"
            counter += 1
        return suggestion

    def _accept_suggestion(self, suggestion):
        self.name_var.set(suggestion)
        self.suggestion_frame.pack_forget()

    def _make_label(self, parent, text):
        tk.Label(
            parent,
            text=text,
            font=FONTS["small"],
            bg=COLORS["bg_secondary"],
            fg=COLORS["text_secondary"]
        ).pack(anchor="w", pady=(0, 4))

    def _make_entry(self, parent, textvariable):
        return tk.Entry(
            parent,
            textvariable=textvariable,
            font=FONTS["body"],
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            insertbackground=COLORS["text_primary"],  # cursor color
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent"]
        )

    def _load_existing(self):
        """Populate fields when editing an existing customer."""
        customer = get_customer_by_id(self.customer_id)
        if not customer:
            messagebox.showerror("Error", "Customer not found.")
            self.destroy()
            return
        self.id_var.set(str(customer['id']))
        self.name_var.set(customer['name'])
        self.city_var.set(customer['city'])
        self.phone_var.set(customer['phone'] or '')
        self.balance_var.set(str(customer['opening_balance']))

    def _save(self, add_bill=False):
        """Validate inputs then call the appropriate module function."""
        id_str  = self.id_var.get().strip()
        name    = self.name_var.get().strip()
        city    = self.city_var.get().strip()
        phone   = self.phone_var.get().strip()
        balance_str = self.balance_var.get().strip()

        if not name or not city:
            messagebox.showerror("Required Fields", "Name and City are required.")
            return

        # Check for duplicate name if adding new or renaming
        if not self.is_edit:
            existing = get_customer_by_name(name)
            if existing:
                suggestion = self._get_suggestion(name, city)
                
                # Show suggestion frame
                if not hasattr(self, 'suggestion_frame'):
                    self.suggestion_frame = tk.Frame(self, bg="#FFF3E0", padx=10, pady=8)
                    self.suggestion_label = tk.Label(
                        self.suggestion_frame, text="", font=FONTS["small"],
                        bg="#FFF3E0", fg="#E65100", wraplength=380, justify="left"
                    )
                    self.suggestion_label.pack(side="left")
                    self.accept_btn = tk.Button(
                        self.suggestion_frame, text="Use Suggestion", font=FONTS["small"],
                        bg="#FFE0B2", relief="flat", padx=6, pady=2,
                        command=lambda: self._accept_suggestion(suggestion)
                    )
                    self.accept_btn.pack(side="right")
                
                self.suggestion_label.config(text=f"Note: '{name}' already exists.\nTry: '{suggestion}'?")
                self.accept_btn.config(command=lambda: self._accept_suggestion(suggestion))
                self.suggestion_frame.pack(fill="x", before=self.name_entry.master if hasattr(self, 'name_entry') else None) # Error prone, let's pack at top or bottom
                
                # Actually, let's just use a messagebox for simplicity and reliability in layout
                res = messagebox.askyesnocancel(
                    "Duplicate Name",
                    f"A customer named '{name}' already exists.\n\n"
                    f"Would you like to use the suggested name '{suggestion}' instead?\n\n"
                    f"Yes: Use suggestion\nNo: Keep '{name}' anyway\nCancel: Go back and edit",
                    icon='warning'
                )
                if res is True: # Yes
                    name = suggestion
                    self.name_var.set(name)
                elif res is None: # Cancel
                    return
                # If No, we proceed with the duplicate name

        customer_id_val = None
        if not self.is_edit and id_str:
            try:
                customer_id_val = int(id_str)
                if customer_id_val <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Invalid Input", "Customer ID must be a positive number.")
                return

        # Validate opening balance and bill amount
        try:
            balance = float(balance_str) if balance_str else 0.0
            bill_amount = float(self.bill_var.get().strip()) if (self.bill_var and self.bill_var.get().strip()) else 0.0
        except ValueError:
            messagebox.showerror("Invalid Input", "Balances and Bill amounts must be numbers.")
            return

        try:
            target_name = "Vendor" if self.mode == 'debit' else "Customer"
            if self.is_edit:
                update_customer(self.customer_id, name, city, phone, balance)
                msg = f"{target_name} updated successfully."
                new_id = self.customer_id
            else:
                new_id = add_customer(name, city, phone, balance, customer_id=customer_id_val)
                msg = f"{target_name} added successfully."
                
                # If a new bill amount was provided, add a transaction
                if bill_amount > 0:
                    add_transaction(
                        customer_id=new_id,
                        tx_type='credit',
                        amount=bill_amount,
                        comment="Initial Bill during registration"
                    )
                    msg += f"\nInitial bill of Rs. {bill_amount:,.2f} added."

            messagebox.showinfo("Saved", msg)
            
            if add_bill:
                # Transition to Add Bill screen
                main_win = self.winfo_toplevel()
                if hasattr(main_win, '_show_add_bill'):
                    # We need to find the ID if it wasn't provided (add_customer should return it)
                    # Currently add_customer in modules/customers.py returns execute() result, 
                    # which is rowcount or lastrowid depending on DB wrapper.
                    # Let's check modules/customers.py add_customer return value.
                    main_win._show_add_bill(customer_id=new_id)

            if self.on_save:
                self.on_save()   # Refresh parent list
            self.destroy()

        except ValueError as e:
            messagebox.showerror("Validation Error", str(e))

    def _center_window(self, w, h):
        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")