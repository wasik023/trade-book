# ui/reporting_ui.py
import tkinter as tk
from tkinter import messagebox, filedialog, ttk
from datetime import datetime, date, timedelta
from calendar import monthrange
from config import COLORS, FONTS, APP_NAME
import json
import db.database as db_core
from modules.reporting import (
    get_khata_summary, 
    get_khata_details,
    get_current_outstanding_stats,
    save_monthly_report_input,
    get_saved_monthly_report,
    get_monthly_reports_history,
    get_cash_close_data,
    sync_cash_close_data,
    add_cash_close_entry,
    delete_cash_close_entry,
    save_cash_close_right_cash,
    update_cash_close_entry,
    update_cash_close_desc,
    save_daily_cash_summary,
    get_daily_cash_summary,
    get_daily_cash_history,
    save_daily_profit,
    get_saved_daily_profit,
    get_last_daily_profit_before,
    get_daily_profits_history,
    delete_daily_profit
)
from utils.pdf_export import export_profit_report_pdf, export_daily_close_pdf, export_profit_details_pdf
from ui.settings_dialog import SettingsDialog

class ReportingWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} - Financial Reporting")
        self.configure(bg=COLORS["bg_primary"])
        self.resizable(True, True)
        self.minsize(1200, 800)
        try: self.state('zoomed')
        except: pass
        
        self.sidebar_visible = True
        self.profit_authenticated = False
        self.l_in_ent = None
        self.r_in_ent = None
        self.ds_ent = None
        
        self._build_base_layout()
        self._bind_shortcuts()
        
        # Initialize vars
        self.l_total = 0
        self.r_total = 0
        self.current_cash_math = {}
        self.current_profit_math = {}
        self.cash_date = date.today().strftime("%Y-%m-%d")
        
        self._show_cash_close()

    def _bind_shortcuts(self):
        self.bind_all("<Control-Key-1>", lambda e: self._show_daily_profit())
        self.bind_all("<Control-Key-2>", lambda e: self._show_payables())
        self.bind_all("<Control-Key-3>", lambda e: self._show_monthly_profit())
        self.bind_all("<Control-Key-4>", lambda e: self._show_cash_close())
        self.bind_all("<Control-Key-5>", lambda e: self._show_cash_history())
        self.bind_all("<Control-s>", lambda e: self._finalize_day())
        self.bind_all("<Control-S>", lambda e: self._finalize_day())
        self.bind_all("<Control-e>", lambda e: self._show_cash_close(force_unlock=True))
        self.bind_all("<Control-E>", lambda e: self._show_cash_close(force_unlock=True))
        self.bind_all("<Control-l>", lambda e: self._focus_side("left"))
        self.bind_all("<Control-L>", lambda e: self._focus_side("left"))
        self.bind_all("<Control-r>", lambda e: self._focus_side("right"))
        self.bind_all("<Control-R>", lambda e: self._focus_side("right"))

    def _focus_side(self, side):
        if side == "left" and self.l_in_ent: self.l_in_ent.focus()
        elif side == "right" and self.r_in_ent: self.r_in_ent.focus()

    def _build_base_layout(self):
        self.sidebar = tk.Frame(self, bg=COLORS["bg_secondary"], width=220)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar_visible = True
        self.sidebar.pack_propagate(False)
        
        tk.Label(self.sidebar, text="REPORTING", font=("Segoe UI", 18, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_primary"], pady=20).pack(fill="x", padx=16)
        tk.Frame(self.sidebar, bg=COLORS["border"], height=1).pack(fill="x", padx=16, pady=(0, 8))
        
        nav_items = [
            ("Daily Balancing (Ctrl+4)", self._show_cash_close, "cash_close"),
            ("Analysis History (Ctrl+5)", self._show_cash_history, "history"),
            ("Monthly Profit (Ctrl+3)", self._show_monthly_profit, "profit"),
            ("Daily Profit (Ctrl+1)", self._show_daily_profit, "daily_profit"),
            ("Payables (Ctrl+2)", self._show_payables, "payables"),
            ("Settings", self._show_settings, "settings"),
        ]
        self.nav_buttons = {}
        for label, cmd, name in nav_items:
            btn = tk.Button(self.sidebar, text=label, font=FONTS["body"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"], relief="flat", anchor="w", padx=20, pady=10, cursor="hand2", activebackground=COLORS["bg_card"], activeforeground=COLORS["text_primary"], command=cmd)
            btn.pack(fill="x")
            self.nav_buttons[name] = btn
        
        tk.Button(self.sidebar, text="← Back to Dashboard", font=FONTS["body"], bg=COLORS["bg_secondary"], fg=COLORS["accent_light"], activebackground=COLORS["bg_card"], activeforeground=COLORS["accent"], relief="flat", anchor="w", padx=20, pady=10, cursor="hand2", command=self._back_to_dashboard).pack(fill="x", pady=20)
        
        # ── Branding Section ──
        brand_frame = tk.Frame(self.sidebar, bg=COLORS["bg_secondary"], pady=20)
        brand_frame.pack(side="bottom", fill="x")
        tk.Label(brand_frame, text="TradeBook", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack()
        tk.Label(brand_frame, text="Made by Wasik Rehman", font=("Segoe UI", 8), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack()
        tk.Label(brand_frame, text="+92 3325909293", font=("Segoe UI", 8), bg=COLORS["bg_secondary"], fg=COLORS["accent"]).pack()

        self.content = tk.Frame(self, bg=COLORS["bg_primary"])
        self.content.pack(side="right", fill="both", expand=True)

    def _toggle_sidebar(self, show):
        if show == self.sidebar_visible: return
        if show: self.sidebar.pack(side="left", fill="y", before=self.content)
        else: self.sidebar.pack_forget()
        self.sidebar_visible = show

    def _set_active_nav(self, label):
        for name, btn in self.nav_buttons.items():
            btn.config(bg=COLORS["bg_card" if name == label else "bg_secondary"], fg=COLORS["text_primary" if name == label else "text_secondary"])

    def _clear_content(self):
        for widget in self.content.winfo_children(): widget.destroy()

    def _ask_profit_password(self, callback):
        overlay = tk.Toplevel(self); overlay.title("Confidential Access"); overlay.geometry("400x250"); overlay.configure(bg=COLORS["bg_secondary"])
        overlay.transient(self); overlay.grab_set(); overlay.resizable(False, False)
        # Center the window
        self.update_idletasks()
        x = self.winfo_x() + (self.winfo_width() // 2) - 200
        y = self.winfo_y() + (self.winfo_height() // 2) - 125
        overlay.geometry(f"+{x}+{y}")

        tk.Label(overlay, text="🔒 Restricted Area", font=("Segoe UI", 16, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent"]).pack(pady=20)
        tk.Label(overlay, text="Enter password to view profit reports:", font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack()
        
        pwd_var = tk.StringVar()
        ent = tk.Entry(overlay, textvariable=pwd_var, font=("Segoe UI", 14), bg=COLORS["bg_card"], fg=COLORS["text_primary"], show="*", justify="center", width=20, relief="flat")
        ent.pack(pady=10); ent.focus()

        def check():
            db_core.set_db_mode('credit'); res = db_core.fetch_one("SELECT value FROM settings WHERE key='report_password'")
            stored_pwd = res['value'] if res else "1234"
            if pwd_var.get() == stored_pwd: self.profit_authenticated = True; overlay.destroy(); callback()
            else: messagebox.showerror("Denied", "Incorrect Password!"); ent.delete(0, 'end')
        
        tk.Button(overlay, text="UNLOCK", font=("Segoe UI", 10, "bold"), bg=COLORS["accent"], fg=COLORS["text_primary"], relief="flat", padx=20, pady=8, command=check).pack(pady=10)
        ent.bind("<Return>", lambda e: check())

    def _show_settings(self):
        SettingsDialog(self)

    def _show_cash_close(self, target_date=None, focus_side=None, force_unlock=False):
        self._toggle_sidebar(False); self._set_active_nav("cash_close"); self._clear_content()
        self.cash_date = target_date or self.cash_date
        data = get_cash_close_data(self.cash_date)
        saved_summary = get_daily_cash_summary(self.cash_date)
        self.locked = (saved_summary is not None) and (not force_unlock)
        self.l_total, self.r_total = sum(i['amount'] for i in data['left']), sum(i['amount'] for i in data['right'])
        main = tk.Frame(self.content, bg=COLORS["bg_primary"], padx=20, pady=10); main.pack(fill="both", expand=True)
        header = tk.Frame(main, bg=COLORS["bg_primary"]); header.pack(fill="x", pady=(0, 5))
        tk.Button(header, text="← Menu", font=FONTS["small"], bg=COLORS["bg_card"], fg=COLORS["text_secondary"], relief="flat", padx=15, pady=5, command=self._exit_cash_close).pack(side="left")
        dnav = tk.Frame(header, bg=COLORS["bg_primary"]); dnav.pack(side="left", padx=20)
        tk.Button(dnav, text="◀", bg=COLORS["bg_card"], fg=COLORS["text_primary"], command=lambda: self._change_cash_date(-1)).pack(side="left", padx=2)
        flbl = datetime.strptime(self.cash_date, '%Y-%m-%d').strftime('%A, %d %b %Y')
        tk.Label(dnav, text=flbl, font=("Segoe UI", 16, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"], width=22).pack(side="left", padx=10)
        tk.Button(dnav, text="▶", bg=COLORS["bg_card"], fg=COLORS["text_primary"], command=lambda: self._change_profit_month(1) if False else self._change_cash_date(1)).pack(side="left", padx=2)
        tk.Button(dnav, text="Today", bg=COLORS["accent"], fg=COLORS["text_primary"], command=lambda: self._show_cash_close(date.today().strftime('%Y-%m-%d'))).pack(side="left", padx=10)
        right_h = tk.Frame(header, bg=COLORS["bg_primary"]); right_h.pack(side="right")
        tk.Button(right_h, text="🔄 Sync", font=FONTS["small"], bg=COLORS["accent"], fg=COLORS["text_primary"], relief="flat", padx=12, command=self._sync_data).pack(side="right", padx=5)
        tk.Button(right_h, text="📄 PDF", font=FONTS["small"], bg="#D32F2F", fg=COLORS["text_primary"], relief="flat", padx=15, pady=6, command=self._export_daily_pdf).pack(side="right", padx=5)
        grid = tk.Frame(main, bg=COLORS["bg_primary"]); grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=3); grid.columnconfigure(1, weight=2); grid.columnconfigure(2, weight=3)
        l_col = tk.Frame(grid, bg=COLORS["bg_secondary"], highlightthickness=1, highlightbackground=COLORS["border"], padx=10, pady=10)
        l_col.grid(row=0, column=0, sticky="nsew", padx=5); tk.Label(l_col, text="OUTFLOWS (LEFT) - Ctrl+L", font=("Segoe UI", 11, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent"]).pack(anchor="w", pady=(0, 10))
        self.l_in_ent = self._build_simple_list(l_col, data['left'], "left")
        m_col = tk.Frame(grid, bg=COLORS["bg_primary"], padx=15, pady=0); m_col.grid(row=0, column=1, sticky="nsew")
        tk.Label(m_col, text="📊 CASH BALANCING", font=("Segoe UI", 12, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"]).pack(pady=(0, 10))
        box = tk.Frame(m_col, bg=COLORS["bg_secondary"], padx=20, pady=20, highlightthickness=1, highlightbackground=COLORS["border"]); box.pack(fill="x")
        ds_val = saved_summary['daily_sale'] if (saved_summary and 'daily_sale' in saved_summary) else 0
        tk.Label(box, text="Daily Cash Sale:", font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(anchor="w")
        self.ds_var = tk.StringVar(value=str(round(ds_val, 0)))
        de = tk.Entry(box, textvariable=self.ds_var, font=("Segoe UI", 16, "bold"), bg=COLORS["bg_card"], fg=COLORS["text_primary"], relief="flat", justify="center", state="readonly" if self.locked else "normal", readonlybackground=COLORS["bg_primary"], disabledforeground=COLORS["text_secondary"]); de.pack(fill="x", pady=(0, 10)); self.ds_ent = de
        tk.Frame(box, bg=COLORS["border"], height=1).pack(fill="x", pady=10)
        def add_m_row(label, val, c=COLORS["text_primary"], b=False):
            f = tk.Frame(box, bg=COLORS["bg_secondary"]); f.pack(fill="x", pady=3)
            tk.Label(f, text=label, font=("Segoe UI", 9), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(side="left")
            l = tk.Label(f, text=val, font=("Segoe UI", 14 if b else 10, "bold"), bg=COLORS["bg_secondary"], fg=c); l.pack(side="right"); return l
        self.col_lbl, self.in_lbl = add_m_row(f"+ Collection (Right):", f"Rs. {self.r_total:,.0f}", COLORS["success"]), add_m_row("= TOTAL INCOME:", "0", COLORS["success"], True)
        tk.Frame(box, bg=COLORS["border"], height=1).pack(fill="x", pady=8)
        self.out_lbl, self.exp_lbl = add_m_row("- Outflows (Left):", f"Rs. {self.l_total:,.0f}", COLORS["danger"]), add_m_row("= EXPECTED BAL:", "0", COLORS["accent"], True)
        tk.Label(box, text="\n🖐️ Physical Cash Count:", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_primary"]).pack(anchor="w")
        sv = saved_summary if saved_summary else {}; self.c1_var = tk.StringVar(value=str(round(sv.get('cash_drawer', 0), 0))); self.c2_var = tk.StringVar(value=str(round(sv.get('cash_change', 0), 0))); self.c3_var = tk.StringVar(value=str(round(sv.get('cash_other', 0), 0))); self.cih_entries = []
        for v, l in [(self.c1_var, "Main Drawer:"), (self.c2_var, "Small Change:"), (self.c3_var, "Other Cash:")]:
            f = tk.Frame(box, bg=COLORS["bg_secondary"]); f.pack(fill="x", pady=2)
            tk.Label(f, text=l, font=("Segoe UI", 8), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(side="left")
            e = tk.Entry(f, textvariable=v, font=("Segoe UI", 12, "bold"), bg=COLORS["bg_card"], fg=COLORS["text_primary"], relief="flat", width=12, justify="right", state="readonly" if self.locked else "normal", readonlybackground=COLORS["bg_primary"], disabledforeground=COLORS["text_secondary"]); e.pack(side="right"); self.cih_entries.append(e)
        if not self.locked:
            de.bind("<Return>", lambda e: self.cih_entries[0].focus()); self.cih_entries[0].bind("<Return>", lambda e: self.cih_entries[1].focus()); self.cih_entries[1].bind("<Return>", lambda e: self.cih_entries[2].focus()); self.cih_entries[2].bind("<Return>", lambda e: de.focus())
        tk.Frame(box, bg=COLORS["border"], height=2).pack(fill="x", pady=15); self.diff_lbl = tk.Label(box, text="DIFF: Rs. 0", font=("Segoe UI", 18, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["success"]); self.diff_lbl.pack()
        btns = tk.Frame(m_col, bg=COLORS["bg_primary"]); btns.pack(fill="x", pady=10)
        tk.Button(btns, text="💾 SAVE (Ctrl+S)", font=("Segoe UI", 11, "bold"), bg=COLORS["success"], fg=COLORS["text_primary"], relief="flat", pady=12, command=self._finalize_day).pack(side="left", fill="x", expand=True, padx=(0, 5))
        edit_btn = tk.Button(btns, text="✏️ EDIT (Ctrl+E)", font=("Segoe UI", 11, "bold"), bg=COLORS["bg_card"], fg=COLORS["text_primary"], relief="flat", pady=12, command=lambda: self._show_cash_close(force_unlock=True)); edit_btn.pack(side="left", fill="x", expand=True, padx=(5, 0))
        r_col = tk.Frame(grid, bg=COLORS["bg_secondary"], highlightthickness=1, highlightbackground=COLORS["border"], padx=10, pady=10); r_col.grid(row=0, column=2, sticky="nsew", padx=5)
        tk.Label(r_col, text="COLLECTIONS (RIGHT) - Ctrl+R", font=("Segoe UI", 11, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["success"]).pack(anchor="w", pady=(0, 10))
        self.r_in_ent = self._build_simple_list(r_col, data['right'], "right")
        for v in [self.ds_var, self.c1_var, self.c2_var, self.c3_var]: v.trace_add("write", lambda *a: self._update_cash_math())
        self._update_cash_math()
        try:
            if focus_side == 'left' and self.l_in_ent: self.l_in_ent.focus()
            elif focus_side == 'right' and self.r_in_ent: self.r_in_ent.focus()
            elif not self.locked and de: de.focus()
        except: pass

    def _update_cash_math(self, *args):
        try:
            ds, cih = float(self.ds_var.get() or 0), sum(float(v.get() or 0) for v in [self.c1_var, self.c2_var, self.c3_var])
            inc, exp = ds + self.r_total, ds + self.r_total - self.l_total; diff = cih - exp; status = " (EXTRA)" if diff > 0 else " (SHORT)" if diff < 0 else ""
            self.col_lbl.config(text=f"Rs. {self.r_total:,.0f}"); self.in_lbl.config(text=f"Rs. {inc:,.0f}"); self.out_lbl.config(text=f"Rs. {self.l_total:,.0f}"); self.exp_lbl.config(text=f"Rs. {exp:,.0f}")
            self.diff_lbl.config(text=f"DIFF: Rs. {abs(diff):,.0f}{status}", fg=COLORS["success"] if diff >= 0 else COLORS["danger"])
            self.current_cash_math = {'ds': ds, 'cih': cih, 'in': inc, 'exp': exp, 'diff': diff, 'left': self.l_total, 'right': self.r_total, 'cd': float(self.c1_var.get() or 0), 'cc': float(self.c2_var.get() or 0), 'co': float(self.c3_var.get() or 0)}
        except: pass

    def _finalize_day(self, *args):
        try:
            m = self.current_cash_math; save_daily_cash_summary(self.cash_date, m['ds'], m['left'], m['right'], 0, m['cih'], m['diff'], m['cd'], m['cc'], m['co'])
            messagebox.showinfo("Success", "Daily report finalized!"); self._show_cash_close()
        except: pass

    def _build_simple_list(self, parent, items, side):
        cont = tk.Frame(parent, bg=COLORS["bg_secondary"]); cont.pack(fill="both", expand=True)
        canv = tk.Canvas(cont, bg=COLORS["bg_secondary"], highlightthickness=0); scroll = tk.Scrollbar(cont, command=canv.yview); scroll.pack(side="right", fill="y"); canv.pack(side="left", fill="both", expand=True); canv.configure(yscrollcommand=scroll.set)
        list_f = tk.Frame(canv, bg=COLORS["bg_secondary"], padx=10); canv_win = canv.create_window((0, 0), window=list_f, anchor="nw")
        canv.bind("<Configure>", lambda e: canv.itemconfig(canv_win, width=e.width - 5)); list_f.bind("<Configure>", lambda e: canv.configure(scrollregion=canv.bbox("all")))
        total, all_e = 0, []
        for i in items:
            row = tk.Frame(list_f, bg=COLORS["bg_secondary"], pady=2); row.pack(fill="x")
            dv, av = tk.StringVar(value=i['desc']), tk.StringVar(value=str(round(i['amount'], 0)))
            de = tk.Entry(row, textvariable=dv, font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_primary"], relief="flat", width=20, state="readonly" if self.locked else "normal", readonlybackground=COLORS["bg_secondary"], disabledforeground=COLORS["text_secondary"]); de.pack(side="left", padx=2, expand=True, fill="x")
            ae = tk.Entry(row, textvariable=av, font=FONTS["small"], bg=COLORS["bg_card"], fg=COLORS["text_primary"], relief="flat", width=12, justify="right", state="readonly" if self.locked else "normal", readonlybackground=COLORS["bg_primary"], disabledforeground=COLORS["text_secondary"]); ae.pack(side="left", padx=2); all_e.extend([de, ae])
            if not self.locked:
                def f_save(eid, v, d): return lambda e: (update_cash_close_entry(eid, float(v.get() or 0)), update_cash_close_desc(eid, d.get().strip()), self._show_cash_close(self.cash_date, force_unlock=True))
                cb = f_save(i['id'], av, dv); ae.bind("<FocusOut>", cb); de.bind("<FocusOut>", cb)
                tk.Button(row, text="🗑️", font=("Segoe UI", 10), bg=COLORS["bg_secondary"], fg=COLORS["danger"], relief="flat", cursor="hand2", command=lambda eid=i['id']: self._delete_entry(eid)).pack(side="right", padx=5)
            total += i['amount']
        f = tk.Frame(parent, bg=COLORS["bg_secondary"], pady=5); f.pack(fill="x", side="bottom"); tk.Frame(f, bg=COLORS["border"], height=1).pack(fill="x", pady=5)
        t_row = tk.Frame(f, bg=COLORS["bg_secondary"]); t_row.pack(fill="x"); tk.Label(t_row, text="TOTAL:", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_primary"]).pack(side="left"); tk.Label(t_row, text=f"Rs. {total:,.0f}", font=("Segoe UI", 11, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent" if side=="left" else "success"]).pack(side="right")
        nde = None
        if not self.locked:
            arow = tk.Frame(f, bg=COLORS["bg_secondary"]); arow.pack(fill="x", pady=5); nd, na = tk.StringVar(), tk.StringVar(); nde = tk.Entry(arow, textvariable=nd, font=("Segoe UI", 9), bg=COLORS["bg_card"], fg=COLORS["text_primary"], width=22); nde.pack(side="left", padx=2, expand=True, fill="x")
            nae = tk.Entry(arow, textvariable=na, font=("Segoe UI", 9), bg=COLORS["bg_card"], fg=COLORS["text_primary"], width=10); nae.pack(side="left", padx=2); all_e.extend([nde, nae])
            def add():
                if na.get(): add_cash_close_entry(self.cash_date, side, nd.get() or "Manual Entry", float(na.get())); self._show_cash_close(self.cash_date, force_unlock=True, focus_side=side)
            for idx in range(len(all_e)): all_e[idx].bind("<Return>", lambda e, w=(all_e[idx+1] if idx+1 < len(all_e) else nde): w.focus())
            nae.bind("<Return>", lambda e: add()); tk.Button(arow, text="+", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_card"], fg=COLORS["accent"], relief="flat", command=add).pack(side="left", padx=2)
        return nde

    def _export_daily_pdf(self):
        summary, data = get_daily_cash_summary(self.cash_date), get_cash_close_data(self.cash_date)
        fp = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"DailyBalance_{self.cash_date}.pdf")
        if fp:
            try:
                db_core.set_db_mode('debit'); sett = {r['key']: r['value'] for r in db_core.fetch_all("SELECT key, value FROM settings")}
                export_daily_close_pdf(self.cash_date, summary, data['left'], data['right'], fp, 0, sett.get("shop_name", "TRADEBOOK"), sett.get("shop_address", ""))
                messagebox.showinfo("Success", "PDF Saved.")
            except Exception as e: messagebox.showerror("Error", str(e))

    def _show_cash_history(self):
        self._toggle_sidebar(True); self._set_active_nav("history"); self._clear_content(); history = get_daily_cash_history()
        main = tk.Frame(self.content, bg=COLORS["bg_primary"], padx=40, pady=20); main.pack(fill="both", expand=True)
        header = tk.Frame(main, bg=COLORS["bg_primary"]); header.pack(fill="x", pady=(0, 20)); tk.Label(header, text="📅 Daily Summary History", font=("Segoe UI", 24, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"]).pack(side="left")
        search_f = tk.Frame(header, bg=COLORS["bg_primary"]); search_f.pack(side="right")
        tk.Label(search_f, text="Search Date:", font=FONTS["small"], bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]).pack(side="left", padx=5)
        self.hist_q = tk.StringVar(value=date.today().strftime("%Y-%m-%d"))
        tk.Entry(search_f, textvariable=self.hist_q, font=FONTS["body"], bg=COLORS["bg_card"], fg=COLORS["text_primary"], width=12, relief="flat").pack(side="left", padx=5)
        tk.Button(search_f, text="🔍 View Report", font=FONTS["small"], bg=COLORS["accent"], fg=COLORS["text_primary"], relief="flat", padx=15, command=lambda: self._show_cash_close(self.hist_q.get())).pack(side="left", padx=5)
        table_f = tk.Frame(main, bg=COLORS["bg_secondary"], padx=20, pady=20, highlightthickness=1, highlightbackground=COLORS["border"]); table_f.pack(fill="both", expand=True)
        cols = ("Date", "Sales", "Cash In (+)", "Cash Out (-)", "Phys. Cash", "Status/Diff", "Details"); style = ttk.Style(); style.configure("Treeview", background=COLORS["bg_secondary"], foreground=COLORS["text_primary"], fieldbackground=COLORS["bg_secondary"], rowheight=35)
        style.configure("Treeview.Heading", background=COLORS["bg_card"], foreground=COLORS["text_primary"], font=("Segoe UI", 10, "bold"))
        tree = ttk.Treeview(table_f, columns=cols, show="headings"); tree.pack(side="left", fill="both", expand=True)
        for col in cols: tree.heading(col, text=col); tree.column(col, width=130, anchor="center")
        for r in history:
            d = r['closing_diff']; status = f"SHORT: {abs(d):,.0f}" if d < 0 else f"EXTRA: {abs(d):,.0f}" if d > 0 else "BALANCED"
            tree.insert("", "end", values=(r['date'], f"Rs. {r['daily_sale']:,.0f}", f"Rs. {r['total_right']:,.0f}", f"Rs. {r['total_left']:,.0f}", f"Rs. {r['cash_in_hand']:,.0f}", status, "👁️ VIEW"))
        tree.bind("<Double-1>", lambda e: self._handle_history_double_click(tree)); tk.Label(main, text="Tip: Double-click any row to view full details and edit.", font=FONTS["small"], bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]).pack(pady=10)

    def _handle_history_double_click(self, tree):
        item = tree.selection()
        if item: self._show_cash_close(tree.item(item[0], "values")[0])

    def _sync_data(self): sync_cash_close_data(self.cash_date); self._show_cash_close(self.cash_date, force_unlock=True)
    def _delete_entry(self, entry_id):
        if messagebox.askyesno("Delete", "Remove?"): delete_cash_close_entry(entry_id); self._show_cash_close(self.cash_date, force_unlock=True)
    def _change_cash_date(self, dt): self.cash_date = (datetime.strptime(self.cash_date, "%Y-%m-%d") + timedelta(days=dt)).strftime("%Y-%m-%d"); self._show_cash_close(self.cash_date)
    def _exit_cash_close(self): self._toggle_sidebar(True); self._show_cash_history()
    def _show_receivables(self): self._toggle_sidebar(True); self._set_active_nav("receivables"); self._clear_content(); d = get_khata_summary('credit'); self._build_legacy_report_frame("CREDIT BOOK (RECEIVABLES)", COLORS["accent"], "👥", d['amount'], f"Total {d['count']} Customers")
    def _show_payables(self): self._toggle_sidebar(True); self._set_active_nav("payables"); self._clear_content(); d = get_khata_summary('debit'); self._build_legacy_report_frame("DEBIT BOOK (PAYABLES)", COLORS["danger"], "🤝", d['amount'], f"Total {d['count']} Vendors")
    
    # ── Monthly Profit Snapshot Logic ───────────────────────────────────────────
    def _show_monthly_profit(self, target_month=None):
        if not self.profit_authenticated: self._ask_profit_password(lambda: self._show_monthly_profit(target_month)); return
        self._toggle_sidebar(True); self._set_active_nav("profit"); self._clear_content()
        history = get_monthly_reports_history()
        
        main = tk.Frame(self.content, bg=COLORS["bg_primary"], padx=40, pady=20); main.pack(fill="both", expand=True)
        header = tk.Frame(main, bg=COLORS["bg_primary"]); header.pack(fill="x", pady=(0, 20))
        tk.Label(header, text="📊 Monthly Profit Record", font=("Segoe UI", 24, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"]).pack(side="left")
        tk.Button(header, text="➕ Create New Report", font=FONTS["body"], bg=COLORS["success"], fg=COLORS["text_primary"], padx=20, pady=10, relief="flat", command=self._create_new_profit_snapshot).pack(side="right")
        
        table_f = tk.Frame(main, bg=COLORS["bg_secondary"], padx=20, pady=20, highlightthickness=1); table_f.pack(fill="both", expand=True)
        cols = ("Month", "Receivables", "Cash Assets", "Payables", "Expenses", "Net Profit", "Snapshot Date")
        tree = ttk.Treeview(table_f, columns=cols, show="headings", height=15); tree.pack(side="left", fill="both", expand=True)
        for col in cols: tree.heading(col, text=col); tree.column(col, width=120, anchor="center")
        
        for r in history:
            net = r['receivables'] + r['cash_in_hand'] - r['payables'] - r['investment']
            tree.insert("", "end", values=(r['month_year'], f"Rs. {r['receivables']:,.0f}", f"Rs. {r['cash_in_hand']:,.0f}", f"Rs. {r['payables']:,.0f}", f"Rs. {r['investment']:,.0f}", f"Rs. {net:,.0f}", r.get('created_at', '-')))
        
        tree.bind("<Double-1>", lambda e: self._handle_profit_view(tree))
        tk.Label(main, text="Tip: Double-click any row to view details, update numbers, or print PDF.", font=FONTS["small"], bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]).pack(pady=10)

    def _handle_profit_view(self, tree):
        item = tree.selection()
        if item: vals = tree.item(item[0], "values"); self._view_profit_report(vals[0])

    def _create_new_profit_snapshot(self):
        overlay = tk.Toplevel(self); overlay.title("New Profit Report"); overlay.geometry("500x550"); overlay.configure(bg=COLORS["bg_secondary"])
        overlay.transient(self); overlay.grab_set()
        self.update_idletasks(); x = self.winfo_x() + (self.winfo_width() // 2) - 250; y = self.winfo_y() + (self.winfo_height() // 2) - 275; overlay.geometry(f"+{x}+{y}")

        tk.Label(overlay, text="Capture Monthly Snapshot", font=("Segoe UI", 16, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent"]).pack(pady=15)
        
        m_var = tk.StringVar(value=datetime.now().strftime("%Y-%m"))
        tk.Label(overlay, text="Select Month (YYYY-MM):", font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack()
        tk.Entry(overlay, textvariable=m_var, font=("Segoe UI", 14), bg=COLORS["bg_card"], fg=COLORS["text_primary"], justify="center", width=12).pack(pady=5)

        stats = get_current_outstanding_stats()
        l_rec, l_pay = stats['receivables'], stats['payables']
        
        data_f = tk.Frame(overlay, bg=COLORS["bg_card"], padx=20, pady=20); data_f.pack(fill="x", padx=30, pady=10)
        tk.Label(data_f, text=f"LIVE Receivables: Rs. {l_rec:,.0f}", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_card"], fg=COLORS["accent"]).pack(anchor="w")
        tk.Label(data_f, text=f"LIVE Payables: Rs. {l_pay:,.0f}", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_card"], fg="#E57373").pack(anchor="w", pady=(5,0))
        
        tk.Label(overlay, text="Physical Cash in Hand:", font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(pady=(15,0))
        c_var = tk.StringVar(value="0")
        tk.Entry(overlay, textvariable=c_var, font=("Segoe UI", 12), bg=COLORS["bg_card"], fg=COLORS["text_primary"], justify="right", width=20).pack(pady=5)
        
        tk.Label(overlay, text="Other Asset/Investment:", font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(pady=(10,0))
        i_var = tk.StringVar(value="0")
        tk.Entry(overlay, textvariable=i_var, font=("Segoe UI", 12), bg=COLORS["bg_card"], fg=COLORS["text_primary"], justify="right", width=20).pack(pady=5)

        tk.Label(overlay, text="Stock Value:", font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(pady=(10,0))
        s_var = tk.StringVar(value="0")
        tk.Entry(overlay, textvariable=s_var, font=("Segoe UI", 12), bg=COLORS["bg_card"], fg=COLORS["text_primary"], justify="right", width=20).pack(pady=5)

        def save():
            try:
                m = m_var.get().strip()
                c = float(c_var.get() or 0)
                i = float(i_var.get() or 0)
                s = float(s_var.get() or 0)
                rec_data = get_khata_details('credit')
                pay_data = get_khata_details('debit')
                save_monthly_report_input(m, c, i, s, l_rec, l_pay, json.dumps(rec_data), json.dumps(pay_data))
                overlay.destroy(); self._show_monthly_profit()
            except Exception as e: messagebox.showerror("Error", f"Invalid input. {e}")

        tk.Button(overlay, text="💾 SAVE SNAPSHOT", font=("Segoe UI", 11, "bold"), bg=COLORS["success"], fg=COLORS["text_primary"], relief="flat", padx=30, pady=12, command=save).pack(pady=25)

    def _view_profit_report(self, month_str):
        self._clear_content(); self.report_month = month_str
        saved = get_saved_monthly_report(month_str)
        self.db_receivables, self.db_payables = saved['receivables'], saved['payables']
        self.snapshot_receivables_data = json.loads(saved['receivables_json']) if saved.get('receivables_json') else None
        self.snapshot_payables_data = json.loads(saved['payables_json']) if saved.get('payables_json') else None
        
        main = tk.Frame(self.content, bg=COLORS["bg_primary"], padx=40, pady=20); main.pack(fill="both", expand=True)
        header = tk.Frame(main, bg=COLORS["bg_primary"]); header.pack(fill="x", pady=(0, 20))
        tk.Button(header, text="← Records", font=FONTS["small"], bg=COLORS["bg_card"], fg=COLORS["text_primary"], padx=15, command=self._show_monthly_profit).pack(side="left")
        tk.Label(header, text=f"Snapshot: {month_str}", font=("Segoe UI", 24, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"]).pack(side="left", padx=20)
        
        calc_f = tk.Frame(main, bg=COLORS["bg_secondary"], padx=40, pady=30, highlightthickness=1); calc_f.pack(fill="x")
        self.cash_var_m = tk.StringVar(value=str(round(saved['cash'], 2)))
        self.invest_var = tk.StringVar(value=str(round(saved['investment'], 2)))
        self.stock_var_m = tk.StringVar(value=str(round(saved.get('stock', 0), 2)))

        # Receivables Row
        f1 = tk.Frame(calc_f, bg=COLORS["bg_secondary"]); f1.pack(fill="x", pady=5)
        tk.Label(f1, text="Snapshot Receivables:", font=("Segoe UI", 12), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(side="left")
        self.rec_lbl = tk.Label(f1, text=f"Rs. {self.db_receivables:,.0f}", font=("Segoe UI", 16, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent"]); self.rec_lbl.pack(side="right")
        
        self._create_input_row(calc_f, "Physical Cash Assets:", self.cash_var_m)
        self._create_input_row(calc_f, "Stock Amount:", self.stock_var_m)
        self.profit_subtotal_lbl = self._create_calc_row(calc_f, "SUBTOTAL (Assets):", "Rs. 0", COLORS["text_primary"], True)
        
        # Payables Row with REFRESH
        f2 = tk.Frame(calc_f, bg=COLORS["bg_secondary"]); f2.pack(fill="x", pady=5)
        tk.Label(f2, text="Snapshot Payables:", font=("Segoe UI", 12), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(side="left")
        self.pay_lbl = tk.Label(f2, text=f"Rs. {self.db_payables:,.0f}", font=("Segoe UI", 16, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["danger"]); self.pay_lbl.pack(side="right")
        
        self._create_input_row(calc_f, "Expenses/Investment:", self.invest_var)
        self.net_pos_lbl = self._create_calc_row(calc_f, "NET POSITION:", "Rs. 0", COLORS["success"], True, True)
        
        self.cash_var_m.trace_add("write", lambda *a: self._update_profit_math())
        self.invest_var.trace_add("write", lambda *a: self._update_profit_math())
        self.stock_var_m.trace_add("write", lambda *a: self._update_profit_math())

        bot = tk.Frame(main, bg=COLORS["bg_primary"]); bot.pack(pady=20)
        tk.Button(bot, text="💾 Update Snapshot Numbers", font=FONTS["body"], bg=COLORS["success"], fg=COLORS["text_primary"], padx=20, pady=10, command=self._save_inputs).pack(side="left", padx=10)
        
        def recapture():
            if messagebox.askyesno("Recapture", "Overwrite with current LIVE balances from books?"):
                stats = get_current_outstanding_stats()
                self.snapshot_receivables_data = get_khata_details('credit')
                self.snapshot_payables_data = get_khata_details('debit')
                self.db_receivables, self.db_payables = stats['receivables'], stats['payables']
                self.rec_lbl.config(text=f"Rs. {self.db_receivables:,.0f}"); self.pay_lbl.config(text=f"Rs. {self.db_payables:,.0f}")
                self._update_profit_math(); self._save_inputs()
        
        tk.Button(bot, text="🔄 Recapture Live Data", font=FONTS["body"], bg=COLORS["bg_card"], fg=COLORS["accent"], padx=20, pady=10, command=recapture).pack(side="left", padx=10)
        tk.Button(bot, text="🔎 See Details", font=FONTS["body"], bg=COLORS["bg_card"], fg=COLORS["text_primary"], padx=20, pady=10, command=self._show_profit_details).pack(side="left", padx=10)
        tk.Button(bot, text="📄 Export PDF PDF", font=FONTS["body"], bg="#D32F2F", fg=COLORS["text_primary"], padx=20, pady=10, command=lambda: self._export_profit_details_pdf(self.snapshot_receivables_data, self.snapshot_payables_data)).pack(side="left", padx=10)
        self._update_profit_math()

    def _show_profit_details(self):
        if self.snapshot_receivables_data is None or self.snapshot_payables_data is None:
            messagebox.showwarning("Warning", "This snapshot was created before the frozen details feature was introduced and does not contain detailed data.\n\nPlease click 'Recapture Live Data' on the previous screen to freeze the correct details into this snapshot.")
            return
            
        self._clear_content(); main = tk.Frame(self.content, bg=COLORS["bg_primary"], padx=20, pady=10); main.pack(fill="both", expand=True)
        header = tk.Frame(main, bg=COLORS["bg_primary"]); header.pack(fill="x", pady=(0, 20))
        tk.Button(header, text="← Back", font=FONTS["small"], bg=COLORS["bg_card"], fg=COLORS["text_primary"], padx=15, command=lambda: self._view_profit_report(self.report_month)).pack(side="left")
        tk.Label(header, text=f"Detail Breakdown - {self.report_month}", font=("Segoe UI", 20, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"]).pack(side="left", padx=20)
        
        receivables = self.snapshot_receivables_data
        payables = self.snapshot_payables_data
        
        grid = tk.Frame(main, bg=COLORS["bg_primary"]); grid.pack(fill="both", expand=True); grid.columnconfigure(0, weight=1); grid.columnconfigure(1, weight=1)
        l_col = tk.Frame(grid, bg=COLORS["bg_secondary"], padx=15, pady=15, highlightthickness=1); l_col.grid(row=0, column=0, sticky="nsew", padx=5); tk.Label(l_col, text="CREDIT BOOK (Receivables)", font=("Segoe UI", 12, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent"]).pack(anchor="w")
        self._build_serialized_table(l_col, receivables, COLORS["accent"])
        r_col = tk.Frame(grid, bg=COLORS["bg_secondary"], padx=15, pady=15, highlightthickness=1); r_col.grid(row=0, column=1, sticky="nsew", padx=5); tk.Label(r_col, text="DEBIT BOOK (Payables)", font=("Segoe UI", 12, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["danger"]).pack(anchor="w")
        self._build_serialized_table(r_col, payables, COLORS["danger"])

    def _build_serialized_table(self, p, items, color):
        cont = tk.Frame(p, bg=COLORS["bg_secondary"]); cont.pack(fill="both", expand=True, pady=10)
        canv = tk.Canvas(cont, bg=COLORS["bg_secondary"], highlightthickness=0); scroll = tk.Scrollbar(cont, command=canv.yview); scroll.pack(side="right", fill="y"); canv.pack(side="left", fill="both", expand=True); canv.configure(yscrollcommand=scroll.set)
        f = tk.Frame(canv, bg=COLORS["bg_secondary"]); win = canv.create_window((0,0), window=f, anchor="nw")
        f.bind("<Configure>", lambda e: canv.configure(scrollregion=canv.bbox("all"))); canv.bind("<Configure>", lambda e: canv.itemconfig(win, width=e.width))
        total = 0
        for i, itm in enumerate(items, 1):
            r = tk.Frame(f, bg=COLORS["bg_secondary"], pady=2); r.pack(fill="x"); tk.Label(r, text=f"{i}.", font=("Consolas", 9), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"], width=4).pack(side="left"); tk.Label(r, text=itm['name'][:25], font=("Segoe UI", 9), bg=COLORS["bg_secondary"], fg=COLORS["text_primary"], anchor="w").pack(side="left"); tk.Label(r, text=f"Rs. {itm['current_balance']:,.0f}", font=("Segoe UI", 9, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_primary"], anchor="e").pack(side="right"); total += itm['current_balance']
        tk.Frame(p, bg=COLORS["border"], height=1).pack(fill="x", pady=5); t_row = tk.Frame(p, bg=COLORS["bg_secondary"]); t_row.pack(fill="x"); tk.Label(t_row, text="TOTAL:", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["text_primary"]).pack(side="left"); tk.Label(t_row, text=f"Rs. {total:,.0f}", font=("Segoe UI", 12, "bold"), bg=COLORS["bg_secondary"], fg=color).pack(side="right")

    def _update_profit_math(self, *args):
        try:
            c = float(self.cash_var_m.get() or 0)
            i = float(self.invest_var.get() or 0)
            s = float(self.stock_var_m.get() or 0)
            sb, pr = self.db_receivables + c + s, self.db_receivables + c + s - self.db_payables - i
            self.profit_subtotal_lbl.config(text=f"Rs. {sb:,.0f}")
            self.net_pos_lbl.config(text=f"Rs. {pr:,.0f}", fg=COLORS["success"] if pr >= 0 else COLORS["danger"])
            self.current_profit_math = {'credits': self.db_receivables, 'cash': c, 'stock': s, 'debits': self.db_payables, 'investment': i, 'profit': pr}
        except: pass

    def _create_calc_row(self, p, l, v, c, b=False, big=False):
        row = tk.Frame(p, bg=COLORS["bg_secondary"]); row.pack(fill="x", pady=5); tk.Label(row, text=l, font=("Segoe UI", 12, "bold" if b else "normal"), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(side="left"); lbl = tk.Label(row, text=v, font=("Segoe UI", 24 if big else 16, "bold"), bg=COLORS["bg_secondary"], fg=c); lbl.pack(side="right"); return lbl
    def _create_input_row(self, p, l, var):
        row = tk.Frame(p, bg=COLORS["bg_secondary"]); row.pack(fill="x", pady=5); tk.Label(row, text=l, font=("Segoe UI", 12), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(side="left"); tk.Entry(row, textvariable=var, font=("Segoe UI", 14, "bold"), bg=COLORS["bg_card"], fg=COLORS["text_primary"], width=12, justify="right").pack(side="right")
    def _save_inputs(self): 
        r_json = json.dumps(self.snapshot_receivables_data) if self.snapshot_receivables_data is not None else None
        p_json = json.dumps(self.snapshot_payables_data) if self.snapshot_payables_data is not None else None
        save_monthly_report_input(self.report_month, float(self.cash_var_m.get() or 0), float(self.invest_var.get() or 0), float(self.stock_var_m.get() or 0), self.db_receivables, self.db_payables, r_json, p_json)
        messagebox.showinfo("Saved", "Snapshot numbers updated.")
    def _build_legacy_report_frame(self, t, c, i, v, d):
        m = tk.Frame(self.content, bg=COLORS["bg_primary"], padx=40, pady=40); m.pack(fill="both", expand=True); tk.Label(m, text=t, font=("Segoe UI", 24, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"]).pack(pady=30); k = tk.Frame(m, bg=COLORS["bg_secondary"], padx=50, pady=50, highlightthickness=1); k.pack(fill="x"); tk.Label(k, text=i, font=("Segoe UI", 64), bg=COLORS["bg_secondary"], fg=c).pack(); tk.Label(k, text=f"Rs. {v:,.0f}", font=("Segoe UI", 48, "bold"), bg=COLORS["bg_secondary"], fg=c).pack(); tk.Label(k, text=d, font=("Segoe UI", 14), bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack()
    def _back_to_dashboard(self): from ui.dashboard import DashboardWindow; self.destroy(); DashboardWindow().mainloop()
    def _sync_data(self): sync_cash_close_data(self.cash_date); self._show_cash_close(self.cash_date, force_unlock=True)
    
    # -----------------------------
    # DAILY PROFIT TRACKING
    # -----------------------------
    def _show_daily_profit(self, selected_month=None):
        if not self.profit_authenticated:
            self._ask_profit_password(self._show_daily_profit)
            return
            
        self._clear_content(); self._set_active_nav("daily_profit")
        main = tk.Frame(self.content, bg=COLORS["bg_primary"], padx=40, pady=40); main.pack(fill="both", expand=True)
        tk.Label(main, text="Daily Profit & Net Position History", font=("Segoe UI", 24, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"]).pack(anchor="w")
        tk.Label(main, text="Track exactly how much actual profit was generated every single day.", font=("Segoe UI", 12), bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]).pack(anchor="w", pady=(5, 20))
        
        records = get_daily_profits_history()
        # Find all available months for dropdown (e.g., '2026-04', '2026-03')
        months = sorted(list(set(r['date_str'][:7] for r in records)), reverse=True)
        if not months: months = [date.today().strftime("%Y-%m")]
        current_m = selected_month if selected_month else (months[0] if months else date.today().strftime("%Y-%m"))
        
        top = tk.Frame(main, bg=COLORS["bg_primary"]); top.pack(fill="x", pady=(0,20))
        tk.Button(top, text="+ Create New Daily Snapshot", font=("Segoe UI", 11, "bold"), bg=COLORS["success"], fg=COLORS["text_primary"], relief="flat", padx=20, pady=10, command=self._create_new_daily_snapshot).pack(side="left")
        
        tk.Label(top, text="Filter by Month:", font=FONTS["small"], bg=COLORS["bg_primary"], fg=COLORS["text_secondary"]).pack(side="left", padx=(40, 5))
        cb = ttk.Combobox(top, values=months, state="readonly", width=12, font=("Segoe UI", 12))
        if current_m in months: cb.set(current_m)
        cb.pack(side="left", padx=5)
        cb.bind("<<ComboboxSelected>>", lambda e: self._show_daily_profit(cb.get()))
        
        # --- ACTION BUTTONS (packed BEFORE treeview so they're always visible) ---
        action_f = tk.Frame(main, bg=COLORS["bg_primary"])
        action_f.pack(fill="x", pady=(0, 10))

        def edit_sel():
            item = tree.selection()
            if item: self._view_daily_profit_report(tree.item(item[0], "values")[0])
            else: messagebox.showwarning("Select", "Please select a record first.")
            
        def pdf_sel():
            item = tree.selection()
            if item:
                d = tree.item(item[0], "values")[0]
                saved = get_saved_daily_profit(d)
                self.current_profit_math = {'credits': saved['receivables'], 'cash': saved['cash_in_hand'], 'debits': saved['payables'], 'investment': saved['investment'], 'profit': saved['total_profit']}
                r_json = json.loads(saved['receivables_json']) if saved.get('receivables_json') else None
                p_json = json.loads(saved['payables_json']) if saved.get('payables_json') else None
                self._export_profit_details_pdf(r_json, p_json, d)
            else: messagebox.showwarning("Select", "Please select a record first.")
            
        def del_sel():
            item = tree.selection()
            if item:
                d = tree.item(item[0], "values")[0]
                if messagebox.askyesno("Delete", f"Are you sure you want to permanently delete the daily profit snapshot for {d}?"):
                    delete_daily_profit(d)
                    self._show_daily_profit(current_m)
            else: messagebox.showwarning("Select", "Please select a record first.")

        tk.Button(action_f, text="✏️ Edit Report", font=FONTS["body"], bg=COLORS["bg_card"], fg=COLORS["text_primary"], padx=20, pady=8, command=edit_sel).pack(side="left", padx=5)
        tk.Button(action_f, text="📄 Export PDF", font=FONTS["body"], bg="#D32F2F", fg=COLORS["text_primary"], padx=20, pady=8, command=pdf_sel).pack(side="left", padx=5)
        tk.Button(action_f, text="🗑️ Delete", font=FONTS["body"], bg=COLORS["danger"], fg=COLORS["text_primary"], padx=20, pady=8, command=del_sel).pack(side="left", padx=5)

        f = tk.Frame(main, bg=COLORS["bg_secondary"], padx=2, pady=2); f.pack(fill="both", expand=True)
        cols = ("Date", "Total Profit / Net Position")
        tree = ttk.Treeview(f, columns=cols, show="headings", style="Record.Treeview")
        for c in cols: tree.heading(c, text=c, anchor="w")
        tree.column("Date", width=300); tree.column("Total Profit / Net Position", width=400)
        scr = ttk.Scrollbar(f, orient="vertical", command=tree.yview); tree.configure(yscrollcommand=scr.set)
        scr.pack(side="right", fill="y"); tree.pack(side="left", fill="both", expand=True)
        
        for r in records: 
            if r['date_str'].startswith(current_m):
                v = f"Rs. {r['total_profit']:,.0f}" if r['total_profit'] else "Rs. 0"
                tree.insert("", "end", values=(r['date_str'], v))
        tree.bind("<Double-1>", lambda e: self._handle_daily_profit_view(tree))


    def _handle_daily_profit_view(self, tree):
        item = tree.selection()
        if item: vals = tree.item(item[0], "values"); self._view_daily_profit_report(vals[0])

    def _create_new_daily_snapshot(self):
        overlay = tk.Toplevel(self); overlay.title("Daily Snapshot"); overlay.geometry("500x520"); overlay.configure(bg=COLORS["bg_secondary"]); overlay.transient(self); overlay.grab_set()
        self.update_idletasks(); x = self.winfo_x() + (self.winfo_width() // 2) - 250; y = self.winfo_y() + (self.winfo_height() // 2) - 260; overlay.geometry(f"+{x}+{y}")
        tk.Label(overlay, text="Capture Daily Snapshot", font=("Segoe UI", 16, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent"]).pack(pady=15)
        
        d_var = tk.StringVar(value=date.today().strftime("%Y-%m-%d"))
        tk.Label(overlay, text="Select Date (YYYY-MM-DD):", font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack()
        tk.Entry(overlay, textvariable=d_var, font=("Segoe UI", 14), bg=COLORS["bg_card"], fg=COLORS["text_primary"], justify="center", width=12).pack(pady=5)

        stats = get_current_outstanding_stats()
        l_rec, l_pay = stats['receivables'], stats['payables']
        
        data_f = tk.Frame(overlay, bg=COLORS["bg_card"], padx=20, pady=20); data_f.pack(fill="x", padx=30, pady=10)
        tk.Label(data_f, text=f"LIVE Receivables: Rs. {l_rec:,.0f}", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_card"], fg=COLORS["accent"]).pack(anchor="w")
        tk.Label(data_f, text=f"LIVE Payables: Rs. {l_pay:,.0f}", font=("Segoe UI", 10, "bold"), bg=COLORS["bg_card"], fg="#E57373").pack(anchor="w", pady=(5,0))
        
        tk.Label(overlay, text="Physical Cash in Hand Today:", font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(pady=(15,0))
        c_var = tk.StringVar(value="0")
        tk.Entry(overlay, textvariable=c_var, font=("Segoe UI", 12), bg=COLORS["bg_card"], fg=COLORS["text_primary"], justify="right", width=20).pack(pady=5)
        
        tk.Label(overlay, text="Other Asset/Investment Today:", font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(pady=(10,0))
        i_var = tk.StringVar(value="0")
        tk.Entry(overlay, textvariable=i_var, font=("Segoe UI", 12), bg=COLORS["bg_card"], fg=COLORS["text_primary"], justify="right", width=20).pack(pady=5)

        tk.Label(overlay, text="Stock Value Today:", font=FONTS["small"], bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"]).pack(pady=(10,0))
        s_var = tk.StringVar(value="0")
        tk.Entry(overlay, textvariable=s_var, font=("Segoe UI", 12), bg=COLORS["bg_card"], fg=COLORS["text_primary"], justify="right", width=20).pack(pady=5)

        def save():
            try:
                dt = d_var.get().strip()
                c = float(c_var.get() or 0)
                i = float(i_var.get() or 0)
                s = float(s_var.get() or 0)
                rec_data = get_khata_details('credit')
                pay_data = get_khata_details('debit')
                save_daily_profit(dt, c, i, s, l_rec, l_pay, json.dumps(rec_data), json.dumps(pay_data))
                overlay.destroy(); self._show_daily_profit()
            except Exception as e: messagebox.showerror("Error", f"Invalid input. {e}")
        tk.Button(overlay, text="💾 SAVE DAILY PROFIT", font=("Segoe UI", 11, "bold"), bg=COLORS["success"], fg=COLORS["text_primary"], relief="flat", padx=30, pady=12, command=save).pack(pady=25)

    def _view_daily_profit_report(self, date_str):
        self._clear_content(); self.daily_report_date = date_str
        saved = get_saved_daily_profit(date_str)
        self.db_daily_rec, self.db_daily_pay = saved['receivables'], saved['payables']
        self.snap_daily_rec_data = json.loads(saved['receivables_json']) if saved.get('receivables_json') else None
        self.snap_daily_pay_data = json.loads(saved['payables_json']) if saved.get('payables_json') else None
        
        main = tk.Frame(self.content, bg=COLORS["bg_primary"], padx=40, pady=20); main.pack(fill="both", expand=True)
        header = tk.Frame(main, bg=COLORS["bg_primary"]); header.pack(fill="x", pady=(0, 20))
        tk.Button(header, text="← Records", font=FONTS["small"], bg=COLORS["bg_card"], fg=COLORS["text_primary"], padx=15, command=self._show_daily_profit).pack(side="left")
        tk.Label(header, text=f"Daily Profit: {date_str}", font=("Segoe UI", 24, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"]).pack(side="left", padx=20)
        
        calc_f = tk.Frame(main, bg=COLORS["bg_secondary"], padx=40, pady=30, highlightthickness=1); calc_f.pack(fill="x")
        self.daily_cash_var = tk.StringVar(value=str(round(saved['cash_in_hand'], 2)))
        self.daily_invest_var = tk.StringVar(value=str(round(saved['investment'], 2)))
        self.daily_stock_var = tk.StringVar(value=str(round(saved.get('stock_value', 0), 2)))

        self.daily_rec_lbl = self._create_calc_row(calc_f, "Snapshot Receivables:", f"Rs. {self.db_daily_rec:,.0f}", COLORS["accent"])
        self._create_input_row(calc_f, "Physical Cash Assets:", self.daily_cash_var)
        self._create_input_row(calc_f, "Stock Value:", self.daily_stock_var)
        self.daily_pay_lbl = self._create_calc_row(calc_f, "Snapshot Payables:", f"Rs. {self.db_daily_pay:,.0f}", COLORS["danger"])
        self._create_input_row(calc_f, "Expenses/Investment:", self.daily_invest_var)
        
        self.daily_total_lbl = self._create_calc_row(calc_f, "TOTAL POSITION (Today):", "Rs. 0", COLORS["text_primary"], True)
        self.daily_prev_lbl = self._create_calc_row(calc_f, "LESS PREVIOUS DAY POSITION:", "Rs. 0", COLORS["text_secondary"])
        self.daily_earned_lbl = self._create_calc_row(calc_f, "PROFIT EARNED TODAY:", "Rs. 0", COLORS["success"], True, True)

        self.daily_cash_var.trace_add("write", lambda *a: self._update_daily_math(date_str))
        self.daily_invest_var.trace_add("write", lambda *a: self._update_daily_math(date_str))
        self.daily_stock_var.trace_add("write", lambda *a: self._update_daily_math(date_str))

        bot = tk.Frame(main, bg=COLORS["bg_primary"]); bot.pack(pady=20)
        tk.Button(bot, text="💾 Update Snapshot Numbers", font=FONTS["body"], bg=COLORS["success"], fg=COLORS["text_primary"], padx=20, pady=10, command=lambda: self._save_daily_inputs(date_str)).pack(side="left", padx=10)
        
        def recapture():
            if messagebox.askyesno("Recapture", "Overwrite with current LIVE balances?"):
                stats = get_current_outstanding_stats()
                self.snap_daily_rec_data = get_khata_details('credit')
                self.snap_daily_pay_data = get_khata_details('debit')
                self.db_daily_rec, self.db_daily_pay = stats['receivables'], stats['payables']
                self.daily_rec_lbl.config(text=f"Rs. {self.db_daily_rec:,.0f}"); self.daily_pay_lbl.config(text=f"Rs. {self.db_daily_pay:,.0f}")
                self._update_daily_math(date_str); self._save_daily_inputs(date_str)
        
        tk.Button(bot, text="🔄 Recapture Live Data", font=FONTS["body"], bg=COLORS["bg_card"], fg=COLORS["accent"], padx=20, pady=10, command=recapture).pack(side="left", padx=10)
        tk.Button(bot, text="🔎 See Details", font=FONTS["body"], bg=COLORS["bg_card"], fg=COLORS["text_primary"], padx=20, pady=10, command=self._show_daily_profit_details).pack(side="left", padx=10)
        tk.Button(bot, text="📄 Export PDF", font=FONTS["body"], bg="#D32F2F", fg=COLORS["text_primary"], padx=20, pady=10, command=lambda: self._export_profit_details_pdf(self.snap_daily_rec_data, self.snap_daily_pay_data, date_str)).pack(side="left", padx=10)
        
        def del_report():
            if messagebox.askyesno("Delete", f"Are you sure you want to delete the daily snapshot for {date_str}?"):
                delete_daily_profit(date_str)
                self._show_daily_profit(date_str[:7])
                
        tk.Button(bot, text="🗑️ Delete", font=FONTS["body"], bg=COLORS["danger"], fg=COLORS["text_primary"], padx=20, pady=10, command=del_report).pack(side="left", padx=10)
        
        self._update_daily_math(date_str)

    def _update_daily_math(self, date_str):
        try:
            c = float(self.daily_cash_var.get() or 0)
            i = float(self.daily_invest_var.get() or 0)
            s = float(self.daily_stock_var.get() or 0)
            today_total = self.db_daily_rec + c + s - self.db_daily_pay - i
            
            prev_report = get_last_daily_profit_before(date_str)
            prev_total = prev_report['total_profit'] if prev_report['exists'] else 0
            
            earned = today_total - prev_total
            
            self.daily_total_lbl.config(text=f"Rs. {today_total:,.0f}")
            self.daily_prev_lbl.config(text=f"Rs. {prev_total:,.0f}")
            self.daily_earned_lbl.config(text=f"Rs. {earned:,.0f}", fg=COLORS["success"] if earned >= 0 else COLORS["danger"])
            
            self.current_profit_math = {'credits': self.db_daily_rec, 'cash': c, 'stock': s, 'debits': self.db_daily_pay, 'investment': i, 'profit': today_total}
        except: pass

    def _save_daily_inputs(self, date_str):
        r_json = json.dumps(self.snap_daily_rec_data) if self.snap_daily_rec_data is not None else None
        p_json = json.dumps(self.snap_daily_pay_data) if self.snap_daily_pay_data is not None else None
        save_daily_profit(date_str, float(self.daily_cash_var.get() or 0), float(self.daily_invest_var.get() or 0), float(self.daily_stock_var.get() or 0), self.db_daily_rec, self.db_daily_pay, r_json, p_json)
        messagebox.showinfo("Saved", "Daily Snapshot numbers updated.")

    def _show_daily_profit_details(self):
        if self.snap_daily_rec_data is None or self.snap_daily_pay_data is None:
            messagebox.showwarning("Warning", "This daily snapshot does not contain detailed data. Please click 'Recapture Live Data'.")
            return
            
        self._clear_content(); main = tk.Frame(self.content, bg=COLORS["bg_primary"], padx=20, pady=10); main.pack(fill="both", expand=True)
        header = tk.Frame(main, bg=COLORS["bg_primary"]); header.pack(fill="x", pady=(0, 20))
        tk.Button(header, text="← Back", font=FONTS["small"], bg=COLORS["bg_card"], fg=COLORS["text_primary"], padx=15, command=lambda: self._view_daily_profit_report(self.daily_report_date)).pack(side="left")
        tk.Label(header, text=f"Daily Detail Breakdown - {self.daily_report_date}", font=("Segoe UI", 20, "bold"), bg=COLORS["bg_primary"], fg=COLORS["text_primary"]).pack(side="left", padx=20)
        
        receivables, payables = self.snap_daily_rec_data, self.snap_daily_pay_data
        
        grid = tk.Frame(main, bg=COLORS["bg_primary"]); grid.pack(fill="both", expand=True); grid.columnconfigure(0, weight=1); grid.columnconfigure(1, weight=1)
        l_col = tk.Frame(grid, bg=COLORS["bg_secondary"], padx=15, pady=15, highlightthickness=1); l_col.grid(row=0, column=0, sticky="nsew", padx=5); tk.Label(l_col, text="CREDIT BOOK (Receivables)", font=("Segoe UI", 12, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["accent"]).pack(anchor="w")
        self._build_serialized_table(l_col, receivables, COLORS["accent"])
        r_col = tk.Frame(grid, bg=COLORS["bg_secondary"], padx=15, pady=15, highlightthickness=1); r_col.grid(row=0, column=1, sticky="nsew", padx=5); tk.Label(r_col, text="DEBIT BOOK (Payables)", font=("Segoe UI", 12, "bold"), bg=COLORS["bg_secondary"], fg=COLORS["danger"]).pack(anchor="w")
        self._build_serialized_table(r_col, payables, COLORS["danger"])

    def _export_profit_details_pdf(self, credits, debits, report_id=None):
        if not report_id: report_id = self.report_month
        if credits is None or debits is None:
            credits, debits = get_khata_details('credit'), get_khata_details('debit')
            messagebox.showwarning("Warning", "This is an older snapshot that does not contain frozen details. The PDF will be generated using current LIVE data instead.")
            
        fp = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"Full_Closing_Report_{report_id}.pdf")
        if fp:
            try:
                db_core.set_db_mode('debit'); sett = {r['key']: r['value'] for r in db_core.fetch_all("SELECT key, value FROM settings")}
                export_profit_details_pdf(report_id, credits, debits, fp, sett.get("shop_name", "TRADEBOOK"), sett.get("shop_address", ""), self.current_profit_math)
                messagebox.showinfo("Success", "Full Daily/Monthly Closing Report exported!")
            except Exception as e: messagebox.showerror("Error", str(e))
    def _delete_entry(self, entry_id):
        if messagebox.askyesno("Delete", "Remove?"): delete_cash_close_entry(entry_id); self._show_cash_close(self.cash_date, force_unlock=True)
    def _change_cash_date(self, dt): self.cash_date = (datetime.strptime(self.cash_date, "%Y-%m-%d") + timedelta(days=dt)).strftime("%Y-%m-%d"); self._show_cash_close(self.cash_date)
    def _exit_cash_close(self): self._toggle_sidebar(True); self._show_cash_history()

if __name__ == "__main__": ReportingWindow().mainloop()
