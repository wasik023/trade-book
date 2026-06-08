from datetime import datetime, date

def parse_date_robust(date_str):
    """
    Parses a date string into an ISO YYYY-MM-DD string.
    Supports:
    - DD-MM-YY, DD-MM-YYYY
    - DD/MM/YY, DD/MM/YYYY
    - DD.MM.YY, DD.MM.YYYY
    - YYYY-MM-DD
    """
    if not date_str or not isinstance(date_str, str):
        raise ValueError("Invalid date input")

    raw = date_str.strip().replace("/", "-").replace(".", "-").replace(" ", "-")
    
    # Try ISO YYYY-MM-DD first
    try:
        return date.fromisoformat(raw).strftime("%Y-%m-%d")
    except ValueError:
        pass

    # Try components
    parts = raw.split("-")
    if len(parts) == 3:
        d, m, y = parts
        try:
            # Handle DD-MM-YY and DD-MM-YYYY
            # Note: We assume if the first part is 4 digits, it might be YYYY-MM-DD which failed above
            if len(d) == 4:
                # This case is unlikely if fromisoformat failed, but just in case
                return date(int(d), int(m), int(y)).strftime("%Y-%m-%d")
            
            # Standard DD-MM-...
            day = int(d)
            month = int(m)
            year = int(y)
            
            if year < 100:
                year += 2000
            
            return date(year, month, day).strftime("%Y-%m-%d")
        except (ValueError, TypeError):
            pass

    # Final attempt: try common formats directly
    for fmt in ("%d-%m-%y", "%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue

    raise ValueError(f"Could not parse date: {date_str}")
