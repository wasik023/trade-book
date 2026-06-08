# main.py
import sys
import os
import tkinter as tk
from tkinter import messagebox

# Standard path injection
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from db.database import initialize_database, fetch_one, get_base_path
from ui.dashboard import DashboardWindow
from ui.activation_window import ActivationWindow
from utils.license_util import verify_license
from utils.recovery import RecoveryService

def handle_recovery_check():
    """
    Checks if local database exists. If not, searches for backups on other drives
    to survive a system re-installation.
    """
    db_dir = get_base_path()
    primary_db = os.path.join(db_dir, 'khata_credit.db')
    
    # If primary DB is missing (fresh install/re-install)
    if not os.path.exists(primary_db):
        service = RecoveryService(db_dir)
        backups = service.discover_backups()
        
        if backups:
            # We found some data! Ask user to restore
            latest = backups[0] # Take most recent
            root = tk.Tk()
            root.withdraw()
            ans = messagebox.askyesno(
                "Data Recovery Found",
                f"We found a database backup on Drive {latest['drive']} from {latest['date']}.\n\n"
                "Would you like to restore your previous data?",
                parent=root
            )
            if ans:
                service.restore_from_path(latest['path'])
                messagebox.showinfo("Success", "Data restored successfully!", parent=root)
            root.destroy()

def main():
    # 0. Check for data recovery before initializing folders
    handle_recovery_check()
    
    # 1. Ensure DB and tables exist
    initialize_database()
    
    # 2. Check current license status
    license_row = fetch_one("SELECT value FROM settings WHERE key = 'license_key'")
    stored_key = license_row['value'] if license_row else None
    
    # 3. If no valid license, show activation screen
    if not verify_license(stored_key):
        activation = ActivationWindow()
        activation.mainloop()
        
        # After activation window closes, re-check license
        license_row = fetch_one("SELECT value FROM settings WHERE key = 'license_key'")
        stored_key = license_row['value'] if license_row else None
        
        # If still not valid (user closed window without activating), exit
        if not verify_license(stored_key):
            sys.exit()

    # 4. Launch main app
    app = DashboardWindow()
    app.mainloop()
    
    # 5. After window closed, trigger high-speed mirroring for offline safety
    #    (Survives future system reinstall)
    try:
        service = RecoveryService(get_base_path())
        service.perform_mirroring()
    except Exception as e:
        print(f"Mirroring failed: {e}")


if __name__ == '__main__':
    main()