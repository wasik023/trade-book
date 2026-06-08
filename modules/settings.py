import db.database as db_core

def get_all_settings():
    """Returns a dictionary of all settings from current DB."""
    rows = db_core.fetch_all("SELECT key, value FROM settings")
    return {row['key']: row['value'] for row in rows}

def update_settings(settings_dict):
    """Update multiple settings across both credit and debit databases."""
    queries = []
    for key, value in settings_dict.items():
        queries.append((value, key))
    
    orig = db_core.get_db_mode()
    for m in ['credit', 'debit']:
        db_core.set_db_mode(m)
        db_core.execute_many("UPDATE settings SET value = ? WHERE key = ?", queries)
    db_core.set_db_mode(orig)
