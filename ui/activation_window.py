# ui/activation_window.py
import tkinter as tk
from tkinter import messagebox
from config import COLORS, FONTS
from utils.license_util import get_hwid, verify_license
from db.database import execute, initialize_database

class ActivationWindow(tk.Tk):
    """
    A standalone activation screen for unlicensed systems.
    """
    def __init__(self):
        super().__init__()
        self.title("TradeBook - Product Activation Required")
        self.geometry("500x450")
        self.configure(bg=COLORS["bg_primary"])
        self.resizable(False, False)
        
        # Center horizontally and vertically
        self.eval('tk::PlaceWindow . center')
        
        self._build_ui()

    def _build_ui(self):
        # Header
        header_frame = tk.Frame(self, bg=COLORS["bg_secondary"], pady=20)
        header_frame.pack(fill="x")
        
        tk.Label(
            header_frame,
            text="🔒 Product Activation Required",
            font=("Segoe UI", 16, "bold"),
            bg=COLORS["bg_secondary"],
            fg=COLORS["accent"]
        ).pack()
        
        tk.Label(
            header_frame,
            text="Please provide your Machine ID to activate your license.",
            font=FONTS["small"],
            bg=COLORS["bg_secondary"],
            fg=COLORS["text_secondary"]
        ).pack()

        # Body
        content = tk.Frame(self, bg=COLORS["bg_primary"], padx=40, pady=20)
        content.pack(fill="both", expand=True)

        # 1. Machine ID Display
        tk.Label(
            content, text="YOUR MACHINE ID:", font=("Segoe UI", 8, "bold"),
            bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]
        ).pack(anchor="w", pady=(0, 5))
        
        self.hwid_var = tk.StringVar(value=get_hwid())
        hwid_entry = tk.Entry(
            content, textvariable=self.hwid_var, font=("Courier", 11),
            bg=COLORS["bg_card"], fg=COLORS["success"], relief="flat",
            highlightthickness=1, highlightbackground=COLORS["border"],
            state="readonly", justify="center"
        )
        hwid_entry.pack(fill="x", ipady=8, pady=(0, 20))

        # Instructions
        tk.Label(
            content,
            text="Tell the owner your Machine ID. They will give you an Activation Key.",
            font=FONTS["small"], bg=COLORS["bg_primary"], fg=COLORS["text_secondary"],
            wraplength=420, justify="center"
        ).pack(pady=(0, 25))

        # 2. Key Input
        tk.Label(
            content, text="ENTER ACTIVATION KEY:", font=("Segoe UI", 8, "bold"),
            bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]
        ).pack(anchor="w", pady=(0, 5))
        
        self.key_var = tk.StringVar()
        self.key_entry = tk.Entry(
            content, textvariable=self.key_var, font=("Courier", 14, "bold"),
            bg=COLORS["bg_card"], fg=COLORS["text_primary"], relief="flat",
            highlightthickness=1, highlightbackground=COLORS["border"],
            insertbackground=COLORS["text_primary"], justify="center"
        )
        self.key_entry.pack(fill="x", ipady=10, pady=(0, 30))
        self.key_entry.focus_set()

        # Buttons
        tk.Button(
            content,
            text="ACTIVATE NOW",
            font=("Segoe UI", 10, "bold"),
            bg=COLORS["success"],
            fg=COLORS["text_primary"],
            relief="flat",
            padx=30, pady=12,
            cursor="hand2",
            command=self._activate
        ).pack(fill="x", pady=(0, 20))

        # Developer Branding
        tk.Label(
            content,
            text="Made by Wasik Rehman | +92 3325909293",
            font=("Segoe UI", 9, "italic"),
            bg=COLORS["bg_primary"],
            fg=COLORS["text_secondary"]
        ).pack()

    def _activate(self):
        key = self.key_var.get().strip().upper()
        if not key:
            messagebox.showerror("Error", "Please enter your license key.")
            return
            
        if verify_license(key):
            # Save valid key to BOTH databases
            from db.database import set_db_mode
            initialize_database() # Ensure DB exists
            
            for mode in ['credit', 'debit']:
                set_db_mode(mode)
                execute("UPDATE settings SET value = ? WHERE key = 'license_key'", (key,))
                # Also store the hardware_id we validated against for future reference
                execute("UPDATE settings SET value = ? WHERE key = 'hardware_id'", (get_hwid(),))
            
            messagebox.showinfo("Success", "Product successfully activated! The app will now launch.")
            self.destroy()
            # The main caller will continue to launch the dashboard
        else:
            messagebox.showerror("Invalid Key", "The key you entered is incorrect for this machine.")
