# ui/settings_dialog.py
import tkinter as tk
from tkinter import messagebox
from config import COLORS, FONTS
from modules.settings import get_all_settings, update_settings
import db.database as db_core
from utils.recovery import RecoveryService, get_available_drives

class SettingsDialog(tk.Toplevel):
    def __init__(self, parent, on_save_callback=None):
        super().__init__(parent)
        self.title("App Settings")
        self.geometry("500x650") # Slightly larger
        self.configure(bg=COLORS["bg_secondary"])
        self.transient(parent)
        self.grab_set()
        self.on_save_callback = on_save_callback
        
        self._build_ui()
        self._center_window()

    def _center_window(self):
        self.update_idletasks()
        parent = self.master
        x = parent.winfo_x() + (parent.winfo_width() // 2) - 250
        y = parent.winfo_y() + (parent.winfo_height() // 2) - 325
        self.geometry(f"+{x}+{y}")

    def _build_ui(self):
        tk.Label(
            self, text="⚙️ Universal Settings", 
            font=("Segoe UI", 18, "bold"), 
            bg=COLORS["bg_secondary"], fg=COLORS["text_primary"]
        ).pack(pady=(20, 10))

        db_core.set_db_mode('credit')
        settings = get_all_settings()

        # ─── Form Fields ──────────────────────────────────────────────────────
        def create_field(label, current_val, is_pwd=False):
             tk.Label(self, text=label, font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(anchor="w", padx=40, pady=(10, 2))
             var = tk.StringVar(value=current_val)
             ent = tk.Entry(
                 self, textvariable=var, font=FONTS["body"], 
                 bg=COLORS["bg_card"], fg=COLORS["text_primary"], 
                 relief="flat", width=40, show="*" if is_pwd else ""
             )
             ent.pack(padx=40, ipady=8)
             return var

        self.name_var = create_field("Shop Name", settings.get("shop_name", "TRADEBOOK"))
        self.addr_var = create_field("Shop Address", settings.get("shop_address", ""))
        self.pwd_var = create_field("Reporting Password", settings.get("report_password", "1234"), is_pwd=True)

        # ─── Recovery Section ─────────────────────────────────────────────────
        tk.Frame(self, height=1, bg=COLORS["border"]).pack(fill="x", padx=40, pady=20)
        
        tk.Label(
            self, text="🛡️ Offline Data Safety (No Internet Required)",
            font=FONTS["heading"], bg=COLORS["bg_secondary"], fg=COLORS["text_primary"]
        ).pack(anchor="w", padx=40)
        
        self.drives = get_available_drives()
        status_text = f"Protected: Mirrored to {', '.join(self.drives)}" if self.drives else "⚠️ WARNING: No secondary drive (D:) found. Backup to USB recommended."
        status_color = COLORS["success"] if self.drives else COLORS["danger"]
        
        self.status_label = tk.Label(
            self, text=status_text, font=FONTS["small"],
            bg=COLORS["bg_secondary"], fg=status_color, wraplength=400
        )
        self.status_label.pack(anchor="w", padx=40, pady=(5, 10))

        # Drive selection row
        self.drive_container = tk.Frame(self, bg=COLORS["bg_secondary"])
        self.drive_container.pack(fill="x", padx=40, pady=5)
        
        tk.Label(self.drive_container, text="Select Drive:", font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(side="left")
        
        self.selected_drive = tk.StringVar()
        if self.drives: self.selected_drive.set(self.drives[0])
        
        self.drive_menu_widget = None
        self.refresh_btn = None
        self._draw_drive_selectors()

        # Action Buttons
        btn_frame = tk.Frame(self, bg=COLORS["bg_secondary"])
        btn_frame.pack(fill="x", padx=40, pady=10)

        tk.Button(
            btn_frame, text="Mirror to Selected Drive", font=FONTS["small"],
            bg="#2c3e50", fg=COLORS["text_primary"], relief="flat",
            padx=10, pady=5, cursor="hand2",
            command=self._mirror_selected
        ).pack(side="left", padx=(0, 10))

        tk.Button(
            btn_frame, text="Mirror to All Drives", font=FONTS["small"],
            bg=COLORS["bg_card"], fg=COLORS["text_primary"], relief="flat",
            padx=10, pady=5, cursor="hand2",
            command=self._manual_mirror
        ).pack(side="left")

        # ─── Save Button ──────────────────────────────────────────────────────
        tk.Button(
            self, text="Save & Apply Settings", font=FONTS["body"], 
            bg=COLORS["success"], fg=COLORS["text_primary"], 
            relief="flat", padx=40, pady=12, cursor="hand2",
            command=self._save
        ).pack(pady=30)

    def _draw_drive_selectors(self):
        if self.drive_menu_widget: self.drive_menu_widget.destroy()
        if self.refresh_btn: self.refresh_btn.destroy()

        self.drive_menu_widget = tk.OptionMenu(
            self.drive_container, self.selected_drive, 
            *(self.drives if self.drives else ["None Found"])
        )
        self.drive_menu_widget.config(bg=COLORS["bg_card"], fg=COLORS["text_primary"], relief="flat", highlightthickness=0)
        self.drive_menu_widget["menu"].config(bg=COLORS["bg_card"], fg=COLORS["text_primary"])
        self.drive_menu_widget.pack(side="left", padx=10)

        self.refresh_btn = tk.Button(
            self.drive_container, text="🔄 Refresh", font=("Segoe UI", 8),
            bg=COLORS["bg_card"], fg=COLORS["text_primary"], relief="flat",
            command=self._refresh_drives, cursor="hand2"
        )
        self.refresh_btn.pack(side="left")

    def _refresh_drives(self):
        self.drives = get_available_drives()
        if self.drives:
            if self.selected_drive.get() not in self.drives:
                self.selected_drive.set(self.drives[0])
            status_text = f"Protected: Mirrored to {', '.join(self.drives)}"
            status_color = COLORS["success"]
        else:
            self.selected_drive.set("None Found")
            status_text = "⚠️ WARNING: No secondary drive found. Backup to USB recommended."
            status_color = COLORS["danger"]
        
        self.status_label.config(text=status_text, fg=status_color)
        self._draw_drive_selectors()

    def _mirror_selected(self):
        drive = self.selected_drive.get()
        if not drive or drive == "None Found":
            messagebox.showwarning("Warning", "Please select a valid drive first.")
            return

        service = RecoveryService(db_core.get_base_path())
        if service.perform_mirroring(target_drive=drive):
            messagebox.showinfo("Success", f"Database successfully mirrored to {drive}!")
        else:
            messagebox.showerror("Error", f"Failed to mirror to {drive}. Check if it's still connected.")

    def _manual_mirror(self):
        service = RecoveryService(db_core.get_base_path())
        if service.perform_mirroring():
            messagebox.showinfo("Success", "Database successfully mirrored to all available drives!")
        else:
            messagebox.showwarning("Warning", "No suitable secondary drives or USBs found to mirror data.")

    def _save(self):
        new_settings = {
            "shop_name": self.name_var.get().strip() or "TRADEBOOK",
            "shop_address": self.addr_var.get().strip(),
            "report_password": self.pwd_var.get().strip() or "1234"
        }
        update_settings(new_settings)
        messagebox.showinfo("Success", "Settings updated successfully!")
        if self.on_save_callback:
            self.on_save_callback()
        self.destroy()

