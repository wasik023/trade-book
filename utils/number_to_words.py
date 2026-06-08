def number_to_words(n):
    n = int(n)
    if n == 0:
        return "Zero"

    ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
            "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
            "Seventeen", "Eighteen", "Nineteen"]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]

    def convert_below_1000(num):
        if num == 0:
            return ""
        elif num < 20:
            return ones[num]
        elif num < 100:
            return tens[num // 10] + (" " + ones[num % 10] if num % 10 != 0 else "")
        else:
            return ones[num // 100] + " Hundred" + (" " + convert_below_1000(num % 100) if (num % 100) != 0 else "")

    parts = []
    
    # Process Crores
    if n >= 10000000:
        crore_part = n // 10000000
        parts.append(convert_below_1000(crore_part) + " Crore")
        n %= 10000000
        
    # Process Lakhs
    if n >= 100000:
        lakh_part = n // 100000
        parts.append(convert_below_1000(lakh_part) + " Lakh")
        n %= 100000
        
    # Process Thousands
    if n >= 1000:
        thousand_part = n // 1000
        parts.append(convert_below_1000(thousand_part) + " Thousand")
        n %= 1000
    
    # Process remaining below 1000
    if n > 0:
        parts.append(convert_below_1000(int(n)))
        
    return " ".join(parts).strip() + " Only"
