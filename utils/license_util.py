# utils/license_util.py
import subprocess
import hashlib
import platform

# A secret salt to make your keys unique to your business.
SALT = "KHATA_BOOK_V1_2024"

def get_hwid():
    """Retrieves a unique Hardware ID (Motherboard UUID) from Windows."""
    try:
        # Get motherboard UUID via wmic
        cmd = 'wmic csproduct get uuid'
        output = subprocess.check_output(cmd, shell=True).decode().split('\n')
        # Format: UUID <newline> 1B7ECA39-...
        for line in output:
            stripped = line.strip()
            if stripped and "UUID" not in stripped:
                return stripped
    except Exception:
        pass
    
    # Fallback: Node ID (MAC address based) if wmic fails on very old systems
    import uuid
    return str(uuid.getnode())

def generate_full_key(hwid):
    """Generates a 16-character license key based on the HWID."""
    # Combine HWID with SALT and hash it
    raw_hash = hashlib.sha256((hwid + SALT).encode()).hexdigest().upper()
    
    # Format into a readable 16-char key (e.g., A1B2-C3D4-E5F6-G7H8)
    parts = [raw_hash[i:i+4] for i in range(0, 16, 4)]
    return "-".join(parts)

def verify_license(stored_key):
    """Checks if the stored key matches the current system's HWID."""
    if not stored_key:
        return False
        
    current_hwid = get_hwid()
    expected_key = generate_full_key(current_hwid)
    
    return stored_key.upper().strip() == expected_key
