# utils/recovery.py
import os
import shutil
import logging
import sqlite3
import sys
import datetime

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def get_available_drives():
    """Returns a list of available drive letters (D:, E:, etc.) except C:"""
    import string
    drives = []
    # Simplified drive detection for Windows Pentium 4 compatibility
    for letter in string.ascii_uppercase:
        if letter == 'C': continue
        drive = f"{letter}:\\"
        if os.path.exists(drive):
            drives.append(drive)
    return drives

class RecoveryService:
    """
    Handles Multi-Drive Mirroring and Auto-Discovery for Data Recovery. 
    Ideal for offline Pentium 4 machines.
    """
    BACKUP_FOLDER_NAME = ".TradeBook_Recovery"

    def __init__(self, source_db_dir):
        self.source_db_dir = source_db_dir
        self.backup_drives = get_available_drives()

    def perform_mirroring(self, target_drive=None):
        """
        Copies all .db files from source to available backup drives.
        If target_drive is provided, only mirrors to that specific drive.
        """
        drives_to_mirror = [target_drive] if target_drive else self.backup_drives
        
        if not drives_to_mirror:
            logging.warning("No secondary drives found for mirroring.")
            return False

        success = False
        for drive in drives_to_mirror:
            if not os.path.exists(drive):
                logging.error(f"Target drive {drive} does not exist.")
                continue

            target_dir = os.path.join(drive, self.BACKUP_FOLDER_NAME)
            try:
                os.makedirs(target_dir, exist_ok=True)
                # Copy all .db files
                for filename in os.listdir(self.source_db_dir):
                    if filename.endswith(".db"):
                        src_path = os.path.join(self.source_db_dir, filename)
                        dest_path = os.path.join(target_dir, filename)
                        shutil.copy2(src_path, dest_path)
                        # Also attempt to copy WAL files if they exist
                        for ext in ['-wal', '-shm']:
                            if os.path.exists(src_path + ext):
                                shutil.copy2(src_path + ext, dest_path + ext)
                logging.info(f"Mirroring successful to {target_dir}")
                success = True
            except Exception as e:
                logging.error(f"Mirroring failed for drive {drive}: {e}")
        
        return success

    def discover_backups(self):
        """Scans all available drives for existing TradeBook recovery folders."""
        backups_found = []
        for drive in self.backup_drives:
            target_dir = os.path.join(drive, self.BACKUP_FOLDER_NAME)
            if os.path.exists(target_dir):
                # Verify that at least one .db file exists
                if any(f.endswith(".db") for f in os.listdir(target_dir)):
                    # Get metadata (most recent file date)
                    latest_mtime = 0
                    for f in os.listdir(target_dir):
                        path = os.path.join(target_dir, f)
                        latest_mtime = max(latest_mtime, os.path.getmtime(path))
                    
                    backups_found.append({
                        "path": target_dir,
                        "drive": drive,
                        "date": datetime.datetime.fromtimestamp(latest_mtime).strftime('%Y-%m-%d %H:%M:%S')
                    })
        
        return backups_found

    def restore_from_path(self, backup_path):
        """Restores all .db files from backup_path into the source_db_dir."""
        try:
            os.makedirs(self.source_db_dir, exist_ok=True)
            for filename in os.listdir(backup_path):
                if filename.endswith(".db") or filename.endswith(".db-wal") or filename.endswith(".db-shm"):
                    src_file = os.path.join(backup_path, filename)
                    dest_file = os.path.join(self.source_db_dir, filename)
                    shutil.copy2(src_file, dest_file)
            logging.info(f"Restoration complete from {backup_path}")
            return True
        except Exception as e:
            logging.error(f"Restoration failed: {e}")
            return False

def check_and_perform_recovery():
    """
    Standalone helper to be called in main.py startup.
    If local DBs are missing, try to find recovery folders.
    """
    from db.database import get_base_path
    db_dir = get_base_path()
    
    # Check if we have the primary database
    primary_db = os.path.join(db_dir, 'khata_credit.db')
    if not os.path.exists(primary_db):
        service = RecoveryService(db_dir)
        backups = service.discover_backups()
        if backups:
            # We found data!
            return backups
    return None
