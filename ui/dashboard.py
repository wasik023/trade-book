# ui/dashboard.py
import tkinter as tk
from config import COLORS, FONTS
from ui.main_window import MainWindow
from ui.godown_manager import GodownWindow
from ui.invoice_window import InvoiceWindow
from ui.reporting_ui import ReportingWindow
from ui.settings_dialog import SettingsDialog
from modules.settings import get_all_settings
import db.database as db_core

class DashboardWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("TradeBook - Dashboard")
        self.configure(bg=COLORS["bg_primary"])
        db_core.set_db_mode('credit')
        self._center_window(700, 400)
        self.resizable(True, True) # Allow resizing if zoomed
        try:
            self.state('zoomed') # Maximize on Windows
        except:
            pass # Fallback for other OS
        self._build_ui()
        self._bind_shortcuts()
        self._update_shop_name()

    def _update_shop_name(self):
        orig = db_core.get_db_mode()
        db_core.set_db_mode('credit')
        try:
            settings = get_all_settings()
            shop_name = settings.get("shop_name", "TRADEBOOK")
            self.header_label.config(text=shop_name.upper())
        finally:
            db_core.set_db_mode(orig)

    def _bind_shortcuts(self):
        self.bind_all("<Control-a>", lambda e: self._open_credit_book())
        self.bind_all("<Control-A>", lambda e: self._open_credit_book())
        self.bind_all("<Control-b>", lambda e: self._open_debit_book())
        self.bind_all("<Control-B>", lambda e: self._open_debit_book())
        self.bind_all("<Control-g>", lambda e: self._open_godown_manager())
        self.bind_all("<Control-G>", lambda e: self._open_godown_manager())
        self.bind_all("<Control-r>", lambda e: self._open_reporting())
        self.bind_all("<Control-R>", lambda e: self._open_reporting())
        self.bind_all("<Control-i>", lambda e: self._open_invoice_window())
        self.bind_all("<Control-I>", lambda e: self._open_invoice_window())

    def _center_window(self, w, h):
        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

    def _build_ui(self):
        # Header Section
        header_frame = tk.Frame(self, bg=COLORS["bg_primary"])
        header_frame.pack(pady=(60, 40), fill="x")

        self.header_label = tk.Label(
            header_frame,
            text="TRADEBOOK",
            font=("Segoe UI", 52, "bold"),
            bg=COLORS["bg_primary"],
            fg=COLORS["accent"]
        )
        self.header_label.pack()

        tk.Label(
            header_frame,
            text="Premium POS & Bookkeeping Solution",
            font=("Segoe UI", 12),
            bg=COLORS["bg_primary"],
            fg=COLORS["accent"]
        ).pack()

        # Grid Container
        grid_container = tk.Frame(self, bg=COLORS["bg_primary"])
        grid_container.pack(expand=True)

        cards = [
            ("Credit Book", "👥", "#22D3EE", self._open_credit_book, "Ctrl+A"), # Neon Cyan
            ("Debit Book",  "📑", "#F472B6", self._open_debit_book, "Ctrl+B"), # Neon Pink
            ("Godown",      "📦", "#ADFA1D", self._open_godown_manager, "Ctrl+G"), # Neon Lime
            ("Reporting",   "📊", "#FB923C", self._open_reporting, "Ctrl+R"), # Bright Orange
            ("Invoicing",   "🧾", "#FACC15", self._open_invoice_window, "Ctrl+I"), # Vivid Yellow
            ("Settings",    "⚙️", "#A855F7", self._open_settings_dialog, ""),     # Electric Purple
        ]

        for i, (text, icon, color, cmd, shortcut) in enumerate(cards):
            row = i // 3
            col = i % 3
            card = HoverCard(grid_container, text, icon, color, cmd, shortcut)
            card.grid(row=row, column=col, padx=15, pady=15, sticky="nsew")
            grid_container.grid_columnconfigure(col, weight=1, minsize=200)

        # Footer
        footer_frame = tk.Frame(self, bg=COLORS["bg_primary"])
        footer_frame.pack(side="bottom", pady=20)
        
        tk.Label(
            footer_frame,
            text="Made by Wasik Rehman | +92 3325909293",
            font=("Segoe UI", 9),
            bg=COLORS["bg_primary"],
            fg=COLORS["text_secondary"]
        ).pack()

    def _open_credit_book(self):
        self.destroy()   # Close dashboard popup
        app = MainWindow(mode='credit')
        app.mainloop()

    def _open_debit_book(self):
        self.destroy()   # Close dashboard popup
        app = MainWindow(mode='debit')
        app.mainloop()

    def _open_godown_manager(self):
        self.destroy()
        app = GodownWindow()
        app.mainloop()

    def _open_reporting(self):
        self.destroy()
        app = ReportingWindow()
        app.mainloop()

    def _open_invoice_window(self):
        self.destroy()
        app = InvoiceWindow()
        app.mainloop()

    def _open_settings_dialog(self):
        SettingsDialog(self, on_save_callback=self._update_shop_name)

class HoverCard(tk.Canvas):
    def __init__(self, parent, text, icon, color, command, shortcut=""):
        super().__init__(parent, width=200, height=160, bg=COLORS["bg_primary"], highlightthickness=0, cursor="hand2")
        self.command = command
        self.color = color
        self.text = text
        self.icon = icon
        self.shortcut = shortcut
        
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", lambda e: self.command())
        
        self._draw(COLORS["bg_card"], COLORS["border"])

    def _draw_rounded_rect(self, x1, y1, x2, y2, r, **kwargs):
        points = [x1+r, y1, x1+r, y1, x2-r, y1, x2-r, y1, x2, y1, x2, y1+r, x2, y1+r, x2, y2-r, x2, y2-r, x2, y2, x2-r, y2, x2-r, y2, x1+r, y2, x1+r, y2, x1, y2, x1, y2-r, x1, y2-r, x1, y1+r, x1, y1+r, x1, y1]
        return self.create_polygon(points, **kwargs, smooth=True)

    def _draw(self, bg_color, border_color):
        self.delete("all")
        # Draw Rounded Rectangle Background
        self._draw_rounded_rect(5, 5, 195, 155, 25, fill=bg_color, outline=border_color, width=2)
        
        # Icon
        self.create_text(100, 55, text=self.icon, font=("Segoe UI", 32), fill=self.color)
        
        # Title
        self.create_text(100, 95, text=self.text, font=("Segoe UI", 13, "bold"), fill=COLORS["text_primary"])
        
        # Shortcut
        if self.shortcut:
            self.create_text(100, 120, text=self.shortcut, font=("Segoe UI", 8), fill=COLORS["text_secondary"])

    def _on_enter(self, e):
        self._draw(COLORS["bg_secondary"], self.color)

    def _on_leave(self, e):
        self._draw(COLORS["bg_card"], COLORS["border"])
