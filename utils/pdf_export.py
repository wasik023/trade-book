# utils/pdf_export.py
from fpdf import FPDF
from datetime import datetime
import datetime as dt_mod
from config import APP_NAME
from db.database import fetch_all, set_db_mode, get_db_mode

def _get_shop_settings():
    """Helper to get shop name and address from database safely."""
    orig = get_db_mode()
    set_db_mode('credit')
    try:
        rows = fetch_all("SELECT key, value FROM settings WHERE key IN ('shop_name', 'shop_address')")
        s_dict = {r['key']: r['value'] for r in rows}
        res = (s_dict.get("shop_name", "TRADEBOOK"), s_dict.get("shop_address", ""))
    except:
        res = ("TRADEBOOK", "")
    finally:
        set_db_mode(orig)
    return res

class CreditBookPDF(FPDF):
    def __init__(self, shop_name, date_str, shop_address="", is_debit=False):
        super().__init__()
        self.shop_name = shop_name
        self.date_str = date_str
        self.shop_address = shop_address
        self.is_debit = is_debit

    def header(self):
        self.set_font('Arial', 'B', 16)
        self.cell(100, 8, self.shop_name.upper(), ln=False, align='L')
        self.set_font('Arial', '', 9)
        self.cell(0, 8, "TRADEBOOK - Made by Wasik Rehman | +92 3325909293", ln=True, align='R')
        if self.shop_address:
            self.set_font('Arial', '', 10)
            self.cell(100, 6, self.shop_address, ln=False, align='L')
        self.ln(8)
        self.set_line_width(0.5); self.line(10, self.get_y(), 200, self.get_y()); self.set_line_width(0.2); self.ln(6)
        self.set_font('Arial', 'B', 14)
        title = "DAILY DEBIT BOOK REPORT" if self.is_debit else "DAILY CREDIT BOOK REPORT"
        self.cell(0, 8, title, ln=True, align='C')
        self.set_font('Arial', '', 11)
        f_date = datetime.strptime(self.date_str, "%Y-%m-%d").strftime("%A, %d %B %Y")
        self.cell(0, 6, f"For Date: {f_date}", ln=True, align='C'); self.ln(8)

    def footer(self):
        self.set_y(-15); self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f"Page {self.page_no()} | {APP_NAME}", 0, 0, 'C')

def export_credit_book_pdf(date_str, rows, summary, filepath, is_debit=False):
    shop, addr = _get_shop_settings()
    title = "DEBIT BOOK (VENDORS)" if is_debit else "CREDIT BOOK (CUSTOMERS)"
    pdf = PremiumPDF(shop, title, date_str, addr)
    pdf.set_auto_page_break(auto=True, margin=25)
    pdf.add_page()
    
    # Summary Card
    pdf.set_fill_color(248, 250, 252)
    pdf.set_draw_color(226, 232, 240)
    pdf.rect(10, pdf.get_y(), 190, 20, 'FD')
    pdf.set_y(pdf.get_y() + 5)
    pdf.set_font('Arial', 'B', 9)
    pdf.set_text_color(100, 116, 139)
    pdf.set_x(15)
    pdf.cell(50, 5, "TOTAL RECORDS")
    pdf.set_x(75)
    pdf.cell(50, 5, "TOTAL BILLED/PURCH" if not is_debit else "TOTAL PURCHASES")
    pdf.set_x(140)
    pdf.cell(50, 5, "NET OUTSTANDING", align='R', ln=True)
    
    pdf.set_x(15)
    pdf.set_font('Arial', 'B', 12)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(50, 7, str(len(rows)))
    pdf.set_x(75)
    pdf.cell(50, 7, f"Rs. {summary['total_billed']:,.2f}")
    pdf.set_x(140)
    pdf.set_text_color(220, 38, 38)
    pdf.cell(50, 7, f"Rs. {sum(r['new_balance'] for r in rows):,.2f} ", align='R', ln=True)
    pdf.ln(10)

    # Table
    pdf.set_font('Arial', 'B', 9)
    pdf.set_fill_color(51, 65, 85)
    pdf.set_text_color(255, 255, 255)
    
    wds = [10, 45, 26, 26, 26, 26, 31]
    hdrs = ["#", "Account Name", "Opening", "New", "Total", "Paid/Rec", "Balance"]
    for w, h in zip(wds, hdrs): pdf.cell(w, 10, h, border=0, fill=True, align='C' if w < 30 else 'L')
    pdf.ln()
    
    pdf.set_font('Arial', '', 9)
    pdf.set_text_color(30, 41, 59)
    fill = False
    for i, r in enumerate(rows, 1):
        pdf.set_fill_color(248, 250, 252) if fill else pdf.set_fill_color(255, 255, 255)
        pdf.cell(wds[0], 8, str(i), border='B', align='C', fill=True)
        pdf.cell(wds[1], 8, " " + str(r['name'])[:25], border='B', fill=True)
        pdf.cell(wds[2], 8, f"{r['opening']:,.2f} ", border='B', align='R', fill=True)
        pdf.cell(wds[3], 8, f"{r['new_bill']:,.2f} ", border='B', align='R', fill=True)
        pdf.cell(wds[4], 8, f"{r['total']:,.2f} ", border='B', align='R', fill=True)
        pdf.cell(wds[5], 8, f"{r['received']:,.2f} ", border='B', align='R', fill=True)
        pdf.set_font('Arial', 'B', 9)
        pdf.cell(wds[6], 8, f"{r['new_balance']:,.2f} ", border='B', align='R', fill=True)
        pdf.set_font('Arial', '', 9)
        pdf.ln()
        fill = not fill
    pdf.output(filepath)

def export_statement_pdf(customer, from_date, to_date, ledger, opening_bal, filepath, is_debit=False):
    shop, addr = _get_shop_settings()
    title = f"{'VENDOR' if is_debit else 'CUSTOMER'} ACCOUNT STATEMENT"
    pdf = PremiumPDF(shop, title, f"{from_date} to {to_date}", addr)
    pdf.set_auto_page_break(auto=True, margin=25)
    pdf.add_page()
    
    # Customer Details Block
    pdf.set_fill_color(241, 245, 249)
    pdf.rect(10, pdf.get_y(), 190, 15, 'F')
    pdf.set_y(pdf.get_y() + 4)
    pdf.set_x(15)
    pdf.set_font('Arial', 'B', 11)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(100, 7, f"NAME: {customer['name']} (ID: {customer['id']})")
    pdf.set_font('Arial', '', 10)
    pdf.cell(0, 7, f"PHONE: {customer['phone'] or '-'}", align='R', ln=True)
    pdf.ln(10)
    
    # Table
    pdf.set_font('Arial', 'B', 9)
    pdf.set_fill_color(51, 65, 85)
    pdf.set_text_color(255, 255, 255)
    
    wds = [22, 22, 65, 25, 25, 31]
    hdrs = ["Date", "Type", "Description", "Debit(+)", "Credit(-)", "Balance"]
    for w, h in zip(wds, hdrs): pdf.cell(w, 10, h, border=0, fill=True, align='C' if w < 30 else 'L')
    pdf.ln()
    
    # Opening Balance Row
    pdf.set_fill_color(248, 250, 252)
    pdf.set_text_color(100, 116, 139)
    pdf.set_font('Arial', 'I', 9)
    pdf.cell(wds[0], 8, "-", border='B', align='C', fill=True)
    pdf.cell(wds[1], 8, "OPENING", border='B', align='C', fill=True)
    pdf.cell(wds[2], 8, " Balance Brought Forward", border='B', fill=True)
    pdf.cell(wds[3], 8, "-", border='B', align='C', fill=True)
    pdf.cell(wds[4], 8, "-", border='B', align='C', fill=True)
    pdf.set_font('Arial', 'B', 10)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(wds[5], 8, f"{opening_bal:,.2f} ", border='B', align='R', fill=True)
    pdf.ln()
    
    pdf.set_font('Arial', '', 9)
    fill = False
    for t in ledger:
        pdf.set_fill_color(248, 250, 252) if fill else pdf.set_fill_color(255, 255, 255)
        pdf.cell(wds[0], 8, str(t['date']), border='B', align='C', fill=True)
        pdf.cell(wds[1], 8, str(t['type']).upper(), border='B', align='C', fill=True)
        c = str(t['comment'] or "-")[:45]
        pdf.cell(wds[2], 8, " " + c, border='B', fill=True)
        
        pdf.cell(wds[3], 8, f"{t['amount']:,.2f} " if t['type']=='credit' else "- ", border='B', align='R', fill=True)
        pdf.cell(wds[4], 8, f"{t['amount']:,.2f} " if t['type']!='credit' else "- ", border='B', align='R', fill=True)
        pdf.set_font('Arial', 'B', 9)
        pdf.cell(wds[5], 8, f"{t['running_balance']:,.2f} ", border='B', align='R', fill=True)
        pdf.set_font('Arial', '', 9)
        pdf.ln()
        fill = not fill
        
    pdf.ln(5)
    f_bal = ledger[-1]['running_balance'] if ledger else opening_bal
    pdf.set_x(130)
    pdf.set_fill_color(30, 41, 59)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font('Arial', 'B', 12)
    pdf.cell(40, 12, " FINAL BALANCE: ", fill=True)
    pdf.cell(30, 12, f"{f_bal:,.2f} ", fill=True, align='R')
    pdf.output(filepath)

def export_daily_close_pdf(date_str, summary, left_items, right_items, filepath, opening_cash=0, shop_name=None, shop_address=None):
    if shop_name is None: shop_name, shop_address = _get_shop_settings()
    pdf = PremiumPDF(shop_name, "DAILY CASH CLOSING REPORT", date_str, shop_address)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    
    # Final Result Card
    d = summary.get('closing_diff', 0)
    res_color = (22, 163, 74) if d >= 0 else (220, 38, 38)
    pdf.set_fill_color(*res_color)
    pdf.rect(10, pdf.get_y(), 190, 18, 'F')
    pdf.set_y(pdf.get_y() + 5)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font('Arial', 'B', 14)
    pdf.cell(100, 8, "  CLOSING STATUS:")
    pdf.set_font('Arial', 'B', 16)
    pdf.cell(80, 8, f"Rs. {d:,.2f} {'(SURPLUS)' if d>=0 else '(SHORT)'}  ", align='R', ln=True)
    pdf.ln(10)
    
    # Side-by-Side Table
    pdf.set_font('Arial', 'B', 10)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(95, 8, "PAYMENTS / OUTFLOWS", align='L')
    pdf.cell(95, 8, "COLLECTIONS / INFLOWS", align='R', ln=True)
    
    pdf.set_fill_color(51, 65, 85)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(65, 9, " Description", fill=True)
    pdf.cell(25, 9, "Amount ", fill=True, align='R')
    pdf.cell(10, 9, "")
    pdf.cell(65, 9, " Description", fill=True)
    pdf.cell(25, 9, "Amount ", fill=True, align='R', ln=True)
    
    pdf.set_font('Arial', '', 9)
    pdf.set_text_color(30, 41, 59)
    max_r = max(len(left_items), len(right_items))
    for i in range(max_r):
        y = pdf.get_y()
        if y > 260: pdf.add_page()
        # Left
        if i < len(left_items):
            l = left_items[i]
            pdf.cell(65, 7, " " + str(l['desc'])[:30], border='B')
            pdf.cell(25, 7, f"{l['amount']:,.0f} ", border='B', align='R')
        else: pdf.cell(90, 7, "", border='B')
        pdf.cell(10, 7, "")
        # Right
        if i < len(right_items):
            r = right_items[i]
            pdf.cell(65, 7, " " + str(r['desc'])[:30], border='B')
            pdf.cell(25, 7, f"{r['amount']:,.0f} ", border='B', align='R', ln=True)
        else: pdf.cell(90, 7, "", border='B', ln=True)
    
    # Totals Row
    pdf.set_font('Arial', 'B', 9)
    pdf.cell(65, 8, " TOTAL OUTFLOW:", align='R')
    pdf.cell(25, 8, f"{sum(i['amount'] for i in left_items):,.0f} ", align='R')
    pdf.cell(10, 8, "")
    pdf.cell(65, 8, " TOTAL INFLOW:", align='R')
    pdf.cell(25, 8, f"{sum(i['amount'] for i in right_items):,.0f} ", align='R', ln=True)
    
    pdf.output(filepath)

# --- MONTHLY PROFIT CLASSES ---
class ProfitReportPDF(FPDF):
    def __init__(self, shop_name, month_str, shop_address=""):
        super().__init__(); self.shop_name, self.month_str, self.shop_address = shop_name, month_str, shop_address
    def header(self):
        self.set_font('Arial', 'B', 16); self.cell(0, 8, self.shop_name.upper(), ln=True, align='C')
        if self.shop_address: self.set_font('Arial', '', 10); self.cell(0, 6, self.shop_address, ln=True, align='C')
        self.ln(5); self.set_font('Arial', 'B', 14); self.cell(0, 8, "MONTHLY PROFIT REPORT", ln=True, align='C')
        self.set_font('Arial', '', 11); self.cell(0, 6, f"Month: {self.month_str}", ln=True, align='C'); self.ln(10)
    def footer(self):
        self.set_y(-15); self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f"Page {self.page_no()} | TRADEBOOK | Made by Wasik Rehman (+92 3325909293)", 0, 0, 'C')

# --- INVENTORY / GODOWN CLASSES ---
class InventoryPDF(FPDF):
    def __init__(self, shop_name, date_str, shop_address="", report_type="STOCK"):
        super().__init__(); self.shop_name, self.date_str, self.shop_address, self.report_type = shop_name, date_str, shop_address, report_type
    def header(self):
        self.set_font('Arial', 'B', 16); self.cell(0, 8, self.shop_name.upper(), ln=True, align='C')
        if self.shop_address: self.set_font('Arial', '', 10); self.cell(0, 6, self.shop_address, ln=True, align='C')
        self.ln(5); self.set_font('Arial', 'B', 14); self.cell(0, 8, f"GODOWN {self.report_type} REPORT", ln=True, align='C')
        self.set_font('Arial', '', 11); self.cell(0, 6, f"Date: {self.date_str}", ln=True, align='C'); self.ln(10)
    def footer(self):
        self.set_y(-15); self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f"Page {self.page_no()} | TRADEBOOK | Made by Wasik Rehman (+92 3325909293)", 0, 0, 'C')

def export_inventory_pdf(date_str, rows, type_str, filepath, shop_name=None, shop_address=None):
    if shop_name is None: shop_name, shop_address = _get_shop_settings()
    pdf = PremiumPDF(shop_name, f"STOCK {type_str.upper()} REPORT", date_str, shop_address)
    pdf.set_auto_page_break(auto=True, margin=25)
    pdf.add_page()
    
    pdf.set_font('Arial', 'B', 10)
    pdf.set_fill_color(51, 65, 85)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(15, 10, " #", fill=True)
    pdf.cell(105, 10, " Product Name", fill=True)
    pdf.cell(35, 10, f"Qty ({type_str}) ", fill=True, align='R')
    pdf.cell(35, 10, "Left in Stock ", fill=True, align='R', ln=True)
    
    pdf.set_font('Arial', '', 10)
    pdf.set_text_color(30, 41, 59)
    fill = False
    for i, r in enumerate(rows, 1):
        pdf.set_fill_color(248, 250, 252) if fill else pdf.set_fill_color(255, 255, 255)
        pdf.cell(15, 8, f" {i}", border='B', fill=True)
        pdf.cell(105, 8, " " + str(r['name']), border='B', fill=True)
        pdf.cell(35, 8, f"{r['qty']} ", border='B', align='R', fill=True)
        pdf.cell(35, 8, f"{r['left']} ", border='B', align='R', fill=True, ln=True)
        fill = not fill
    pdf.output(filepath)


def export_profit_details_pdf(month_str, credits, debits, filepath, shop_name=None, shop_address=None, summary_data=None):
    if shop_name is None:
        shop_name, shop_address = _get_shop_settings()
    pdf = FPDF(); pdf.set_auto_page_break(auto=True, margin=15)
    def add_page_header(title):
        pdf.add_page(); pdf.set_font('Arial', 'B', 16); pdf.cell(0, 8, shop_name.upper(), ln=True, align='C')
        if shop_address: pdf.set_font('Arial', '', 10); pdf.cell(0, 6, shop_address, ln=True, align='C')
        pdf.ln(5); pdf.set_font('Arial', 'B', 14); pdf.cell(0, 8, title, ln=True, align='C')
        pdf.set_font('Arial', '', 11); pdf.cell(0, 6, f"Period: {month_str}", ln=True, align='C'); pdf.ln(10)

    # PAGE 1: High Level Summary (The Equation)
    add_page_header("FULL MONTHLY CLOSING SUMMARY")
    if summary_data:
        def add_sum_row(l, v, b=False, t=False, c=(0,0,0)):
            pdf.set_font('Arial', 'B' if b else '', 11); pdf.set_text_color(*c)
            pdf.cell(100, 10, l, border=1 if t else 0, fill=t); pdf.cell(60, 10, f"Rs. {v:,.0f}", border=1 if t else 0, align='R', fill=t); pdf.ln(12 if not t else 15); pdf.set_text_color(0,0,0)
        
        pdf.set_fill_color(240, 240, 240)
        add_sum_row("Total Market Receivables (Credit Book):", summary_data['credits'])
        add_sum_row("Total Cash in Hand:", summary_data['cash'])
        add_sum_row("Stock Amount:", summary_data.get('stock', 0))
        
        assets = summary_data['credits'] + summary_data['cash'] + summary_data.get('stock', 0)
        add_sum_row("SUBTOTAL ASSETS:", assets, b=True, t=True); pdf.ln(5)
        
        add_sum_row("Total Vendor Payables (Debit Book):", summary_data['debits'], c=(200, 0, 0))
        add_sum_row("Investments / Monthly Expenses:", summary_data['investment'], c=(200, 0, 0)); pdf.ln(5)
        
        n = assets - summary_data['debits'] - summary_data['investment']
        pdf.set_fill_color(220, 255, 220) if n >= 0 else pdf.set_fill_color(255, 220, 220)
        add_sum_row("NET BUSINESS POSITION (PROFIT/LOSS):", n, b=True, t=True, c=(0, 100, 0) if n >= 0 else (150, 0, 0))

    # PAGE 2+: Side-by-Side Detailed Breakdown
    add_page_header("DETAILED BREAKDOWN (RECEIVABLES vs PAYABLES)")
    c_sno, c_name, c_bal = 8, 60, 22
    def draw_hdrs(x, t, col):
        pdf.set_xy(x, pdf.get_y()); pdf.set_font('Arial', 'B', 10); pdf.set_text_color(*col); pdf.cell(c_sno+c_name+c_bal, 8, t, align='C', ln=True)
        pdf.set_x(x); pdf.set_text_color(0,0,0); pdf.set_fill_color(240, 240, 240); pdf.cell(c_sno, 8, "#", border=1, fill=True, align='C')
        pdf.cell(c_name, 8, "Name", border=1, fill=True); pdf.cell(c_bal, 8, "Balance", border=1, fill=True, align='R'); pdf.ln()

    s_y = pdf.get_y(); draw_hdrs(10, "RECEIVABLES (CREDITS)", (0, 120, 0)); pdf.set_y(s_y); draw_hdrs(105, "PAYABLES (DEBITS)", (200, 0, 0))
    m_rows = max(len(credits), len(debits)); pdf.set_font('Arial', '', 8)
    for i in range(m_rows):
        cy = pdf.get_y()
        if cy > 260:
            add_page_header("DETAILED BREAKDOWN (CONTINUED)"); s_y = pdf.get_y(); draw_hdrs(10, "RECEIVABLES", (0, 120, 0)); pdf.set_y(s_y); draw_hdrs(105, "PAYABLES", (200, 0, 0)); cy = pdf.get_y()
        pdf.set_xy(10, cy)
        if i < len(credits):
            r = credits[i]; pdf.cell(c_sno, 7, str(i+1), border=1, align='C'); pdf.cell(c_name, 7, " " + r['name'][:35], border=1); pdf.cell(c_bal, 7, f"{r['current_balance']:,.0f} ", border=1, align='R')
        else: pdf.cell(c_sno+c_name+c_bal, 7, "", border=1)
        pdf.set_xy(105, cy)
        if i < len(debits):
            r = debits[i]; pdf.cell(c_sno, 7, str(i+1), border=1, align='C'); pdf.cell(c_name, 7, " " + r['name'][:35], border=1); pdf.cell(c_bal, 7, f"{r['current_balance']:,.0f} ", border=1, align='R')
        else: pdf.cell(c_sno+c_name+c_bal, 7, "", border=1)
        pdf.ln()

    cy = pdf.get_y(); pdf.set_font('Arial', 'B', 9); pdf.set_xy(10, cy); pdf.set_fill_color(240, 240, 240)
    pdf.cell(c_sno+c_name, 8, " TOTAL RECEIVABLES:", border=1, fill=True, align='R'); pdf.cell(c_bal, 8, f"{sum(r['current_balance'] for r in credits):,.0f} ", border=1, fill=True, align='R')
    pdf.set_xy(105, cy); pdf.cell(c_sno+c_name, 8, " TOTAL PAYABLES:", border=1, fill=True, align='R'); pdf.cell(c_bal, 8, f"{sum(r['current_balance'] for r in debits):,.0f} ", border=1, fill=True, align='R'); pdf.output(filepath)

    pdf.output(filepath)

# --- RE-ENGINEERED PREMIUM PDF EXPORTERS ---

class PremiumPDF(FPDF):
    def __init__(self, shop_name, title, date_str, shop_address="", color_theme=(30, 41, 59)):
        super().__init__()
        self.shop_name = shop_name
        self.report_title = title
        self.date_str = date_str
        self.shop_address = shop_address
        self.theme_color = color_theme

    def header(self):
        # Premium Header Bar
        self.set_fill_color(*self.theme_color)
        self.rect(0, 0, 210, 35, 'F')
        
        self.set_y(10)
        self.set_font('Arial', 'B', 22)
        self.set_text_color(255, 255, 255)
        self.cell(0, 10, self.shop_name.upper(), ln=True, align='C')
        
        self.set_font('Arial', '', 10)
        self.set_text_color(200, 200, 200)
        if self.shop_address:
            self.cell(0, 5, self.shop_address, ln=True, align='C')
        
        # Report Title Strip
        self.set_y(38)
        self.set_fill_color(248, 250, 252)
        self.rect(0, 35, 210, 15, 'F')
        self.set_y(38)
        self.set_font('Arial', 'B', 14)
        self.set_text_color(*self.theme_color)
        self.cell(100, 10, f"  {self.report_title}", ln=False, align='L')
        self.set_font('Arial', '', 10)
        self.set_text_color(100, 116, 139)
        self.cell(0, 10, f"Date: {self.date_str}  ", ln=True, align='R')
        self.ln(10)

    def footer(self):
        self.set_y(-20)
        self.set_draw_color(226, 232, 240)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(2)
        self.set_font('Arial', 'I', 8)
        self.set_text_color(148, 163, 184)
        self.cell(100, 10, f"Generated via {APP_NAME} | {datetime.now().strftime('%Y-%m-%d %H:%M')}", 0, 0, 'L')
        self.cell(0, 10, f"Page {self.page_no()}", 0, 0, 'R')

def export_invoice_pdf(invoice_data, filepath, shop_name=None, shop_address=None, prev_bal=0.0, received=0.0, current_bal=None):
    if shop_name is None: shop_name, shop_address = _get_shop_settings()
    inv = invoice_data['invoice']
    items = invoice_data['items']
    inv_dict = dict(inv)
    
    pdf = PremiumPDF(shop_name, "SALES INVOICE", inv['date'], shop_address)
    pdf.set_auto_page_break(auto=True, margin=25)
    pdf.add_page()
    
    # --- CUSTOMER INFO SECTION ---
    pdf.set_fill_color(241, 245, 249)
    pdf.set_draw_color(226, 232, 240)
    pdf.rect(10, pdf.get_y(), 190, 22, 'FD')
    
    pdf.set_y(pdf.get_y() + 4)
    pdf.set_x(15)
    pdf.set_font('Arial', 'B', 8)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(40, 5, "INVOICE NO")
    pdf.cell(70, 5, "BILL TO")
    pdf.cell(40, 5, "MOBILE")
    pdf.cell(30, 5, "NTN", ln=True)
    
    pdf.set_x(15)
    pdf.set_font('Arial', 'B', 11)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(40, 7, str(inv['invoice_no']))
    pdf.cell(70, 7, str(inv['customer_name'])[:30])
    pdf.cell(40, 7, str(inv_dict.get('mobile', '-')))
    pdf.cell(30, 7, str(inv_dict.get('ntn', '-')), ln=True)
    pdf.ln(12)
    
    # --- TABLE ---
    pdf.set_font('Arial', 'B', 10)
    pdf.set_fill_color(51, 65, 85) # Slate 700
    pdf.set_text_color(255, 255, 255)
    
    pdf.cell(10, 10, " S#", border=0, fill=True, align='C')
    pdf.cell(85, 10, " Item Description", border=0, fill=True)
    pdf.cell(20, 10, "Qty", border=0, fill=True, align='C')
    pdf.cell(25, 10, "Rate", border=0, fill=True, align='R')
    pdf.cell(25, 10, "Disc", border=0, fill=True, align='R')
    pdf.cell(25, 10, "Total", border=0, fill=True, align='R')
    pdf.ln()
    
    pdf.set_font('Arial', '', 10)
    pdf.set_text_color(30, 41, 59)
    fill = False
    for i, it in enumerate(items, 1):
        it_dict = dict(it)
        pdf.set_fill_color(248, 250, 252) if fill else pdf.set_fill_color(255, 255, 255)
        pdf.cell(10, 9, str(i), border='B', align='C', fill=True)
        pdf.cell(85, 9, "  " + str(it_dict['name']), border='B', fill=True)
        pdf.cell(20, 9, f"{float(it_dict['qty']):g} ", border='B', align='C', fill=True)
        pdf.cell(25, 9, f"{it_dict['rate']:,.2f} ", border='B', align='R', fill=True)
        pdf.cell(25, 9, f"{it_dict.get('discount', 0):,.2f} ", border='B', align='R', fill=True)
        pdf.cell(25, 9, f"{it_dict['total']:,.2f}  ", border='B', align='R', fill=True)
        pdf.ln()
        fill = not fill
    pdf.ln(8)
    
    # --- SUMMARY SECTION ---
    if pdf.get_y() > 200: pdf.add_page()
    sum_x = 120
    
    # Invoice Calculations
    pdf.set_x(sum_x)
    pdf.set_font('Arial', 'B', 10)
    pdf.set_fill_color(241, 245, 249)
    pdf.cell(45, 8, " Sub-Total:", border='B')
    pdf.cell(35, 8, f"{inv['subtotal']:,.2f} ", border='B', align='R', ln=True)
    
    if inv['discount'] > 0:
        pdf.set_x(sum_x)
        pdf.set_text_color(220, 38, 38)
        pdf.cell(45, 8, " Discount (-):", border='B')
        pdf.cell(35, 8, f"{inv['discount']:,.2f} ", border='B', align='R', ln=True)
        pdf.set_text_color(30, 41, 59)
        
    pdf.set_x(sum_x)
    pdf.set_fill_color(30, 41, 59)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(45, 12, " NET BILL TOTAL:", fill=True)
    pdf.set_font('Arial', 'B', 14)
    pdf.cell(35, 12, f"Rs. {inv['net_total']:,.2f} ", fill=True, align='R', ln=True)
    
    # Footer Note
    pdf.set_y(-25)
    pdf.set_font('Arial', 'I', 8)
    pdf.set_text_color(150, 150, 150)
    pdf.cell(0, 5, "Thank you for your business! Please keep this invoice for your records.", ln=True, align='C')
    pdf.cell(0, 5, f"Generated via {APP_NAME} | Made by Wasik Rehman (+92 3325909293)", 0, 0, 'C')
    
    pdf.output(filepath)

def export_stock_report_pdf(date_str, rows, filepath, shop_name=None, shop_address=None, valuation=True):
    if shop_name is None: shop_name, shop_address = _get_shop_settings()
    title = "STOCK VALUATION REPORT" if valuation else "INVENTORY STOCK REPORT"
    pdf = PremiumPDF(shop_name, title, date_str, shop_address)
    pdf.set_auto_page_break(auto=True, margin=25)
    pdf.add_page()
    
    # Table Header
    pdf.set_font('Arial', 'B', 10)
    pdf.set_fill_color(51, 65, 85)
    pdf.set_text_color(255, 255, 255)
    
    if valuation:
        wds = [12, 95, 25, 28, 30]
        hdrs = ["#", "Product Description", "Qty", "Cost Price", "Total Value"]
    else:
        wds = [15, 135, 40]
        hdrs = ["#", "Product Description", "Current Stock Qty"]
        
    for w, h in zip(wds, hdrs): pdf.cell(w, 10, h, border=0, fill=True, align='C' if w < 30 else 'L')
    pdf.ln()
    
    pdf.set_font('Arial', '', 10)
    pdf.set_text_color(30, 41, 59)
    fill = False
    grand_total = 0
    for i, r_row in enumerate(rows, 1):
        r = dict(r_row)
        pdf.set_fill_color(248, 250, 252) if fill else pdf.set_fill_color(255, 255, 255)
        
        # Robust value extraction to prevent KeyError/ValueError
        try:
            qty = float(r.get('qty', 0) if r.get('qty') is not None else 0)
        except:
            qty = 0.0

        pdf.cell(wds[0], 9, str(i), border='B', align='C', fill=True)
        pdf.cell(wds[1], 9, "  " + str(r['name'])[:50], border='B', fill=True)
        pdf.cell(wds[2], 9, f"{qty:g} ", border='B', align='C', fill=True)
        
        if valuation:
            try:
                cost = float(r.get('cost_price', 0) if r.get('cost_price') is not None else 0)
            except:
                cost = 0.0
            total = qty * cost
            grand_total += total
            pdf.cell(wds[3], 9, f"{cost:,.2f} ", border='B', align='R', fill=True)
            pdf.cell(wds[4], 9, f"{total:,.2f} ", border='B', align='R', fill=True)
        pdf.ln()
        fill = not fill
        
    if valuation:
        pdf.ln(5)
        pdf.set_font('Arial', 'B', 12)
        pdf.set_fill_color(30, 41, 59)
        pdf.set_text_color(255, 255, 255)
        pdf.set_x(110)
        pdf.cell(60, 12, " GRAND TOTAL STOCK VALUE:", fill=True, align='R')
        pdf.cell(30, 12, f"Rs. {grand_total:,.2f} ", fill=True, align='R')
        
    pdf.output(filepath)

def export_profit_report_pdf(month_str, data_row, filepath, shop_name=None, shop_address=None):
    if shop_name is None: shop_name, shop_address = _get_shop_settings()
    data = dict(data_row)
    pdf = PremiumPDF(shop_name, "MONTHLY BUSINESS PERFORMANCE", month_str, shop_address)
    pdf.set_auto_page_break(auto=True, margin=25)
    pdf.add_page()
    
    def add_metric(label, value, is_negative=False, is_total=False):
        pdf.set_fill_color(248, 250, 252) if not is_total else pdf.set_fill_color(30, 41, 59)
        pdf.set_text_color(30, 41, 59) if not is_total else pdf.set_text_color(255, 255, 255)
        
        pdf.set_font('Arial', 'B' if is_total else '', 11)
        pdf.cell(130, 12, f"  {label}", border='B' if not is_total else 0, fill=True)
        
        if is_negative: pdf.set_text_color(220, 38, 38)
        elif is_total and value >= 0: pdf.set_text_color(74, 222, 128) # Light green for profit total
        
        pdf.set_font('Arial', 'B', 12)
        pdf.cell(50, 12, f"Rs. {value:,.2f}  ", border='B' if not is_total else 0, fill=True, align='R', ln=True)
        pdf.ln(4)

    pdf.ln(5)
    add_metric("Total Market Receivables (Credit Book)", data['credits'])
    add_metric("Cash in Hand / Drawer Balance", data['cash'])
    add_metric("Closing Stock Valuation", data.get('stock', 0))
    
    subtotal = data['credits'] + data['cash'] + data.get('stock', 0)
    pdf.ln(2)
    add_metric("SUBTOTAL BUSINESS ASSETS", subtotal, is_total=True)
    pdf.ln(5)
    
    add_metric("Total Vendor Payables (Debit Book)", data['debits'], is_negative=True)
    add_metric("Operational Expenses / Investments", data.get('investment', 0), is_negative=True)
    
    pdf.ln(5)
    net = subtotal - data['debits'] - data.get('investment', 0)
    label = "NET BUSINESS PROFIT POSITION" if net >= 0 else "NET BUSINESS LOSS POSITION"
    add_metric(label, net, is_total=True, is_negative=(net < 0))
    
    pdf.output(filepath)

    # --- FOOTER ---
    pdf.set_y(-25)
    pdf.set_font('Arial', 'I', 8)
    pdf.set_text_color(150, 150, 150)
    pdf.cell(0, 5, "This is a computer generated invoice. No signature required.", ln=True, align='C')
    pdf.cell(0, 5, f"Generated via {APP_NAME} | Made by Wasik Rehman (+92 3325909293)", 0, 0, 'C')

    pdf.output(filepath)

class StockPurchasePDF(FPDF):
    def __init__(self, shop_name, purchase_no, date_str, vendor_name, shop_address=""):
        super().__init__()
        self.shop_name = shop_name
        self.purchase_no = purchase_no
        self.date_str = date_str
        self.vendor_name = vendor_name
        self.shop_address = shop_address

    def header(self):
        self.set_font('Arial', 'B', 18)
        self.cell(0, 8, self.shop_name.upper(), ln=True, align='C')
        if self.shop_address:
            self.set_font('Arial', '', 10)
            self.cell(0, 6, self.shop_address, ln=True, align='C')
        self.ln(5)
        
        self.set_font('Arial', 'B', 14)
        self.cell(0, 8, "STOCK PURCHASE SUMMARY", ln=True, align='C')
        self.ln(5)

        self.set_font('Arial', 'B', 10)
        self.cell(30, 6, "Purchase No:", ln=False)
        self.set_font('Arial', '', 10)
        self.cell(70, 6, self.purchase_no, ln=False)

        self.set_font('Arial', 'B', 10)
        self.cell(15, 6, "Date:", ln=False)
        self.set_font('Arial', '', 10)
        self.cell(0, 6, self.date_str, ln=True)

        self.set_font('Arial', 'B', 10)
        self.cell(30, 6, "Vendor:", ln=False)
        self.set_font('Arial', '', 10)
        self.cell(70, 6, self.vendor_name, ln=True)
        self.ln(8)

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f"Page {self.page_no()} | {APP_NAME} Inventory Module", 0, 0, 'C')

def export_stock_purchase_pdf(full_data, filepath, shop_name=None, shop_address=None):
    if shop_name is None: shop_name, shop_address = _get_shop_settings()
    p = dict(full_data['purchase'])
    items = full_data['items']
    vendor = p.get('vendor_name', 'Local Stock') or "Local Stock"
    
    pdf = PremiumPDF(shop_name, "STOCK PURCHASE SUMMARY", p['date'], shop_address)
    pdf.set_auto_page_break(auto=True, margin=25)
    pdf.add_page()
    
    # Vendor/Purchase Info Strip
    pdf.set_fill_color(241, 245, 249)
    pdf.set_draw_color(226, 232, 240)
    pdf.rect(10, pdf.get_y(), 190, 20, 'FD')
    pdf.set_y(pdf.get_y() + 4)
    pdf.set_x(15)
    pdf.set_font('Arial', 'B', 8)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(50, 5, "PURCHASE NO")
    pdf.cell(100, 5, "SUPPLIER / VENDOR", ln=True)
    
    pdf.set_x(15)
    pdf.set_font('Arial', 'B', 11)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(50, 7, str(p['purchase_no']))
    pdf.cell(100, 7, str(vendor).upper(), ln=True)
    pdf.ln(10)
    
    # Table
    pdf.set_font('Arial', 'B', 9)
    pdf.set_fill_color(51, 65, 85)
    pdf.set_text_color(255, 255, 255)
    
    wds = [10, 75, 20, 25, 25, 35]
    hdrs = ["#", "Product Description", "Qty", "Cost", "Sale", "Total Cost"]
    for w, h in zip(wds, hdrs): pdf.cell(w, 10, h, border=0, fill=True, align='C' if w < 30 else 'L')
    pdf.ln()
    
    pdf.set_font('Arial', '', 9)
    pdf.set_text_color(30, 41, 59)
    fill = False
    for i, it_row in enumerate(items, 1):
        it = dict(it_row)
        pdf.set_fill_color(248, 250, 252) if fill else pdf.set_fill_color(255, 255, 255)
        pdf.cell(wds[0], 8, str(i), border='B', align='C', fill=True)
        pdf.cell(wds[1], 8, " " + str(it['name']), border='B', fill=True)
        pdf.cell(wds[2], 8, f"{it['qty']:g} ", border='B', align='C', fill=True)
        pdf.cell(wds[3], 8, f"{it['cost']:,.2f} ", border='B', align='R', fill=True)
        pdf.cell(wds[4], 8, f"{it['sale_price']:,.2f} ", border='B', align='R', fill=True)
        row_total = it['qty'] * it['cost']
        pdf.cell(wds[5], 8, f"{row_total:,.2f} ", border='B', align='R', fill=True)
        pdf.ln()
        fill = not fill
        
    pdf.ln(8)
    pdf.set_x(130)
    pdf.set_fill_color(30, 41, 59)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font('Arial', 'B', 12)
    pdf.cell(40, 12, " NET PURCHASE: ", fill=True)
    pdf.cell(30, 12, f"{p['total_cost']:,.2f} ", fill=True, align='R')
    pdf.output(filepath)

# --- EXPENSE REPORT CLASSES ---
class ExpenseReportPDF(FPDF):
    def __init__(self, shop_name, shop_address, start_date, end_date):
        super().__init__()
        self.shop_name = shop_name
        self.shop_address = shop_address
        self.start_date = start_date
        self.end_date = end_date

    def header(self):
        # Premium Blue Header Background
        self.set_fill_color(30, 41, 59) # Slate 800
        self.rect(0, 0, 210, 40, 'F')
        
        self.set_y(10)
        self.set_font('Arial', 'B', 22)
        self.set_text_color(255, 255, 255)
        self.cell(0, 10, self.shop_name.upper(), ln=True, align='C')
        
        self.set_font('Arial', '', 10)
        self.set_text_color(200, 200, 200)
        if self.shop_address:
            self.cell(0, 5, self.shop_address, ln=True, align='C')
        
        self.ln(15)
        
        # Title Section
        self.set_y(45)
        self.set_text_color(30, 41, 59)
        self.set_font('Arial', 'B', 16)
        self.cell(0, 10, "OFFICIAL EXPENSE REPORT", ln=True, align='C')
        
        self.set_font('Arial', '', 11)
        period = f"Period: {self.start_date}  to  {self.end_date}"
        self.cell(0, 6, period, ln=True, align='C')
        self.ln(8)

    def footer(self):
        self.set_y(-20)
        self.set_line_width(0.2)
        self.set_draw_color(200, 200, 200)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(2)
        self.set_font('Arial', 'I', 8)
        self.set_text_color(120, 120, 120)
        self.cell(100, 10, f"Generated by {APP_NAME} | {datetime.now().strftime('%Y-%m-%d %H:%M')}", 0, 0, 'L')
        self.cell(0, 10, f"Page {self.page_no()}", 0, 0, 'R')

def export_expenses_pdf(rows, start_date, end_date, filepath):
    shop, addr = _get_shop_settings()
    pdf = ExpenseReportPDF(shop, addr, start_date, end_date)
    pdf.set_auto_page_break(auto=True, margin=25)
    pdf.add_page()
    
    # --- SUMMARY CARDS ---
    total_amt = sum(float(r['amount']) for r in rows)
    total_count = len(rows)
    
    pdf.set_fill_color(248, 250, 252)
    pdf.set_draw_color(226, 232, 240)
    pdf.rect(10, pdf.get_y(), 190, 20, 'FD')
    
    pdf.set_y(pdf.get_y() + 5)
    pdf.set_font('Arial', 'B', 10)
    pdf.set_text_color(100, 116, 139)
    pdf.set_x(20)
    pdf.cell(50, 5, "TOTAL RECORDS")
    pdf.set_x(130)
    pdf.cell(60, 5, "TOTAL EXPENDITURE", ln=True, align='R')
    
    pdf.set_x(20)
    pdf.set_font('Arial', 'B', 14)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(50, 7, str(total_count))
    pdf.set_x(130)
    pdf.set_text_color(220, 38, 38) # Red for expenses
    pdf.cell(60, 7, f"Rs. {total_amt:,.2f}  ", ln=True, align='R')
    
    pdf.ln(12)
    
    # --- TABLE ---
    pdf.set_font('Arial', 'B', 10)
    pdf.set_fill_color(51, 65, 85) # Slate 700
    pdf.set_text_color(255, 255, 255)
    
    pdf.cell(15, 10, " S.No", border=0, fill=True, align='C')
    pdf.cell(30, 10, " Date", border=0, fill=True, align='C')
    pdf.cell(50, 10, " Category", border=0, fill=True)
    pdf.cell(65, 10, " Description", border=0, fill=True)
    pdf.cell(30, 10, " Amount (Rs) ", border=0, fill=True, align='R')
    pdf.ln()
    
    pdf.set_font('Arial', '', 10)
    pdf.set_text_color(30, 41, 59)
    
    fill = False
    for i, r in enumerate(rows, 1):
        if fill:
            pdf.set_fill_color(241, 245, 249)
        else:
            pdf.set_fill_color(255, 255, 255)
        
        pdf.cell(15, 9, str(i), border='B', align='C', fill=True)
        pdf.cell(30, 9, str(r['date']), border='B', align='C', fill=True)
        pdf.cell(50, 9, " " + str(r['category']), border='B', fill=True)
        desc = str(r['description'] or "-")
        if len(desc) > 35: desc = desc[:32] + "..."
        pdf.cell(65, 9, " " + desc, border='B', fill=True)
        pdf.cell(30, 9, f"{r['amount']:,.2f} ", border='B', align='R', fill=True)
        pdf.ln()
        fill = not fill
        
    pdf.ln(10)
    
    # Final Total Row
    pdf.set_font('Arial', 'B', 11)
    pdf.set_x(130)
    pdf.cell(30, 10, "NET TOTAL:", align='R')
    pdf.set_fill_color(30, 41, 59)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(40, 10, f"Rs. {total_amt:,.2f}  ", fill=True, align='R')
    
    pdf.output(filepath)
