# backend/core.py
import sqlite3
import os
import shutil
import logging
from datetime import datetime

class TradeBookBackend:
    """
    Modular Data Service Backend for TradeBook.
    Optimized for Pentium 4 and Offline environments.
    """
    def __init__(self, db_path):
        self.db_path = db_path
        self._ensure_db_exists()

    def _ensure_db_exists(self):
        if not os.path.exists(os.path.dirname(self.db_path)):
            os.makedirs(os.path.dirname(self.db_path), exist_ok=True)

    def get_connection(self):
        # Increased timeout for Pentium 4 / slow IO
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            # WAL mode is crucial for Pentium 4 to avoid UI locks
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=ON")
        except sqlite3.OperationalError:
            pass
        return conn

    def execute(self, query, params=()):
        """Execute a write query."""
        conn = self.get_connection()
        try:
            cursor = conn.execute(query, params)
            conn.commit()
            return cursor.lastrowid
        except Exception as e:
            logging.error(f"Backend Execute Error: {e}")
            raise
        finally:
            conn.close()

    def fetch_one(self, query, params=()):
        """Fetch a single record."""
        conn = self.get_connection()
        try:
            return conn.execute(query, params).fetchone()
        except Exception as e:
            logging.error(f"Backend FetchOne Error: {e}")
            raise
        finally:
            conn.close()

    def fetch_all(self, query, params=()):
        """Fetch all matching records."""
        conn = self.get_connection()
        try:
            return conn.execute(query, params).fetchall()
        except Exception as e:
            logging.error(f"Backend FetchAll Error: {e}")
            raise
        finally:
            conn.close()

    def create_snapshot(self, destination_path):
        """
        Creates a safe snapshot of the current database.
        Used by the Recovery Service.
        """
        try:
            # For SQLite, a simple copy is safe if in WAL mode or if we use backup API
            # but for Pentium 4, a simple shutil.copy2 is fastest if carefully timed.
            shutil.copy2(self.db_path, destination_path)
            # Also copy the WAL files if they exist
            for ext in ['-wal', '-shm']:
                ext_path = self.db_path + ext
                if os.path.exists(ext_path):
                    shutil.copy2(ext_path, destination_path + ext)
            return True
        except Exception as e:
            logging.error(f"Snapshot Error: {e}")
            return False
