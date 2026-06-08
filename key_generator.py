# key_generator.py
import hashlib
import os

# MUST MATCH the salt in utils/license_util.py exactly
SALT = "KHATA_BOOK_V1_2024"

def generate_full_key(hwid):
    """Generates a 16-character license key based on the HWID."""
    hwid = hwid.strip().upper()
    if not hwid:
        return None
        
    # Combine HWID with SALT and hash it
    raw_hash = hashlib.sha256((hwid + SALT).encode()).hexdigest().upper()
    
    # Format into a readable 16-char key (e.g., A1B2-C3D4-E5F6-G7H8)
    parts = [raw_hash[i:i+4] for i in range(0, 16, 4)]
    return "-".join(parts)

def main():
    print("="*50)
    print("      TRADEBOOK - LICENSE KEY GENERATOR      ")
    print("      Made by Wasik Rehman | +92 3325909293 ")
    print("="*50)
    print("\nHow to use:")
    print("1. Ask the customer for their 'Machine ID'.")
    print("2. Enter it below to get their unique Activation Key.\n")
    
    while True:
        machine_id = input("Enter Machine ID (or 'q' to quit): ").strip()
        if machine_id.lower() == 'q':
            break
            
        key = generate_full_key(machine_id)
        if key:
            print(f"\n✅ SUCCESS!")
            print(f"Machine ID: {machine_id}")
            print(f"License Key: {key}")
            print("-" * 40)
        else:
            print("\n❌ Error: Machine ID cannot be empty.")
            
if __name__ == '__main__':
    main()
